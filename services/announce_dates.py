"""Datum in den Ansagen aufräumen (reine Logik, ohne Qt).

Steht in einer Zeile ein Datum wie ``12.01`` (auch ``12.01.``, ``12.1.`` oder ``12.01.2027``):

* liegt es **in der Vergangenheit**, wird die Zeile gelöscht (bei mehreren Daten, wenn alle vorbei sind),
* ist es **heute**, wird das Datum durch ``HEUTE`` ersetzt.

Ohne Jahr gilt das laufende Jahr; liegt es mehr als ``PAST_WINDOW_DAYS`` Tage zurück, ist das nächste Jahr
gemeint (im Dezember ist „05.01“ der Januar danach); liegt es erst im Jahresverlauf voraus, aber höchstens ``RECENT_DAYS`` Tage
im letzten Jahr zurück, ist es vorbei (Anfang Januar: „31.12“). Uhrzeiten wie ``10.30 Uhr`` zählen nicht als Datum."""
import re
from datetime import date

TODAY_WORD = "HEUTE"
PAST_WINDOW_DAYS = 180
RECENT_DAYS = 30

_DATE = re.compile(r"(?<![\d.:,])(\d{1,2})\.(\d{1,2})(?:\.(\d{4}|\d{2})(?!\d))?(?:\.(?![\d]))?(?!\d)")
_TIME_AFTER = re.compile(r"\s*(uhr|h)\b", re.IGNORECASE)


def _as_date(day: int, month: int, year, today: date):
    try:
        if year is None:
            found = date(today.year, month, day)
            if found >= today:                                  # Anfang Januar: „31.12“ war gerade erst
                previous = date(today.year - 1, month, day)
                return previous if (today - previous).days <= RECENT_DAYS else found
            return date(today.year + 1, month, day) if (today - found).days > PAST_WINDOW_DAYS else found
        year = int(year)
        return date(year + 2000 if year < 100 else year, month, day)
    except ValueError:
        return None


def process_line(line: str, today: date):
    """Gibt ``(neue_zeile, loeschen)`` zurück."""
    found = []
    for match in _DATE.finditer(line):
        if _TIME_AFTER.match(line, match.end()):
            continue                                            # „10.30 Uhr“ ist eine Uhrzeit
        when = _as_date(int(match.group(1)), int(match.group(2)), match.group(3), today)
        if when is not None:
            found.append((match, when))
    if not found:
        return line, False
    if all(when < today for _match, when in found):
        return "", True
    out, last = [], 0
    for match, when in found:
        if when == today:
            out.append(line[last:match.start()] + TODAY_WORD)
            last = match.end()
    out.append(line[last:])
    return "".join(out), False


def process(lines, today: date = None):
    """Wendet die Regeln auf alle Zeilen an. Gibt ``(zeilen, geändert)`` zurück."""
    today = today or date.today()
    result, changed = [], False
    for line in lines:
        new, delete = process_line(line, today)
        if delete:
            changed = True
            continue
        changed = changed or new != line
        result.append(new)
    return result, changed
