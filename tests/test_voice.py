"""Sprachsteuerung: Befehle verstehen und Sprache aus dem Mikrofonstrom schneiden (ohne Mikrofon)."""
from array import array

from services import voice_commands as vc
from services.voice_audio import SpeechSegmenter, resample


def _p(text, keyword="Computer"):
    return vc.parse(text, keyword)


def _song(text, keyword="Computer"):
    command = _p(text, keyword)
    assert command is not None and command.kind == vc.SONG, (text, command)
    return command.text


def test_liednummern():
    assert _song("Computer, Lied 512.") == "512"
    assert _song("computer lied p 102") == "p102"
    assert _song("Computer p102") == "p102"
    assert _song("Computer Nummer zweihundertzwölf") == "212"
    assert _song("Computer Lied zweihundert zwölf") == "212"
    assert _song("Computer Lied eins null zwei") == "102"
    assert _song("Computer Lied einundzwanzig") == "21"
    assert _song("Computer Lied 1 0 2") == "102"
    assert _song("Computer s 200") == "s200"


def test_titel_und_textstellen():
    assert _song("Computer Lied Großer Gott") == "großer gott"
    assert _song("Computer Text Ehre sei Gott in der Höhe") == "ehre sei gott in der höhe"


def test_stichwort_pflicht_und_unschaerfe():
    assert _p("Lied 512") is None                      # ohne Stichwort nichts tun
    assert _p("wir singen jetzt Lied 512") is None
    assert _p("Komputer Lied 5").text == "5"           # leicht anders erkannt
    assert _p("hallo computer zurück").kind == vc.PREV
    assert _p("Liedmanager lied 7", "LiedManager").text == "7"


def test_steuerbefehle():
    assert _p("Computer zeigen").kind == vc.SHOW
    assert _p("Computer Beamer").kind == vc.SHOW
    assert _p("Computer schließen").kind == vc.CLOSE
    assert _p("Computer weiter").kind == vc.NEXT
    assert _p("Computer zurück").kind == vc.PREV
    assert _p("Computer") is None


def test_sprachabschnitte():
    quiet = array("h", [0] * 1600)
    loud = array("h", [8000, -8000] * 800)
    seg = SpeechSegmenter()
    out = []
    for chunk in [quiet] * 3 + [loud] * 5 + [quiet] * 10:
        out += seg.feed(chunk)
    assert len(out) == 1 and len(out[0]) >= 5 * 1600
    assert not [x for chunk in [quiet] * 20 for x in seg.feed(chunk)]   # Stille ergibt nichts
    assert len(resample(array("h", [1] * 48000), 48000)) == 16000


def test_geraeuschbeschriftungen_und_lauter_raum():
    import types, sys
    sys.modules.setdefault("PyQt6", types.ModuleType("PyQt6"))
    from services.voice import _is_noise_label
    assert _is_noise_label("[Musik]") and _is_noise_label("*Klingeln*") and _is_noise_label("(Lebhafte Musik)")
    assert not _is_noise_label("Computer, Lied 512")
    # Dauerhaft lauter Raum (Pegel 0,05 über der Schwelle): wird nicht als Sprache gewertet, Sprache darüber schon
    hum = array("h", [1700, -1700] * 800)
    speech = array("h", [9000, -9000] * 800)
    seg = SpeechSegmenter(threshold=0.02)
    out = []
    for chunk in [hum] * 40:
        out += seg.feed(chunk)
    assert out == []
    for chunk in [speech] * 6 + [hum] * 15:
        out += seg.feed(chunk)
    assert len(out) == 1


def test_stichwort_lied():
    assert vc.parse("Lied 512").text == "512"
    assert vc.parse("Lied 512.", "Lied").text == "512"
    assert vc.parse("Lied p 102").text == "p102"
    assert vc.parse("Lied zweihundertzwölf").text == "212"
    assert vc.parse("Lied Nummer 303").text == "303"
    assert vc.parse("Lied Großer Gott").text == "großer gott"
    assert vc.parse("Lied zeigen").kind == vc.SHOW
    assert vc.parse("Lied schließen").kind == vc.CLOSE
    assert vc.parse("Lied weiter").kind == vc.NEXT
    assert vc.parse("Lied") is None
    assert vc.parse("Nummer 512") is None                    # ohne Stichwort nichts tun


def test_mehrere_stichwoerter_mit_praefix():
    keys = vc.parse_keywords("Lied =\nPsalm, Choral = p\nSpruch = s")
    assert keys == [("Lied", ""), ("Psalm", "p"), ("Choral", "p"), ("Spruch", "s")]
    assert vc.parse("Lied 512", keys).text == "512"
    assert vc.parse("Psalm 23", keys).text == "p23"
    assert vc.parse("Choral zweihundert", keys).text == "p200"
    assert vc.parse("Spruch eins null zwei", keys).text == "s102"
    assert vc.parse("Psalm s 5", keys).text == "s5"               # ausdrücklicher Buchstabe gilt
    assert vc.parse("Psalm Großer Gott", keys).text == "großer gott"
    assert vc.parse("Psalm zeigen", keys).kind == vc.SHOW
    assert vc.parse("Hymne 3", keys) is None
    assert vc.parse_keywords("") == []


