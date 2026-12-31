"""Regeln der Sprachsteuerung (reine Logik, ohne Qt): Liederbücher, Vorrang der Präfixe, Punkte und Schwellen.

Liegen in ``voice_rules.json`` im Datenordner des Programms. Die Datei enthält nur, was man ändern will; fehlende Teile
kommen aus ``DEFAULT_RULES``. Ein neues Liederbuch ist ein weiterer Eintrag unter ``"bücher"``. Die Stichwörter („Lied“,
„Lasst uns … singen“) stehen weiterhin in den Einstellungen."""
import json
import logging
import os
import re
from dataclasses import dataclass, field

log = logging.getLogger(__name__)

FILE_NAME = "voice_rules.json"

DEFAULT_RULES = {
    "bücher": [
        {"präfix": "", "wörter": ["rot", "blau"]},
        {"präfix": "s", "wörter": ["schwarz", "jugendlieder"]},
        {"präfix": "g", "wörter": ["grün", "gruen"]},
        {"präfix": "m", "wörter": ["pink", "rosa"]},
    ],
    # Zusatzpunkte, wenn kein Buch genannt wurde: das Präfix des Stichworts („Lied = p“) bekommt „stichwort“,
    # alle anderen den Wert aus „vorrang“ (Präfix → Punkte), sonst „sonst“.
    "vorrang": {"p": 25},
    "punkte": {"zahl": 40, "buch": 30, "stichwort": 25, "sonst": 10, "ähnlich": -10, "gelernt": 100},
    # auto: ab so vielen Punkten darf automatisch geladen werden · margin: so viel Vorsprung vor dem Zweiten nötig ·
    # liste: so viele Vorschläge werden gezeigt
    "schwellen": {"auto": 60, "margin": 15, "liste": 5},
}


@dataclass
class Rules:
    books: list = field(default_factory=list)           # [(präfix, [wortanfang, …]), …]
    vorrang: dict = field(default_factory=dict)
    points: dict = field(default_factory=dict)
    limits: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)        # Hinweise zu Fehlern in der Datei

    def prefixes(self) -> set:
        return {prefix for prefix, _words in self.books}


def _merged(user: dict, warnings: list) -> dict:
    rules = json.loads(json.dumps(DEFAULT_RULES))       # tiefe Kopie
    for key, value in user.items():
        if key not in rules:
            warnings.append(f"Unbekannter Eintrag „{key}“ wird ignoriert.")
        elif isinstance(rules[key], dict) and isinstance(value, dict):
            rules[key].update(value)
        elif isinstance(rules[key], list) and isinstance(value, list):
            rules[key] = value
        else:
            warnings.append(f"„{key}“ hat die falsche Form.")
    return rules


def from_dict(user: dict) -> Rules:
    warnings = []
    data = _merged(user if isinstance(user, dict) else {}, warnings)
    books = []
    for entry in data["bücher"]:
        prefix = str(entry.get("präfix", "")).strip().lower() if isinstance(entry, dict) else None
        words = [str(w).strip().lower() for w in entry.get("wörter", []) if str(w).strip()] if isinstance(entry, dict) else []
        if prefix is None or not re.fullmatch(r"[a-zäöü]{0,3}", prefix) or not words:
            warnings.append(f"Liederbuch {entry!r}: „präfix“ (0–3 Buchstaben) und „wörter“ werden gebraucht.")
            continue
        books.append((prefix, words))
    numbers = {}
    for section in ("punkte", "schwellen", "vorrang"):
        numbers[section] = {}
        for key, value in data[section].items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                numbers[section][str(key).lower()] = value
            else:
                warnings.append(f"{section} / {key}: Zahl erwartet.")
    return Rules(books, numbers["vorrang"], numbers["punkte"], numbers["schwellen"], warnings)


def default() -> Rules:
    return from_dict({})


def path() -> str:
    from paths import user_data_dir
    return str(user_data_dir() / FILE_NAME)


def load(file: str = "") -> Rules:
    """Regeln aus der Datei; fehlt sie oder ist sie kaputt, gelten die Standardregeln (Fehler stehen in ``warnings``)."""
    file = file or path()
    try:
        with open(file, encoding="utf-8") as handle:
            user = json.load(handle)
    except FileNotFoundError:
        return default()
    except (OSError, ValueError) as exc:
        rules = default()
        rules.warnings.append(f"{FILE_NAME} lässt sich nicht lesen ({exc}); es gelten die Standardregeln.")
        return rules
    return from_dict(user)


def ensure_file(file: str = "") -> str:
    """Legt die Datei mit den Standardregeln an, wenn es sie noch nicht gibt (zum Bearbeiten). Gibt den Pfad zurück."""
    file = file or path()
    if not os.path.exists(file):
        with open(file, "w", encoding="utf-8") as handle:
            json.dump(DEFAULT_RULES, handle, ensure_ascii=False, indent=2)
    return file


# --- Liederbücher bearbeiten (Einstellungen → Sprache) -------------------------------------------------------------------
def books_to_text(books: list) -> str:
    """Eine Zeile je Liederbuch: „rot, blau =“ (ohne Präfix) oder „schwarz, jugendlieder = s“."""
    return "\n".join(f"{', '.join(words)} = {prefix}".rstrip() for prefix, words in books)


def parse_books_text(text: str):
    """Gegenstück zu ``books_to_text``. Gibt ``(bücher, fehler)`` zurück; ungültige Zeilen werden übersprungen.
    ``bücher`` hat die Form von ``DEFAULT_RULES["bücher"]``."""
    books, errors = [], []
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        left, sep, right = line.partition("=")
        words = [w.strip().lower() for w in re.split(r"[,;]", left) if w.strip()]
        prefix = right.strip().lower()
        if not sep or not words or not re.fullmatch(r"[a-zäöü]{0,3}", prefix):
            errors.append(f"Zeile {number}: „{line}“ – erwartet „Farbe, Farbe = Präfix“ (Präfix 0–3 Buchstaben).")
            continue
        books.append({"präfix": prefix, "wörter": words})
    return books, errors


def save_books(books: list, file: str = "") -> None:
    """Schreibt nur ``"bücher"`` in die Regeldatei; alles andere in der Datei bleibt erhalten."""
    file = file or path()
    try:
        with open(file, encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data["bücher"] = books
    with open(file, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)


def book_label(words: list, prefix: str) -> str:
    """Anzeigename eines Liederbuchs, z. B. „Rot / Blau“."""
    return " / ".join(w.capitalize() for w in words) + (f" ({prefix})" if prefix else " (ohne Präfix)")
