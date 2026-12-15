"""Bilderfolgen für bestimmte Termine vormerken (reine Logik, ohne Qt).

Ein Eintrag: ``{"date": "2026-12-20", "paths": [...], "loaded": false}``. Am Tag des Termins kommen die Dateien in die
Ablage (``loaded`` wird gesetzt); nach dem Termin wird der Eintrag samt Dateien gelöscht. Mehrere Einträge pro Tag sind möglich."""
import json
import os
import re
from datetime import date

NAME_PREFIX = re.compile(r"^@(\d{4})-(\d{2})-(\d{2})@(.+)$")


def split_name(name: str):
    """``"@2026-12-20@film.mp4"`` → ``(date(2026, 12, 20), "film.mp4")``; ohne Termin ``(None, name)``."""
    match = NAME_PREFIX.match(name or "")
    if not match:
        return None, name
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3))), match.group(4)
    except ValueError:
        return None, name


def load(file: str) -> list:
    try:
        with open(file, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return []
    plans = []
    for entry in data if isinstance(data, list) else []:
        try:
            day = date.fromisoformat(str(entry["date"]))
        except (KeyError, ValueError, TypeError):
            continue
        paths = [str(p) for p in entry.get("paths", []) if isinstance(p, str)]
        plans.append({"date": day.isoformat(), "paths": paths, "loaded": bool(entry.get("loaded", False))})
    return plans


def save(file: str, plans: list) -> None:
    tmp = file + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(plans, handle, ensure_ascii=False, indent=1)
    os.replace(tmp, file)


def add(plans: list, day: date, paths: list) -> list:
    """Hängt Dateien an den Eintrag dieses Tages an (neu angelegt, falls es keinen gibt). Ein schon geladener Eintrag wird
    wieder „nicht geladen“, damit die neuen Dateien beim nächsten Prüfen in die Ablage kommen."""
    key = day.isoformat()
    for entry in plans:
        if entry["date"] == key:
            entry["paths"] += [p for p in paths if p not in entry["paths"]]
            entry["loaded"] = False
            return plans
    plans.append({"date": key, "paths": list(paths), "loaded": False})
    plans.sort(key=lambda e: e["date"])
    return plans


def due(plans: list, today: date) -> list:
    """Einträge von heute, die noch nicht in die Ablage geladen wurden."""
    return [e for e in plans if e["date"] == today.isoformat() and not e["loaded"]]


def expired(plans: list, today: date) -> list:
    """Einträge, deren Termin vorbei ist (vor heute)."""
    return [e for e in plans if e["date"] < today.isoformat()]


def label(entry: dict, today: date = None) -> str:
    """„So 20.12.2026 – 3 Dateien“ (mit „heute“, wenn es heute ist)."""
    day = date.fromisoformat(entry["date"])
    names = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
    count = len(entry["paths"])
    text = f"{names[day.weekday()]} {day:%d.%m.%Y} – {count} Datei" + ("" if count == 1 else "en")
    if today is not None and day == today:
        text += " (heute)"
    return text


def find(plans: list, key: str):
    return next((e for e in plans if e["date"] == key), None)


def remove_file(plans: list, key: str, index: int):
    """Nimmt eine Datei aus dem Eintrag (der Eintrag verschwindet, wenn er leer wird). Gibt den Pfad oder ``None`` zurück."""
    entry = find(plans, key)
    if entry is None or not 0 <= index < len(entry["paths"]):
        return None
    path = entry["paths"].pop(index)
    if not entry["paths"]:
        plans.remove(entry)
    return path


def move_file(plans: list, key: str, index: int, delta: int) -> bool:
    """Verschiebt eine Datei innerhalb des Eintrags um ``delta`` Stellen."""
    entry = find(plans, key)
    if entry is None or not 0 <= index < len(entry["paths"]):
        return False
    target = max(0, min(index + delta, len(entry["paths"]) - 1))
    if target == index:
        return False
    entry["paths"].insert(target, entry["paths"].pop(index))
    return True


def reschedule(plans: list, old_key: str, new_key: str, new_paths: list) -> None:
    """Legt den Eintrag auf einen anderen Tag (mit den schon umgezogenen Pfaden); gibt es den Tag schon, wird zusammengeführt."""
    entry = find(plans, old_key)
    if entry is None:
        return
    plans.remove(entry)
    other = find(plans, new_key)
    if other is None:
        plans.append({"date": new_key, "paths": list(new_paths), "loaded": False})
    else:
        other["paths"] += [p for p in new_paths if p not in other["paths"]]
        other["loaded"] = False
    plans.sort(key=lambda e: e["date"])
