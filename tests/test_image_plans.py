from datetime import date

from services import image_plans as ip

TODAY = date(2026, 12, 20)


def test_name_prefix():
    assert ip.split_name("@2026-12-20@film.mp4") == (date(2026, 12, 20), "film.mp4")
    assert ip.split_name("film.mp4") == (None, "film.mp4")
    assert ip.split_name("@2026-13-40@x.png") == (None, "@2026-13-40@x.png")


def test_add_due_expired():
    plans = []
    ip.add(plans, date(2026, 12, 27), ["a.png"])
    ip.add(plans, date(2026, 12, 20), ["b.png", "c.mp3"])
    ip.add(plans, date(2026, 12, 19), ["old.png"])
    assert [e["date"] for e in plans] == ["2026-12-19", "2026-12-20", "2026-12-27"]
    assert [e["date"] for e in ip.due(plans, TODAY)] == ["2026-12-20"]
    assert [e["date"] for e in ip.expired(plans, TODAY)] == ["2026-12-19"]
    plans[1]["loaded"] = True
    assert ip.due(plans, TODAY) == []
    ip.add(plans, date(2026, 12, 20), ["d.png", "b.png"])           # neue Datei: wieder fällig, Duplikat nicht doppelt
    assert plans[1]["paths"] == ["b.png", "c.mp3", "d.png"] and len(ip.due(plans, TODAY)) == 1


def test_speichern(tmp_path):
    file = str(tmp_path / "p.json")
    plans = ip.add([], TODAY, ["x.png"])
    ip.save(file, plans)
    assert ip.load(file) == plans
    assert ip.load(str(tmp_path / "gibt-es-nicht.json")) == []
    (tmp_path / "kaputt.json").write_text("{", encoding="utf-8")
    assert ip.load(str(tmp_path / "kaputt.json")) == []


def test_label():
    assert ip.label({"date": "2026-12-20", "paths": ["a"]}, TODAY) == "So 20.12.2026 – 1 Datei (heute)"
    assert ip.label({"date": "2026-12-27", "paths": ["a", "b"]}) == "So 27.12.2026 – 2 Dateien"
