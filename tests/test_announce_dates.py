from datetime import date

from services.announce_dates import process, process_line

TODAY = date(2026, 1, 12)


def test_heute_ersetzen():
    assert process_line("Gemeindeabend am 12.01 um 19 Uhr", TODAY) == ("Gemeindeabend am HEUTE um 19 Uhr", False)
    assert process_line("12.01.", TODAY)[0] == "HEUTE"
    assert process_line("Sonntag, 12.1.2026 Kaffee", TODAY)[0] == "Sonntag, HEUTE Kaffee"


def test_vergangenes_loeschen():
    assert process_line("Frauenfrühstück 11.01", TODAY) == ("", True)
    assert process_line("Fest 01.01.2026", TODAY)[1] is True


def test_zukunft_bleibt():
    assert process_line("Hauskreis 13.01", TODAY) == ("Hauskreis 13.01", False)
    assert process_line("Hauskreis 12.12", TODAY)[1] is False            # Dezember: noch dieses Jahr
    assert process_line("Fest 05.01.2027", TODAY)[1] is False


def test_jahreswechsel():
    assert process_line("Neujahrsempfang 05.01", date(2026, 12, 28))[1] is False   # gemeint ist Januar 2027
    assert process_line("Silvester 31.12", date(2027, 1, 2))[1] is True


def test_uhrzeit_ist_kein_datum():
    assert process_line("Beginn 10.30 Uhr", TODAY) == ("Beginn 10.30 Uhr", False)
    assert process_line("Preis 3,50 und 2.5 kg", TODAY)[1] is False
    assert process_line("Ungültig 31.02", TODAY) == ("Ungültig 31.02", False)


def test_mehrere_daten():
    assert process_line("Freizeit 10.01 – 14.01", TODAY) == ("Freizeit 10.01 – 14.01", False)   # läuft noch
    assert process_line("Freizeit 10.01 – 11.01", TODAY)[1] is True
    assert process_line("Von 12.01 bis 15.01", TODAY)[0] == "Von HEUTE bis 15.01"


def test_ganze_liste():
    lines, changed = process(["Willkommen", "Alt 05.01", "Heute 12.01", "Später 20.01"], TODAY)
    assert lines == ["Willkommen", "Heute HEUTE", "Später 20.01"] and changed
    assert process(["Willkommen"], TODAY) == (["Willkommen"], False)
