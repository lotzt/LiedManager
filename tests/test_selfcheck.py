"""Selbstprüfung beim Start (reine Logik)."""
from services import selfcheck

BASE = dict(db_available=True, camera_states=["live", "empty"], camera_names=["Cam", ""], atem_enabled=False,
            atem_ip="", atem_module=True, site_enabled=False, site_status="Aus", site_url="", site_token=False)


def test_all_fine():
    assert selfcheck.problems(**BASE) == []


def test_problems_found():
    bad = dict(BASE, db_available=False, camera_states=["missing", "empty"], atem_enabled=True, site_enabled=True,
               site_url="https://x", site_token=True, site_status="Keine Verbindung zur Website (x).")
    found = selfcheck.problems(**bad)
    assert len(found) == 4 and "Kamera 1" in found[1]