def test_stichwort_mit_auslassung():
    keys = vc.parse_keywords("Lied =\nLasst uns ... singen =\nWir singen … = p")
    assert ("Lasst uns ... singen", "") in keys
    assert vc.parse("Lasst uns Lied 512 singen", keys).text == "512"
    assert vc.parse("Lasst uns das Lied 512 singen.", keys).text == "512"
    assert vc.parse("Lasst uns Großer Gott singen", keys).text == "großer gott"
    assert vc.parse("Wir singen 23", keys).text == "p23"
    assert vc.parse("Lasst uns singen", keys) is None
    assert vc.parse("Lasst uns 512", keys) is None              # Ende „singen“ fehlt
    assert vc.normalize_phrase("Lied 512.") == "lied 512"


def test_lernen(tmp):
    import os
    from services.voice_learning import VoiceLearning
    path = os.path.join(str(tmp), "voice_learning.json")
    learning = VoiceLearning(path)
    assert learning.lookup("lied 512") is None
    learning.accepted("lied 512", "512")
    assert learning.lookup("lied 512") == "512"
    learning.rejected("lied 512", "512", "p102")                 # stattdessen p102 gewählt
    assert VoiceLearning(path).lookup("lied 512") == "p102"      # bleibt nach Neustart erhalten
    assert learning.lookup("lied 513") is None                   # andere Nummer: nichts Gelerntes
    learning.reset()
    assert VoiceLearning(path).lookup("lied 512") is None


def test_falsche_eingaben_und_buchmuster():
    # Nach dem „=“ steht kein Präfix, sondern weitere Wörter: gelten als zusätzliche Stichwörter ohne Präfix
    keys = vc.parse_keywords("Lied = Lasst uns singen, wir singen")
    assert [k for k, _ in keys] == ["Lied", "lasst uns singen", "wir singen"] and all(p == "" for _, p in keys)
    assert vc.parse("Lied 1", keys).text == "1"
    # Liederbuch am Ende: „Wir singen 30 aus dem schwarzen“ = s30
    keys = vc.parse_keywords("Lied =\nWir singen ... aus dem schwarzen = s\nWir singen ... =")
    assert vc.parse("wir singen 30 aus dem schwarzen", keys).text == "s30"
    assert vc.parse("Wir singen 4 aus dem Schwarz.", keys).text == "s4"
    assert vc.parse("Wir singen 7 aus den schwarzen", keys).text == "s7"     # „den“ statt „dem“
    assert vc.parse("wir singen 102", keys).text == "102"


def test_nummer_mit_liederbuch():
    assert vc.parse("Lied dreißig aus dem schwarzen", "Lied").text == "30 aus dem schwarzen"
    assert vc.parse("Lied 30 aus dem Schwarzen", "Lied").text == "30 aus dem schwarzen"
    assert vc.parse("Lied Großer Gott", "Lied").text == "großer gott"


def test_liederbuch_lernen(tmp):
    import os
    from services.voice_learning import VoiceLearning
    learning = VoiceLearning(os.path.join(str(tmp), "voice_learning.json"))
    assert learning.book_prefix("aus dem schwarzen") is None
    learning.learn_book("aus dem schwarzen", "s")
    assert learning.book_prefix("aus dem schwarzen") == "s"
    assert learning.book_prefix("aus dem schwarz") == "s"        # leicht anders erkannt
    learning.learn_book("aus dem grünen", "")
    assert learning.book_prefix("aus dem grünen") == ""          # Buch ohne Präfix


def test_feste_liederbuecher():
    keys = vc.parse_keywords("Lied = p\nLasst uns ... singen = p")
    assert vc.parse("Lied 12", keys).text == "p12"                # ohne Buch: Präfix p
    command = vc.parse("Lied 30 aus dem roten", keys)
    assert command.text == "30 aus dem roten" and command.prefix == "p"
    assert vc.book_prefix("aus dem roten") == "" and vc.book_prefix("aus dem blauen liederbuch") == ""
    assert vc.book_prefix("aus dem schwarzen") == "s" and vc.book_prefix("aus dem jugendliederbuch") == "s"
    assert vc.book_prefix("aus dem schwarzen feiert jesus") == "s"
    assert vc.book_prefix("aus dem grünen") == "g"
    assert vc.book_prefix("aus dem pinken feiert jesus") == "m"
    assert vc.book_prefix("feiert jesus") is None                  # allein nicht eindeutig (schwarz oder pink)
    assert vc.book_prefix("aus dem gelben") is None
