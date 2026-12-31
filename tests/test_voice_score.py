"""Sprachsteuerung: Regeln und Punktebewertung (reine Logik)."""
import json
from types import SimpleNamespace as N

from services import voice_commands as vc, voice_rules, voice_score as vs

SONGS = [N(rowid=i, nummer=n, titel=f"Lied {n}") for i, n in enumerate(
    ["p10", "p14", "p12", "12", "s30", "30", "g7", "m5", "p512", "p212", "p5"])]
KEYWORDS = [("Lied", "p"), ("Wir singen ...", "p")]


def run(text, rules=None, learning=None):
    rules = rules or voice_rules.default()
    command = vc.parse(text, KEYWORDS)
    signals = vs.analyze(command, rules, learning, vc.normalize_phrase(text))
    ranking = vs.rank(SONGS, signals, rules)
    return ranking.decision, [c.song.nummer for c in ranking.candidates]


def test_praefix_p_hat_vorrang():
    assert run("Lied 512") == (vs.LOAD, ["p512"])
    assert run("Lied 12")[0] == vs.LOAD and run("Lied 12")[1][0] == "p12"


def test_buecher():
    assert run("Lied 12 aus dem roten") == (vs.LOAD, ["12"])
    assert run("Wir singen 30 aus dem schwarzen") == (vs.LOAD, ["s30"])
    assert run("Lied 7 aus dem grünen") == (vs.LOAD, ["g7"])
    assert run("Lied 5 aus dem pinken feiert jesus") == (vs.LOAD, ["m5"])


def test_unbekanntes_buch_zeigt_auswahl():
    decision, numbers = run("Lied 30 aus dem gelben")
    assert decision == vs.LIST and set(numbers) == {"s30", "30"}


def test_verwechselte_zahl_gibt_auswahl():
    decision, numbers = run("Lied vierzehn")
    assert decision == vs.LIST and numbers[:2] == ["p14", "p10"]
    assert run("Lied zwohundert zwölf") == (vs.LOAD, ["p212"])      # 212 und 12 sind keine Verwechslung


def test_ausdruecklicher_buchstabe_gilt_streng():
    assert run("Lied s 30") == (vs.LOAD, ["s30"])
    assert run("Lied 99")[0] == vs.NONE


def test_neues_buch_per_regeldatei(tmp_path):
    file = tmp_path / "r.json"
    file.write_text(json.dumps({"bücher": [{"präfix": "", "wörter": ["rot"]}, {"präfix": "g", "wörter": ["gelb"]}]}), encoding="utf-8")
    rules = voice_rules.load(str(file))
    assert not rules.warnings
    assert run("Lied 7 aus dem gelben", rules) == (vs.LOAD, ["g7"])


def test_fehler_in_der_regeldatei(tmp_path):
    file = tmp_path / "r.json"
    file.write_text(json.dumps({"bücher": [{"präfix": "zu lang", "wörter": ["x"]}], "unsinn": 1, "schwellen": {"auto": "viel"}}), encoding="utf-8")
    rules = voice_rules.load(str(file))
    assert len(rules.warnings) == 3
    file.write_text("{kaputt", encoding="utf-8")
    assert voice_rules.load(str(file)).warnings and voice_rules.load(str(file)).books      # Standard bleibt gültig
    assert voice_rules.load(str(tmp_path / "gibt-es-nicht.json")).warnings == []


def test_schwellen_aus_der_datei(tmp_path):
    rules = voice_rules.from_dict({"schwellen": {"auto": 999}})
    assert run("Lied 512", rules)[0] == vs.LIST


def test_gelerntes_gewinnt():
    class Learned:
        def lookup(self, phrase):
            return "p212" if phrase else None

        def book_prefix(self, words):
            return None
    assert run("Lied 512", learning=Learned()) == (vs.LOAD, ["p212"])


def test_ziffernschutz_beim_lernen(tmp_path):
    from services.voice_learning import VoiceLearning
    learning = VoiceLearning(str(tmp_path / "l.json"))
    learning.accepted(vc.normalize_phrase("Lied 512"), "p512")
    assert learning.lookup(vc.normalize_phrase("Lied 513")) is None


def test_buecher_text_hin_und_zurueck(tmp_path):
    books = voice_rules.default().books
    parsed, errors = voice_rules.parse_books_text(voice_rules.books_to_text(books))
    assert not errors
    assert [(b["präfix"], b["wörter"]) for b in parsed] == [(p, w) for p, w in books]


def test_buecher_text_fehler_und_neue_farbe(tmp_path):
    parsed, errors = voice_rules.parse_books_text("gelb = x\nkaputt\nlila = zzzz\n\n")
    assert parsed == [{"präfix": "x", "wörter": ["gelb"]}] and len(errors) == 2


def test_buecher_speichern_behaelt_rest(tmp_path):
    file = str(tmp_path / "r.json")
    (tmp_path / "r.json").write_text(json.dumps({"schwellen": {"auto": 70}}), encoding="utf-8")
    voice_rules.save_books([{"präfix": "x", "wörter": ["gelb"]}], file)
    rules = voice_rules.load(file)
    assert ("x", ["gelb"]) in rules.books and rules.limits["auto"] == 70
    command = vc.parse("Lied 12 aus dem gelben", [("lied", "")])
    sig = vs.analyze(command, rules)
    assert sig.forced == "x"
