"""PDF-Seiten als Bilder: jede Seite wird eine PNG-Datei, die ganz normal in die Ablage kommt (nutzt QtPdf)."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

PAGE_LONG_SIDE = 2000          # Pixel der längeren Seite – reicht für Beamer in Full HD und 4K-Vorschau


def is_pdf(path: str) -> bool:
    return os.path.splitext(path)[1].lower() == ".pdf"


def pages_folder(pdf: str, base: Path) -> Path:
    """Ordner für die Seiten: neben der PDF, wenn sie in einem unserer eigenen Ordner liegt, sonst unter ``base``."""
    digest = hashlib.sha1(os.path.abspath(pdf).encode("utf-8")).hexdigest()[:8]
    stem = os.path.splitext(os.path.basename(pdf))[0][:40]
    return Path(base) / f"{stem}_{digest}_seiten"


def render_pdf(pdf: str, folder: Path) -> list:
    """Rendert alle Seiten nach ``folder``/seite-001.png … und gibt die Pfade zurück (leer bei Fehler)."""
    from PyQt6.QtCore import QSize
    from PyQt6.QtGui import QColor, QImage, QPainter
    from PyQt6.QtPdf import QPdfDocument

    document = QPdfDocument(None)
    if document.load(pdf) != QPdfDocument.Error.None_:
        return []
    count = document.pageCount()
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for index in range(count):
        target = folder / f"seite-{index + 1:03d}.png"
        if not target.is_file():
            size = document.pagePointSize(index)
            if size.width() <= 0 or size.height() <= 0:
                continue
            scale = PAGE_LONG_SIDE / max(size.width(), size.height())
            rendered = document.render(index, QSize(max(1, int(size.width() * scale)), max(1, int(size.height() * scale))))
            if rendered.isNull():
                continue
            canvas = QImage(rendered.size(), QImage.Format.Format_RGB32)
            canvas.fill(QColor("white"))
            painter = QPainter(canvas)
            painter.drawImage(0, 0, rendered)
            painter.end()
            if not canvas.save(str(target), "PNG"):
                continue
        paths.append(str(target))
    document.close()
    return paths
