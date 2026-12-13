"""Sprachbefehle verstehen (reine Logik, ohne Mikrofon und ohne Qt).

Der erkannte Satz beginnt mit dem Stichwort („Computer, Lied 512“). Danach folgt ein Befehl:

* ``Lied 512`` / ``Nummer p 102`` / ``Lied zweihundert``  → Liednummer suchen
* ``Lied Großer Gott`` / ``Text Ehre sei Gott``              → nach Titel bzw. Textstelle suchen
* ``zeigen`` / ``Beamer``                                    → gewähltes Lied auf dem Beamer zeigen
* ``schließen`` / ``Ende``                                   → Beamer schließen
* ``weiter`` / ``zurück``                                    → in der Galerie ein Bild vor / zurück
"""
import difflib
import re
from dataclasses import dataclass

SONG = "song"        # text = Suchtext (Nummer oder Titel/Textstelle)
SHOW = "show"
CLOSE = "close"
NEXT = "next"
PREV = "prev"

_UNITS = {"null": 0, "ein": 1, "eins": 1, "eine": 1, "zwei": 2, "zwo": 2, "drei": 3, "vier": 4, "fünf": 5, "fuenf": 5,
          "sechs": 6, "sieben": 7, "acht": 8, "neun": 9, "zehn": 10, "elf": 11, "zwölf": 12, "zwoelf": 12,
          "dreizehn": 13, "vierzehn": 14, "fünfzehn": 15, "fuenfzehn": 15, "sechzehn": 16, "siebzehn": 17,
          "achtzehn": 18, "neunzehn": 19}
_TENS = {"zwanzig": 20, "dreißig": 30, "dreissig": 30, "vierzig": 40, "fünfzig": 50, "fuenfzig": 50, "sechzig": 60,
         "siebzig": 70, "achtzig": 80, "neunzig": 90}
_LETTER_WORDS = {"p": "p", "pe": "p", "s": "s", "es": "s", "e": "e", "b": "b", "be": "b", "c": "c", "ce": "c",
                 "d": "d", "de": "d", "g": "g", "ge": "g", "h": "h", "ha": "h", "k": "k", "ka": "k"}

_SONG_WORDS = {"lied", "nummer", "nr", "titel", "text", "song", "liednummer", "gesang"}
_SHOW_WORDS = {"zeigen", "zeige", "anzeigen", "beamer", "projizieren", "starten", "öffnen", "oeffnen", "los"}
_CLOSE_WORDS = {"schließen", "schliessen", "schließe", "schliesse", "ende", "beenden", "stopp", "stop", "aus", "fertig"}
_NEXT_WORDS = {"weiter", "nächste", "naechste", "nächstes", "naechstes", "nächster", "vor", "vorwärts"}
_PREV_WORDS = {"zurück", "zurueck", "vorherige", "vorheriges", "vorheriger", "rückwärts"}


@dataclass(frozen=True)
class Command:
    kind: str
    text: str = ""
    prefix: str = ""         # Standard-Präfix des Stichworts (gilt, wenn weder Buchstabe noch Liederbuch genannt wurde)
    number: int = None       # gesprochene Nummer (None bei Titel/Textstelle)
    explicit: bool = False   # Buchstabe wurde ausdrücklich genannt („p 102“): ``text`` enthält ihn


# Liederbücher, die man hinter der Nummer nennt („30 aus dem schwarzen“): Wortanfang → Präfix („“ = ohne Präfix)
BOOKS = (
    (("rot", "blau"), ""),
    (("schwarz", "jugendlieder"), "s"),
    (("grün", "gruen"), "g"),
    (("pink", "rosa"), "m"),
)


def book_prefix(words: str, books=None):
    """Präfix zu einem Liederbuch-Satz („aus dem roten“ → ``""``, „aus dem schwarzen“ → ``"s"``), sonst ``None``.
    Das erste erkannte Buchwort zählt („schwarzen feiert jesus“ → s, „pinken feiert jesus“ → m)."""
    for word in _clean_words(words):
        for stems, prefix in (BOOKS if books is None else [(w, p) for p, w in books]):
            for stem in stems:
                if word.startswith(stem) or (len(word) >= 5 and difflib.SequenceMatcher(None, word[:len(stem) + 2], stem).ratio() >= 0.8):
                    return prefix
    return None


