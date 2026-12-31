"""PDF-Seiten als Bilder: jede Seite wird eine PNG-Datei, die ganz normal in die Ablage kommt (nutzt pypdfium2)."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from services import file_types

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
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(pdf)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        paths = []
        for index in range(len(document)):
            target = folder / f"seite-{index + 1:03d}.png"
            if not target.is_file():
                page = document[index]
                width, height = page.get_size()
                if width <= 0 or height <= 0:
                    continue
                image = page.render(scale=PAGE_LONG_SIDE / max(width, height)).to_pil().convert("RGB")
                image.save(str(target), "PNG")
            paths.append(str(target))
        return paths
    finally:
        document.close()


OFFICE_SUFFIXES = tuple("." + e for e in sorted(file_types.PRESENTATIONS))     # PowerPoint, OpenDocument, Keynote


def is_presentation(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in OFFICE_SUFFIXES


def find_libreoffice():
    """Pfad zu LibreOffice (``soffice``) oder ``None``, wenn es nicht installiert ist."""
    for name in ("soffice", "libreoffice"):
        found = shutil.which(name)
        if found:
            return found
    candidates = []
    if sys.platform == "darwin":
        candidates.append("/Applications/LibreOffice.app/Contents/MacOS/soffice")
    elif sys.platform.startswith("win"):
        for var in ("ProgramFiles", "ProgramFiles(x86)"):
            if os.environ.get(var):
                candidates.append(os.path.join(os.environ[var], "LibreOffice", "program", "soffice.exe"))
    return next((c for c in candidates if os.path.isfile(c)), None)


def presentation_to_pdf(path: str, out_dir: Path):
    """Wandelt eine PowerPoint-/Impress-Datei mit LibreOffice in eine PDF um. ``None``, wenn das nicht klappt."""
    soffice = find_libreoffice()
    if not soffice:
        return None
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as profile:           # eigenes Profil: stört ein offenes LibreOffice nicht
        command = [soffice, f"-env:UserInstallation={Path(profile).as_uri()}", "--headless", "--convert-to", "pdf",
                   "--outdir", str(out_dir), path]
        try:
            subprocess.run(command, capture_output=True, timeout=180, check=False)
        except (OSError, subprocess.SubprocessError):
            return None
    result = out_dir / (os.path.splitext(os.path.basename(path))[0] + ".pdf")
    return str(result) if result.is_file() else None
