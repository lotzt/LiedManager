"""Welche Dateien in die Bilderfolge dürfen: Bilder, Videos und Musik (reine Logik, ohne Qt).

Bilder erkennt Qt selbst (``ui.images_panel.is_image_file``); hier stehen nur Video und Musik."""
import os

VIDEO = frozenset({"mp4", "mov", "m4v", "mkv", "webm", "avi"})
AUDIO = frozenset({"mp3", "wav", "m4a", "aac", "flac", "ogg", "opus"})


def kind_of(path: str):
    """``"video"``, ``"audio"`` oder ``None`` (Bild bzw. unbekannt)."""
    ext = os.path.splitext(str(path))[1][1:].lower()
    return "video" if ext in VIDEO else "audio" if ext in AUDIO else None


def is_media(path: str) -> bool:
    return kind_of(path) is not None


def move(items: list, row: int, target: int) -> list:
    """Setzt das Element an Position ``row`` auf Position ``target`` (beides begrenzt auf die Liste); gibt die neue Liste zurück."""
    if not items:
        return list(items)
    row = max(0, min(row, len(items) - 1))
    target = max(0, min(target, len(items) - 1))
    result = list(items)
    result.insert(target, result.pop(row))
    return result