def _clean_words(text: str) -> list:
    text = (text or "").lower()
    text = re.sub(r"(?<=\d)[.,](?=\s|$)", "", text)            # „512.“ → „512“
    text = re.sub(r"[^\w\säöüß-]", " ", text)
    return [w for w in re.split(r"[\s-]+", text) if w]


def _small(word: str):
    """0–99 aus einem Zahlwort („einundzwanzig“), sonst None."""
    if word in _UNITS:
        return _UNITS[word]
    if word in _TENS:
        return _TENS[word]
    match = re.match(r"^(.+?)und(.+)$", word)
    if match and match.group(1) in _UNITS and match.group(2) in _TENS and 1 <= _UNITS[match.group(1)] <= 9:
        return _UNITS[match.group(1)] + _TENS[match.group(2)]
    return None


def _hundreds(word: str):
    """0–999 aus einem zusammengeschriebenen Zahlwort („zweihundertfünfzehn“), sonst None."""
    small = _small(word)
    if small is not None:
        return small
    match = re.match(r"^(?:(.+?))?hundert(.*)$", word)
    if not match:
        return None
    head, tail = match.group(1), match.group(2)
    hundreds = 1 if not head else _small(head)
    if hundreds is None or not 1 <= hundreds <= 9:
        return None
    if tail.startswith("und"):
        tail = tail[3:]
    rest = 0 if not tail else _small(tail)
    return None if rest is None else hundreds * 100 + rest


def parse_number(words: list):
    """Liedzahl aus den ersten Wörtern: ``["512"]``, ``["zweihundert", "zwölf"]``, ``["eins", "null", "zwei"]``.
    Liefert ``(zahl, verbrauchte_wörter)`` oder ``None``."""
    if not words:
        return None
    first = words[0]
    if first.isdigit():
        used = 1
        digits = first
        while len(digits) < 3 and used < len(words) and words[used].isdigit() and len(words[used]) == 1 and len(first) == 1:
            digits += words[used]           # „1 0 2“
            used += 1
        return int(digits), used
    # Ziffern einzeln gesprochen („eins null zwei“): nur Wörter 0–9
    singles = []
    for word in words[:3]:
        value = _UNITS.get(word)
        if value is None or value > 9:
            break
        singles.append(value)
    value = _hundreds(first)
    if value is not None:
        # „zweihundert zwölf“ (getrennt gesprochen)
        if first.endswith("hundert") and len(words) > 1:
            rest = _small(words[1].removeprefix("und")) if words[1].startswith("und") else _small(words[1])
            if rest is not None:
                return value + rest, 2
        if len(singles) >= 2 and value < 10:     # „eins null zwei“ statt „eins“
            return int("".join(map(str, singles))), len(singles)
        return value, 1
    return None


def _strip_keyword(words: list, keyword: str):
    """Entfernt das Stichwort am Satzanfang (unscharf, weil die Erkennung es oft leicht anders schreibt).
    Liefert die restlichen Wörter oder ``None``, wenn der Satz nicht mit dem Stichwort beginnt."""
    key_words = _clean_words(keyword)
    if not key_words:
        return words
    target = "".join(key_words)
    for count in range(len(key_words), len(key_words) + 2):        # Stichwort evtl. in zwei Wörter zerlegt
        if count > len(words):
            break
        heard = "".join(words[:count])
        if heard == target or difflib.SequenceMatcher(None, heard, target).ratio() >= 0.8:
            return words[count:]
    # Füllwörter vor dem Stichwort („ähm computer …“, „hallo computer …“)
    if len(words) > 1 and words[0] in {"ähm", "äh", "hm", "hey", "hallo", "ok", "okay"}:
        return _strip_keyword(words[1:], keyword)
    return None


def normalize_phrase(text: str) -> str:
    """Satz in einheitlicher Form (Kleinbuchstaben, ohne Satzzeichen) – Schlüssel für das Gelernte."""
    return " ".join(_clean_words(text))


_FILLER = {"das", "die", "den", "dem", "gemeinsam", "bitte", "mal", "nun", "jetzt", "noch", "unser", "unsere", "unter"}


