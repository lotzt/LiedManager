"""Einrichtungsassistent: Auswertung der Prüfseite von remote.php."""
from services import site_setup

GOOD = """LiedManager – Website-Steuerung

PHP 7.4 oder neuer: OK
Verbindung per HTTPS: OK
Zugangsdatei: liedmanager-zugang.php
Zugangsdaten eingetragen (TOKEN, PIN, Datenbank): OK
Diese Datei: remote.php (auf dem Server geändert: 01.01.2027 10:00:00)
Datenbank: OK
"""


def test_good_page():
    results = site_setup.evaluate_check_page(GOOD)
    assert results and all(ok for _l, ok, _h in results)


def test_bad_page():
    text = GOOD.replace("Datenbank: OK", "Datenbank: FEHLER – Name, Benutzer und Passwort prüfen")
    results = site_setup.evaluate_check_page(text)
    assert [label for label, ok, _h in results if not ok] == ["Datenbank"]


def test_run_rejects_http():
    results = site_setup.run("http://example.org/remote.php", "x")
    assert results[0][1] is False
