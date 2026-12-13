"""Liednummer aus dem Sprachbefehl bewerten (reine Logik, ohne Qt).

``analyze`` zerlegt einen Befehl in Signale (Nummer, genanntes Buch/Präfix, gelernter Treffer), ``rank`` vergibt für jedes
passende Lied Punkte mit Begründung. Genug Punkte und genug Vorsprung → laden, sonst die besten Vorschläge zeigen."""
import re
from dataclasses import dataclass, field

from services import voice_commands as vc

LOAD, LIST, NONE = "load", "list", "none"

_ONES = ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn", "elf", "zwölf", "dreizehn",
         "vierzehn", "fünfzehn", "sechzehn", "siebzehn", "achtzehn", "neunzehn"]
_TENS = {2: "zwanzig", 3: "dreißig", 4: "vierzig", 5: "fünfzig", 6: "sechzig", 7: "siebzig", 8: "achtzig", 9: "neunzig"}


def number_words(n: int) -> str:
    """Zahlwort 0–999 („212“ → „zweihundertzwölf“); größere Zahlen als Ziffern."""
    if n < 20:
        return _ONES[n]
    if n < 100:
        unit, ten = n % 10, _TENS[n // 10]
        return ten if not unit else ("ein" if unit == 1 else _ONES[unit]) + "und" + ten
    if n < 1000:
        head = ("ein" if n // 100 == 1 else _ONES[n // 100]) + "hundert"
        return head + (number_words(n % 100) if n % 100 else "")
    return str(n)


def sounds_similar(a: int, b: int) -> bool:
    """Das eine Zahlwort endet auf dem anderen („zehn“ / „vierzehn“): so verwechselt Whisper gern. Nur bis 99."""
    if a == b or a >= 100 or b >= 100:
        return False                                            # nur kleine Zahlen: „512“ und „12“ sind keine Verwechslung
    x, y = number_words(a), number_words(b)
    short, long = sorted((x, y), key=len)
    return len(short) >= 4 and long.endswith(short)


def split_number(nummer):
    """``"p102"`` → ``("p", 102)``; ohne Ziffern ``None``."""
    match = re.fullmatch(r"([a-zäöü]*)0*(\d+)", str(nummer).lower().replace(" ", ""))
    return (match.group(1), int(match.group(2))) if match else None


@dataclass
class Signals:
    """Was der Satz über das gemeinte Lied verrät."""
    number: int = None
    forced: str = None            # Präfix steht fest (Buchstabe genannt, Buch erkannt, Gelerntes); "" = ohne Präfix
    why_forced: str = ""
    keyword_prefix: str = ""      # Präfix des Stichworts, zählt nur, wenn nichts feststeht
    book: str = ""                # genannte Buchwörter („aus dem schwarzen“)
    unknown_book: bool = False    # Buchwörter genannt, aber keiner Regel zuzuordnen
    learned: str = ""             # gelernter Suchtext zu diesem Satz
    title: str = ""               # Titel-/Textsuche statt Nummer


def analyze(command: vc.Command, rules, learning=None, phrase: str = "") -> Signals:
    """Signale zu einem ``SONG``-Befehl. ``learning`` (``VoiceLearning``) liefert Gelerntes zum Satz und zu Buchwörtern."""
    sig = Signals(keyword_prefix=command.prefix)
    learned = learning.lookup(phrase) if learning is not None and phrase else None
    if learned:
        parts = split_number(learned)
        if parts:
            sig.number, sig.forced, sig.why_forced, sig.learned = parts[1], parts[0], "gelernt", learned
            return sig
    if command.number is None:
        sig.title = command.text
        return sig
    sig.number = command.number
    if command.explicit:
        sig.forced, sig.why_forced = split_number(command.text)[0], "Buchstabe genannt"
        return sig
    match = re.match(r"^\d+\s+(\D.*)$", command.text)
    if match:
        sig.book = match.group(1).strip()
        prefix = learning.book_prefix(sig.book) if learning is not None else None
        if prefix is None:
            prefix = vc.book_prefix(sig.book, rules.books)
        if prefix is None:
            sig.unknown_book = True
        else:
            sig.forced, sig.why_forced = prefix, f"Buch „{sig.book}“"
    return sig


@dataclass
class Candidate:
    song: object
    score: int
    reasons: list = field(default_factory=list)


@dataclass
class Ranking:
    candidates: list              # absteigend nach Punkten
    decision: str                 # LOAD, LIST oder NONE
    note: str = ""


def rank(songs, sig: Signals, rules) -> Ranking:
    """Bewertet alle Lieder zur Nummer in ``sig`` (``SongSummary`` mit ``nummer``)."""
    if sig.number is None:
        return Ranking([], NONE, "Titel-/Textsuche")
    pts, limits = rules.points, rules.limits
    found = []
    for song in songs:
        parts = split_number(song.nummer)
        if parts is None:
            continue
        prefix, digits = parts
        if sig.forced is not None and prefix != sig.forced:
            continue                                            # genanntes Präfix/Buch gilt streng
        reasons, score = [], 0
        if digits == sig.number:
            score = pts.get("zahl", 0)
            reasons.append((f"Zahl {digits} passt", score))
        elif sounds_similar(sig.number, digits):
            score = pts.get("zahl", 0) + pts.get("ähnlich", 0)
            reasons.append((f"Zahl klingt ähnlich ({digits} statt {sig.number})", score))
        else:
            continue
        if sig.forced is not None:
            bonus = pts.get("gelernt", 0) if sig.why_forced == "gelernt" else pts.get("buch", 0)
            reasons.append((f"{sig.why_forced}: Präfix „{prefix}“", bonus))
            score += bonus
        else:
            bonus = (pts.get("stichwort", 0) if prefix == sig.keyword_prefix
                     else rules.vorrang.get(prefix, pts.get("sonst", 0)))
            reasons.append((f"Präfix „{prefix}“", bonus))
            score += bonus
        found.append(Candidate(song, int(score), reasons))
    found.sort(key=lambda c: -c.score)
    found = found[:max(1, int(limits.get("liste", 5)))] if found else found
    if not found:
        return Ranking([], NONE, "kein Lied mit dieser Nummer")
    if sig.unknown_book:
        return Ranking(found, LIST, f"Buch „{sig.book}“ unbekannt: Auswahl")
    lead = found[0].score - (found[1].score if len(found) > 1 else 0)
    if found[0].score >= limits.get("auto", 60) and (len(found) == 1 or lead >= limits.get("margin", 15)):
        return Ranking(found, LOAD, "eindeutig")
    if len(found) == 1:
        return Ranking(found, LIST, f"zu wenige Punkte ({found[0].score})")
    return Ranking(found, LIST, f"knapp: Vorsprung nur {lead}")


@dataclass
class Evaluation:
    """Ergebnis für einen gehörten Satz (für Ausführung und Test-Fenster)."""
    raw: str
    phrase: str
    command: object
    signals: Signals = None
    ranking: Ranking = None