def _match_pattern(words: list, pattern: str):
    """Stichwort mit Auslassung („lasst uns … singen“): Anfang und Ende müssen passen, dazwischen steht das Lied.
    Liefert die Wörter dazwischen oder ``None``."""
    head, _, tail = re.sub(r"\.{3}|…", "…", pattern).partition("…")
    head_words, tail_words = _clean_words(head), _clean_words(tail)

    def same(heard: str, wanted: str) -> bool:
        if heard == wanted:
            return True
        ratio = difflib.SequenceMatcher(None, heard, wanted).ratio()
        return ratio >= (0.66 if len(wanted) <= 4 else 0.8)         # kurze Wörter („dem“/„den“) dürfen einen Buchstaben abweichen

    if len(words) < len(head_words) + len(tail_words) + 1:
        return None
    if not all(same(w, k) for w, k in zip(words, head_words)):
        return None
    if tail_words and not all(same(w, k) for w, k in zip(words[len(words) - len(tail_words):], tail_words)):
        return None
    middle = words[len(head_words):len(words) - len(tail_words)]
    while len(middle) > 1 and middle[0] in _FILLER:
        middle = middle[1:]
    return middle or None


def parse_keywords(text: str) -> list:
    """Stichwörter aus dem Einstellungstext. Eine Zeile je Gruppe: ``Wort1, Wort2 = Präfix`` (ohne Präfix: nur ``Wort``
    oder ``Wort =``). Liefert ``[(wort, präfix), …]``; z. B. „Psalm = p“ → Psalm 23 sucht p23."""
    result = []
    for line in (text or "").replace(";", "\n").splitlines():
        words, _, rest = line.partition("=")
        rest = rest.strip().lower()
        prefix = ""
        extra = []
        if re.fullmatch(r"[a-zäöü]{1,3}", rest):
            prefix = rest                                    # gültiges Präfix: ein bis drei Buchstaben
        elif rest:
            extra = rest.split(",")                          # nach „=“ stehen weitere Wörter statt eines Präfix
        for word in words.split(",") + extra:
            word = word.strip()
            if word and all(word.lower() != known.lower() for known, _ in result):
                result.append((word, prefix))
    return result


def parse(text: str, keyword="Lied"):
    """Befehl aus einem erkannten Satz. ``keyword``: ein Wort oder eine Liste ``[(wort, präfix), …]``.
    ``None``, wenn kein Stichwort am Anfang steht oder nichts Verständliches folgt."""
    keywords = [(keyword, "")] if isinstance(keyword, str) else list(keyword)
    cleaned = _clean_words(text)
    words, prefix = None, ""
    for word, word_prefix in sorted(keywords, key=lambda item: -len(item[0])):    # längere Stichwörter zuerst
        pattern = "…" in word or "..." in word
        words = _match_pattern(cleaned, word) if pattern else _strip_keyword(cleaned, word)
        if words is not None:
            prefix = word_prefix
            break
    if not words:
        return None
    head = words[0]
    if len(words) == 1:
        if head in _SHOW_WORDS:
            return Command(SHOW)
        if head in _CLOSE_WORDS:
            return Command(CLOSE)
        if head in _NEXT_WORDS:
            return Command(NEXT)
        if head in _PREV_WORDS:
            return Command(PREV)
    if head in {"zeige", "zeigen"} and len(words) > 1:           # „zeige Lied 512“
        words = words[1:]
        head = words[0]
    if head in _SONG_WORDS:
        words = words[1:]
    elif head == "lied" or not words:
        return None
    if not words:
        return None

    if words[0] in _LETTER_WORDS and len(words) > 1:
        number = parse_number(words[1:])
        if number is not None:
            return Command(SONG, f"{_LETTER_WORDS[words[0]]}{number[0]}", number=number[0], explicit=True)   # genannter Buchstabe gilt
    match = re.match(r"^([a-z])(\d+)$", words[0])                 # „p102“
    if match:
        return Command(SONG, f"{match.group(1)}{int(match.group(2))}", number=int(match.group(2)), explicit=True)
    number = parse_number(words)
    if number is not None and number[1] == len(words):
        return Command(SONG, f"{prefix}{number[0]}", prefix, number[0])
    if number is not None and words[number[1]] in {"aus", "im", "in", "vom", "von"}:
        return Command(SONG, f"{number[0]} {' '.join(words[number[1]:])}", prefix, number[0])    # „30 aus dem schwarzen“ (Liederbuch)
    return Command(SONG, " ".join(words))                         # Titel oder Textstelle
