"""Alle Dateiformate an einer Stelle (ohne Qt): Programm, Termine-Dialog, Website-Upload und Ablage nutzen dieselben Listen.

Neues Format? Nur hier eintragen. Apple-Formate: HEIC/HEIF (iPhone-Fotos), Keynote (.key), MOV/M4V/M4A (Videos und Musik)."""
import os

IMAGES = frozenset({"png", "jpg", "jpeg", "gif", "bmp", "webp", "tif", "tiff", "heic", "heif"})
DOCUMENTS = frozenset({"pdf"})
PRESENTATIONS = frozenset({"pptx", "ppt", "pps", "ppsx", "pptm", "ppsm", "potx", "odp", "key"})
VIDEO = frozenset({"mp4", "mov", "m4v", "mkv", "webm", "avi"})
AUDIO = frozenset({"mp3", "wav", "m4a", "aac", "flac", "ogg", "opus"})


def extension(path: str) -> str:
    return os.path.splitext(str(path))[1][1:].lower()


def _sorted_extensions(*groups) -> list:
    return sorted(set().union(*groups))


def upload_extensions() -> tuple:
    """Mit Punkt, z. B. ``(".avi", ".bmp", …)`` – erlaubt beim Hochladen vom Handy."""
    return tuple("." + e for e in _sorted_extensions(IMAGES, DOCUMENTS, PRESENTATIONS, AUDIO, VIDEO))


def dialog_filter() -> str:
    """Filter für Dateiauswahl-Fenster (Qt-Format)."""
    def part(title, *groups):
        return f"{title} ({' '.join('*.' + e for e in _sorted_extensions(*groups))})"
    everything = _sorted_extensions(IMAGES, DOCUMENTS, PRESENTATIONS, AUDIO, VIDEO)
    return (f"Alle passenden Dateien ({' '.join('*.' + e for e in everything)});;"
            f"{part('Bilder', IMAGES)};;{part('PDF und Präsentationen (PowerPoint, Keynote)', DOCUMENTS, PRESENTATIONS)};;"
            f"{part('Musik', AUDIO)};;{part('Videos', VIDEO)};;Alle Dateien (*)")


def accept_attribute() -> str:
    """Wert für ``<input type=file accept=…>`` auf der Website."""
    return ",".join("." + e for e in _sorted_extensions(IMAGES, DOCUMENTS, PRESENTATIONS, AUDIO, VIDEO))
