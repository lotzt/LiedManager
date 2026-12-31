"""Bilder-Ablage: Bilder per Drag & Drop ins Programm ziehen, Vorschau im Reiter „Bilder“ der Seitenleiste.

* ``ImageDropFilter``  fängt das Ablegen von Bilddateien/Ordnern im ganzen Programm ab (auch über Textfeldern).
* ``ImagesPanel``      zeigt die abgelegten Bilder als Vorschau; Doppelklick wirft sie auf den Beamer.
* ``load_image``       lädt ein Bild verkleinert und nach EXIF-Ausrichtung gedreht (wird auch von der Galerie genutzt).
"""
import logging
import os
from pathlib import Path
import re

from PyQt6.QtCore import (
    QEvent, QEventLoop, QObject, QPoint, QPointF, QRectF, QSize, Qt, QTimer, pyqtSignal,
)
from PyQt6.QtGui import (
    QColor, QCursor, QImage, QImageIOHandler, QImageReader, QPainter, QPainterPath, QPen, QPixmap,
)
from PyQt6.QtWidgets import (
    QSlider,
    QAbstractItemView, QApplication, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMenu, QPushButton, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget,
)

from paths import user_data_dir
from services import media_kinds, pdf_pages
from ui.reorder import ReorderMixin
from ui import theme as t
from ui import widgets as w
from ui.tooltip import show_tip

log = logging.getLogger(__name__)

MAX_SIDE = 3840          # größere Bilder werden beim Laden auf 4K-Kantenlänge verkleinert
THUMB_W, THUMB_H = 192, 108   # 16:9; Karte (+ 2 × 6 px) = 204 px = genau die Breite der Seitenleiste (wie die Kamerafelder)
THUMB_DPR = 2            # Vorschau in doppelter Auflösung (scharf auf Retina-Displays)

ICON_CLOSE = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"
  stroke="{color}" stroke-width="2" stroke-linecap="round">
  <path d="M6 6l12 12M18 6L6 18"></path>
</svg>"""

_suffixes = None


# ----------------------------------------------------------------------
# Dateien erkennen und laden
# ----------------------------------------------------------------------
def _discard_upload(path: str) -> None:
    """Hochgeladene Bilder (Ordner web_uploads) werden mit dem Entfernen aus der Ablage auch von der Platte gelöscht."""
    try:
        target = Path(path).resolve()
        for name in ("web_uploads", "pdf_seiten"):
            if (user_data_dir() / name).resolve() in target.parents:
                target.unlink()
                break
    except OSError:
        pass


def image_suffixes() -> set:
    """Dateiendungen, die Qt auf diesem Rechner lesen kann (jpg, png, gif, bmp, webp, tiff …)."""
    global _suffixes
    if _suffixes is None:
        _suffixes = {bytes(fmt).decode("ascii", "ignore").lower() for fmt in QImageReader.supportedImageFormats()}
        if "jpeg" in _suffixes:
            _suffixes.add("jpg")
    return _suffixes


def is_image_file(path: str) -> bool:
    return os.path.splitext(path)[1][1:].lower() in image_suffixes()


def is_sequence_file(path: str) -> bool:
    """Darf in die Folge: Bild, PDF, Video oder Musik."""
    return (is_image_file(path) or pdf_pages.is_pdf(path) or pdf_pages.is_presentation(path)
            or media_kinds.is_media(path))


def media_thumb_image(kind: str, name: str, width: int = THUMB_W * THUMB_DPR, height: int = THUMB_H * THUMB_DPR) -> QImage:
    """Platzhalter für Video/Musik: dunkle Fläche mit Symbol und Dateiname (QImage, daher in jedem Thread nutzbar)."""
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor("#1d1b1a"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    accent = QColor(t.ACCENT_LIGHT)
    cx, cy, size = width / 2, height * 0.40, height * 0.26
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(accent)
    if kind == "video":                                       # Dreieck „Abspielen“
        path = QPainterPath()
        path.moveTo(cx - size * 0.6, cy - size)
        path.lineTo(cx + size * 0.9, cy)
        path.lineTo(cx - size * 0.6, cy + size)
        path.closeSubpath()
        painter.drawPath(path)
    else:                                                     # Note
        painter.drawEllipse(QRectF(cx - size * 0.9, cy + size * 0.2, size * 0.9, size * 0.7))
        painter.drawRect(QRectF(cx - size * 0.1, cy - size * 0.9, size * 0.14, size * 1.4))
        painter.drawRect(QRectF(cx - size * 0.1, cy - size * 0.9, size * 0.8, size * 0.28))
    font = painter.font()
    font.setPixelSize(max(10, int(height * 0.09)))
    painter.setFont(font)
    painter.setPen(QColor(t.TEXT_PRIMARY))
    text_rect = QRectF(width * 0.06, height * 0.70, width * 0.88, height * 0.26)
    label = painter.fontMetrics().elidedText(name, Qt.TextElideMode.ElideMiddle, int(text_rect.width()))
    painter.drawText(text_rect, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, label)
    painter.end()
    return image


def format_clock(milliseconds) -> str:
    """Millisekunden als „m:ss“."""
    seconds = max(0, int(milliseconds)) // 1000
    return f"{seconds // 60}:{seconds % 60:02d}"


def natural_key(name: str):
    """Sortierschlüssel, der „bild2“ vor „bild10“ stellt."""
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def image_paths_from_mime(mime) -> list:
    """Bilddateien und Ordner aus einem Drag-&-Drop-Vorgang (nur lokale Dateien)."""
    if mime is None or not mime.hasUrls():
        return []
    paths = []
    for url in mime.urls():
        if not url.isLocalFile():
            continue
        path = url.toLocalFile()
        if os.path.isdir(path) or is_sequence_file(path):
            paths.append(path)
    return paths


def expand_paths(paths, failed=None) -> list:
    """Ordner werden durch die darin liegenden Bilder ersetzt (alphabetisch, ohne Unterordner)."""
    files = []
    for path in paths:
        if os.path.isdir(path):
            try:
                names = [n for n in os.listdir(path) if not n.startswith(".") and is_sequence_file(n)]
            except OSError:
                continue
            files.extend(os.path.join(path, n) for n in sorted(names, key=natural_key))
        elif pdf_pages.is_pdf(path):
            files.extend(_pdf_to_images(path))
        elif pdf_pages.is_presentation(path):
            pages = _presentation_to_images(path)
            files.extend(pages)
            if not pages and failed is not None:
                failed.append(os.path.basename(path) + (" (LibreOffice fehlt – als PDF exportieren)"
                                                        if not pdf_pages.find_libreoffice() else ""))
        else:
            files.append(path)
    return files


def _pdf_to_images(pdf: str) -> list:
    """Jede PDF-Seite wird ein Bild. Liegt die PDF in einem Upload-/Termin-Ordner, bleiben die Seiten dort daneben."""
    own = [(user_data_dir() / name).resolve() for name in ("web_uploads", "folgen")]
    here = Path(pdf).resolve().parent
    base = here if any(o == here or o in here.parents for o in own) else user_data_dir() / "pdf_seiten"
    try:
        pages = pdf_pages.render_pdf(pdf, pdf_pages.pages_folder(pdf, base))
    except Exception:
        log.warning("PDF konnte nicht gelesen werden: %s", pdf, exc_info=True)
        return []
    if pages and base == here:
        _discard_upload(pdf)                                   # nur die Seiten behalten
    return pages


def _presentation_to_images(path: str) -> list:
    """PowerPoint/Impress -> PDF (LibreOffice) -> eine Bilddatei je Folie."""
    own = [(user_data_dir() / name).resolve() for name in ("web_uploads", "folgen")]
    here = Path(path).resolve().parent
    base = here if any(o == here or o in here.parents for o in own) else user_data_dir() / "pdf_seiten"
    pdf = pdf_pages.presentation_to_pdf(path, base / "_folien")
    if not pdf:
        return []
    pages = _pdf_to_images(pdf)
    if pages and base == here:
        _discard_upload(path)
    return pages


def load_image(path: str, max_side: int = MAX_SIDE):
    """Lädt ein Bild (EXIF-Drehung angewendet) und verkleinert es auf höchstens ``max_side`` Pixel Kantenlänge.

    Gibt ``None`` zurück, wenn die Datei kein lesbares Bild ist.
    """
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    try:
        # Schnell-Weg: Ohne Dreh-Information kann schon beim Dekodieren verkleinert werden
        size = reader.size()
        no_rotation = reader.transformation() == QImageIOHandler.Transformation.TransformationNone
        if no_rotation and size.isValid() and max(size.width(), size.height()) > max_side:
            reader.setScaledSize(size.scaled(max_side, max_side, Qt.AspectRatioMode.KeepAspectRatio))
    except Exception:
        pass
    image = reader.read()
    if image.isNull():
        return None
    if max(image.width(), image.height()) > max_side:
        image = image.scaled(max_side, max_side, Qt.AspectRatioMode.KeepAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
    return image


def make_thumbnail(image) -> QPixmap:
    """Vorschaubild im Seitenverhältnis des Originals auf schwarzem Grund mit runden Ecken."""
    width, height = THUMB_W * THUMB_DPR, THUMB_H * THUMB_DPR
    pixmap = QPixmap(width, height)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, width, height), 8 * THUMB_DPR, 8 * THUMB_DPR)
    painter.setClipPath(clip)
    painter.fillRect(0, 0, width, height, QColor("#000000"))
    scaled = image.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
    painter.drawImage((width - scaled.width()) // 2, (height - scaled.height()) // 2, scaled)
    painter.end()
    pixmap.setDevicePixelRatio(THUMB_DPR)
    return pixmap


# ----------------------------------------------------------------------
# Drag & Drop im ganzen Programm
# ----------------------------------------------------------------------
class ImageDropFilter(QObject):
    """Nimmt Bilder/Ordner an, die irgendwo auf ein Programmfenster gezogen werden.

    Ein Filter auf Anwendungsebene ist nötig, weil Textfelder (Suche, Prediger, Ansagen) Ablagen sonst selbst
    behandeln und den Dateipfad als Text einfügen würden.
    """

    def __init__(self, callback, parent=None):
        super().__init__(parent)
        self._callback = callback
        QApplication.instance().installEventFilter(self)

    def eventFilter(self, obj, event):
        kind = event.type()
        if (kind in (QEvent.Type.DragEnter, QEvent.Type.DragMove, QEvent.Type.Drop)
                and isinstance(obj, QWidget)
                and QApplication.activeModalWidget() is None):
            paths = image_paths_from_mime(event.mimeData())
            if paths:
                event.acceptProposedAction()
                if kind == QEvent.Type.Drop:
                    # erst nach Ende des Drag-Vorgangs weiterarbeiten (Meldungsfenster blockieren sonst den Finder/Explorer)
                    QTimer.singleShot(0, lambda: self._callback(paths))
                return True
        return False


# ----------------------------------------------------------------------
# Vorschau-Liste
# ----------------------------------------------------------------------
class _ThumbDelegate(QStyledItemDelegate):
    """Zeichnet jede Vorschau als Karte: ruhig = neutrale Kontur, Hover = Bronze gedämpft, gewählt = Bronze."""
    PAD = 6
    GAP = 6          # Abstand zur nächsten Karte
    RADIUS = 12
    DEL = 22         # ✕ zum Entfernen (oben rechts, nur wenn die Maus über dem Bild ist)

    @classmethod
    def delete_rect(cls, rect) -> QRectF:
        """Fläche des ✕ innerhalb der Zeile ``rect`` (QRect der Liste)."""
        card_w = THUMB_W + 2 * cls.PAD
        right = rect.x() + (rect.width() - card_w) / 2.0 + card_w - cls.PAD - 4
        return QRectF(right - cls.DEL, rect.y() + cls.PAD + 4, cls.DEL, cls.DEL)

    def sizeHint(self, option, index):
        return QSize(THUMB_W + 2 * self.PAD, THUMB_H + 2 * self.PAD + self.GAP)

    def paint(self, painter, option, index):
        pixmap = index.data(Qt.ItemDataRole.UserRole)
        if not isinstance(pixmap, QPixmap):
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        card_w = THUMB_W + 2 * self.PAD
        card_h = THUMB_H + 2 * self.PAD
        card = QRectF(option.rect.x() + (option.rect.width() - card_w) / 2.0, option.rect.y(), card_w, card_h)

        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        if selected:
            pen, fill = QPen(QColor(t.ACCENT), 2), QColor(t.ACCENT_TINT)
        elif hovered:
            pen, fill = QPen(QColor(t.ACCENT_BORDER), 2), QColor(t.SURFACE_HOVER_TOP)
        else:
            pen, fill = QPen(QColor(t.BORDER), 2), QColor(0, 0, 0, 0)

        frame = QPainterPath()
        frame.addRoundedRect(card.adjusted(1, 1, -1, -1), self.RADIUS, self.RADIUS)
        painter.fillPath(frame, fill)
        painter.setPen(pen)
        painter.drawPath(frame)

        target = QRectF(card.x() + self.PAD, card.y() + self.PAD, THUMB_W, THUMB_H)
        painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))

        if hovered:                                    # ✕ zum Entfernen dieses einen Bildes
            box = self.delete_rect(option.rect)
            painter.setPen(QPen(QColor(t.ACCENT_BORDER), 1))
            painter.setBrush(QColor(26, 24, 23, 215))
            painter.drawEllipse(box.adjusted(0.5, 0.5, -0.5, -0.5))
            painter.setPen(QPen(QColor(t.TEXT_PRIMARY), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            inset = box.width() * 0.34
            painter.drawLine(box.topLeft() + QPointF(inset, inset), box.bottomRight() - QPointF(inset, inset))
            painter.drawLine(QPointF(box.right() - inset, box.top() + inset), QPointF(box.left() + inset, box.bottom() - inset))
        painter.restore()


class _ThumbList(ReorderMixin, w.SmoothListWidget):
    """Vorschau-Liste mit sanftem Mausrad-Scrollen.

    * Ein Rastschritt am Mausrad bewegt die Liste nur um etwa ein drittel Bild und gleitet ruhig nach (statt zu springen).
      Trackpads (Pixel-Delta) scrollen direkt und fein wie gewohnt.
    * Ein Klick oder Doppelklick auf ein halb sichtbares Bild scrollt die Liste NICHT mehr von allein;
      nur Pfeiltasten und das Programm selbst (neue Bilder, Entfernen) bringen das aktuelle Bild ins Sichtfeld.
    """
    row_moved = pyqtSignal(int, int)            # Bild per Maus an eine andere Stelle gezogen (von, nach)
    remove_requested = pyqtSignal()
    remove_row_requested = pyqtSignal(int)      # ✕ auf einem Bild geklickt
    escape_requested = pyqtSignal()

    _allow_scroll_to = False     # Klassenattribut: schon beim Aufbau der Basisklasse muss es existieren
    WHEEL_STEP = 48          # Pixel pro Rastschritt am Mausrad (etwa ein drittel Bild)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setItemDelegate(_ThumbDelegate(self))
        self.setViewMode(QListWidget.ViewMode.ListMode)
        self.setMovement(QListWidget.Movement.Static)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setUniformItemSizes(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)   # scrollt wird das ganze Feld der Seitenleiste
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setStyleSheet("QListWidget { background: transparent; border: 0; outline: 0; }")
        self.viewport().setStyleSheet("background: transparent;")
        self._reorder_setup()                # Bilder per Maus ziehen ändert die Reihenfolge

    def wheelEvent(self, event):
        event.ignore()                      # das Mausrad gehört dem äußeren Feld (Kameras + Bilder scrollen zusammen)

    def fit_height(self) -> None:
        """Die Liste ist so hoch wie alle Bilder – ein eigenes Scrollen gibt es nicht."""
        row = THUMB_H + 2 * _ThumbDelegate.PAD + _ThumbDelegate.GAP
        self.setFixedHeight(max(0, self.count() * row))

    def scrollTo(self, index, hint=QAbstractItemView.ScrollHint.EnsureVisible):
        """Qt scrollt sonst bei jedem Klick auf ein angeschnittenes Bild – das passiert nur noch auf Anforderung."""
        if self._allow_scroll_to:
            super().scrollTo(index, hint)

    def scroll_to_row(self, row: int) -> None:
        item = self.item(row)
        if item is None:
            return
        self._allow_scroll_to = True
        try:
            self.scrollToItem(item)
        finally:
            self._allow_scroll_to = False

    def set_current_row_visible(self, row: int) -> None:
        self._allow_scroll_to = True
        try:
            self.setCurrentRow(row)
        finally:
            self._allow_scroll_to = False

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.remove_requested.emit()
        elif key == Qt.Key.Key_Escape:
            self.escape_requested.emit()
        else:
            self._allow_scroll_to = True       # Pfeiltasten dürfen das gewählte Bild ins Sichtfeld holen
            try:
                super().keyPressEvent(event)
            finally:
                self._allow_scroll_to = False
            return
        event.accept()

    def _delete_row_at(self, pos) -> int:
        """Zeile, deren ✕ an ``pos`` (Viewport-Koordinaten) liegt, sonst -1."""
        index = self.indexAt(pos.toPoint() if hasattr(pos, "toPoint") else pos)
        if index.isValid() and _ThumbDelegate.delete_rect(self.visualRect(index)).contains(QPointF(pos)):
            return index.row()
        return -1

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            row = self._delete_row_at(event.position())
            if row >= 0:
                self.remove_row_requested.emit(row)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if self._delete_row_at(event.position()) >= 0:     # zweiter Klick auf das ✕ zeigt kein Bild auf dem Beamer
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def viewportEvent(self, event):
        """Eigener (abgerundeter) Tooltip pro Bild statt des eckigen Standard-Tooltips."""
        if event.type() == QEvent.Type.ToolTip:
            if self._delete_row_at(QPointF(event.pos())) >= 0:
                show_tip("Dieses Bild entfernen", event.globalPos())
                return True
            item = self.itemAt(event.pos())
            if item is not None and item.toolTip():
                show_tip(item.toolTip(), event.globalPos())
            return True
        return super().viewportEvent(event)


def _rounded_menu(parent) -> QMenu:
    menu = QMenu(parent)
    menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint
                        | Qt.WindowType.NoDropShadowWindowHint)
    menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    menu.setStyleSheet(f"""
        QMenu {{ background: {t.SURFACE}; border: 1px solid {t.ACCENT_BORDER}; border-radius: 10px;
                 padding: 5px; color: {t.TEXT_PRIMARY}; font-size: {t.FS}px; }}
        QMenu::item {{ padding: 7px 18px; border-radius: 7px; }}
        QMenu::item:selected {{ background: {t.ACCENT_TINT}; color: {t.ACCENT_LIGHT}; }}
        QMenu::separator {{ height: 1px; background: {t.BORDER}; margin: 4px 8px; }}
    """)
    return menu


# ----------------------------------------------------------------------
# Das Bilder-Panel
# ----------------------------------------------------------------------
class ImagesPanel(QWidget):
    """Bilder-Bereich der Seitenleiste (Reiter „Bilder“). Zeigt einen Hinweis zum Ablegen, solange noch nichts abgelegt wurde; mit Bildern gehört der ganze Platz der Vorschau.

    Signale:
        open_requested(int)   Bild (Zeilennummer) soll auf dem Beamer gezeigt werden
        escape_requested()    Esc im Panel -> Hauptfenster entscheidet, was geschlossen wird
        images_changed()      Anzahl der Bilder hat sich geändert
    """
    open_requested = pyqtSignal(int)
    escape_requested = pyqtSignal()
    images_changed = pyqtSignal()
    plan_requested = pyqtSignal()        # „Termin“-Knopf: Bilderfolgen planen
    audio_toggle_requested = pyqtSignal()   # Musik-Leiste: Pause/Weiter
    audio_stop_requested = pyqtSignal()
    audio_seek_requested = pyqtSignal(int)  # Millisekunden
    order_changed = pyqtSignal()         # Reihenfolge der Folge wurde geändert (Beamer-Galerie muss mitziehen)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._paths = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(8)
        self.title = QLabel("Keine Bilder")
        self.title.setStyleSheet(t.caption_style())
        header.addWidget(self.title, 1)
        header.addStretch(1)                           # hält das ✕ rechts, auch wenn die Anzahl (zugeklappt) ausgeblendet ist
        self.clear_btn = QPushButton("✕")
        self.clear_btn.setFixedSize(28, 28)
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.clear_btn.setStyleSheet(t.pill_button_style(radius=14, font_size=13) + "QPushButton { padding: 0; }")
        self.clear_btn.setToolTip("Alle Bilder entfernen")
        self.clear_btn.clicked.connect(self.clear)
        header.addWidget(self.clear_btn)
        self._header = header
        layout.addLayout(header)

        # Musik-Leiste: erscheint, solange auf dem Beamer eine Musikdatei der Folge läuft
        self.music_bar = QWidget()
        music = QVBoxLayout(self.music_bar)
        music.setContentsMargins(0, 0, 0, 0)
        music.setSpacing(4)
        self.music_name = QLabel()
        self.music_name.setStyleSheet(t.caption_style())
        music.addWidget(self.music_name)
        music_row = QHBoxLayout()
        music_row.setSpacing(8)
        self.music_play = QPushButton("⏸")
        self.music_stop = QPushButton("■")
        for button, tip in ((self.music_play, "Musik anhalten / fortsetzen"), (self.music_stop, "Musik stoppen")):
            button.setFixedSize(30, 30)
            button.setToolTip(tip)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setStyleSheet(t.pill_button_style(radius=15, font_size=13) + "QPushButton { padding: 0; }")
            music_row.addWidget(button)
        self.music_slider = QSlider(Qt.Orientation.Horizontal)
        self.music_slider.setRange(0, 1000)
        self.music_slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        music_row.addWidget(self.music_slider, 1)
        self.music_time = QLabel("0:00 / 0:00")
        self.music_time.setStyleSheet(t.hint_style())
        music_row.addWidget(self.music_time)
        music.addLayout(music_row)
        self._music_length = 0
        self._music_seeking = False
        self.music_play.clicked.connect(self.audio_toggle_requested)
        self.music_stop.clicked.connect(self.audio_stop_requested)
        self.music_slider.sliderPressed.connect(lambda: setattr(self, "_music_seeking", True))
        self.music_slider.sliderReleased.connect(self._music_seek_released)
        self.music_bar.hide()
        layout.addWidget(self.music_bar)

        # „Rückgängig“ nach dem Entfernen (für kurze Zeit)
        self._undo = []
        self._undo_timer = QTimer(self)
        self._undo_timer.setSingleShot(True)
        self._undo_timer.timeout.connect(self._finish_undo)
        self.undo_btn = QPushButton("↶ Rückgängig")
        self.undo_btn.setFixedHeight(30)
        self.undo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.undo_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.undo_btn.setStyleSheet(t.pill_button_style(radius=15, font_size=12))
        self.undo_btn.clicked.connect(self.undo_remove)
        self.undo_btn.hide()
        layout.addWidget(self.undo_btn)

        # Leerer Zustand: gleiche Optik wie ein freier Kamera-Platz
        self.empty_label = QLabel("Bilder oder Ordner\nhierher ziehen")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setStyleSheet(
            f"background: #000000; border: 2px solid {t.BORDER}; border-radius: {t.RADIUS}px; "
            f"color: {t.TEXT_MUTED}; font-size: 13px;"
        )
        self.empty_label.setToolTip("Bilder hierher ziehen")
        layout.addWidget(self.empty_label, 1)

        self.list = _ThumbList()
        self.list.itemDoubleClicked.connect(lambda item: self.open_requested.emit(self.list.row(item)))
        self.list.remove_requested.connect(self.remove_selected)
        self.list.remove_row_requested.connect(self.remove_row)
        self.list.row_moved.connect(self.move_row)
        self.list.escape_requested.connect(self.escape_requested)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._show_menu)
        layout.addWidget(self.list, 1, Qt.AlignmentFlag.AlignTop)   # Liste beginnt immer oben (kein Verrutschen bei Überhöhe)

        self._after_change()

    def take_plan_button(self) -> QPushButton:
        """Knopf „Termin“ (Folgen für einen Tag vormerken); steht wie das ✕ in der Kopfzeile der Seitenleiste."""
        button = QPushButton("Termin")
        button.setFixedHeight(28)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.setToolTip("Bilder, Musik und Videos für einen Termin vormerken")
        button.setStyleSheet(t.pill_button_style(radius=14, font_size=12) + "QPushButton { padding: 0 12px; }")
        button.clicked.connect(self.plan_requested)
        return button

    def take_clear_button(self) -> QPushButton:
        """Gibt das ✕ an die Seitenleiste ab (es steht dort neben der Anzahl). Die eigene Kopfzeile ist danach leer und
        nimmt keinen Platz mehr ein – das Feld beginnt genau an der Oberkante des Panels."""
        self._header.removeWidget(self.clear_btn)
        self.title.setVisible(False)
        return self.clear_btn

    # ------------------------------------------------------------------
    # Zugriff
    # ------------------------------------------------------------------
    def paths(self) -> list:
        return list(self._paths)

    def count(self) -> int:
        return len(self._paths)

    # ------------------------------------------------------------------
    # Bilder hinzufügen / entfernen
    # ------------------------------------------------------------------
    def add_paths(self, paths):
        """Fügt Bilddateien (oder alle Bilder eines Ordners) hinzu. Gibt (Anzahl neu, [nicht lesbare Dateinamen]) zurück."""
        added, failed = 0, []
        first_new_row = None
        QApplication.setOverrideCursor(QCursor(Qt.CursorShape.WaitCursor))
        try:
            for path in expand_paths(paths, failed):
                if path in self._paths:
                    continue
                if added and added % 6 == 0:
                    QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)   # Fenster friert bei vielen Bildern nicht ein
                kind = media_kinds.kind_of(path)
                if kind:                                  # Video/Musik: Platzhalter statt Vorschaubild
                    if not os.path.isfile(path):
                        failed.append(os.path.basename(path))
                        continue
                    pixmap = QPixmap.fromImage(media_thumb_image(kind, os.path.basename(path)))
                    pixmap.setDevicePixelRatio(THUMB_DPR)
                else:
                    image = load_image(path, max_side=THUMB_W * THUMB_DPR * 2)
                    if image is None:
                        failed.append(os.path.basename(path))
                        continue
                    pixmap = make_thumbnail(image)
                item = QListWidgetItem()
                item.setData(Qt.ItemDataRole.UserRole, pixmap)
                item.setToolTip(f"{os.path.basename(path)}\nDoppelklick: anzeigen · ziehen: Reihenfolge ändern · ✕ oben rechts: entfernen · Esc: schließen")
                self.list.addItem(item)
                self._paths.append(path)
                if first_new_row is None:
                    first_new_row = self.list.count() - 1
                added += 1
        finally:
            QApplication.restoreOverrideCursor()

        if added:
            self.list.set_current_row_visible(first_new_row)
            self.list.scroll_to_row(first_new_row)
            self._after_change()
        return added, failed

    def set_audio_state(self, state) -> None:
        """Zeigt Name, Zeit und Knöpfe der laufenden Musik; ``None`` blendet die Leiste aus."""
        if not state:
            self.music_bar.hide()
            return
        name, position, length, playing = state[:4]
        kind = state[4] if len(state) > 4 else "audio"
        self._music_length = max(0, int(length))
        self.music_name.setText(f"{'▶ Video' if kind == 'video' else '♪ Musik'}: {name}")
        self.music_play.setText("⏸" if playing else "▶")
        if not self._music_seeking:
            self.music_slider.setValue(round(position * 1000 / self._music_length) if self._music_length else 0)
        self.music_time.setText(f"{format_clock(position)} / {format_clock(length)}")
        self.music_bar.show()

    def _music_seek_released(self) -> None:
        self._music_seeking = False
        if self._music_length:
            self.audio_seek_requested.emit(round(self.music_slider.value() * self._music_length / 1000))

    UNDO_SECONDS = 15

    def _remember_removed(self, entries: list) -> None:
        """Merkt Entferntes (Zeile, Pfad) für „Rückgängig“; Dateien werden erst nach Ablauf der Frist wirklich gelöscht."""
        self._finish_undo()
        self._undo = entries
        count = len(entries)
        self.undo_btn.setText("↶ Rückgängig" if count == 1 else f"↶ {count} Einträge zurückholen")
        self.undo_btn.show()
        self._undo_timer.start(self.UNDO_SECONDS * 1000)

    def _finish_undo(self) -> None:
        """Frist vorbei (oder neues Entfernen): jetzt gelten die Einträge als endgültig entfernt."""
        self._undo_timer.stop()
        for _row, path in self._undo:
            _discard_upload(path)
        self._undo = []
        self.undo_btn.hide()

    def undo_remove(self) -> None:
        entries, self._undo = self._undo, []
        self._undo_timer.stop()
        self.undo_btn.hide()
        for row, path in entries:                    # in der alten Reihenfolge: jede Zeile steht wieder an ihrer Stelle
            added, _failed = self.add_paths([path])
            if added and row < self.list.count() - 1:
                self.move_row(self.list.count() - 1, row)
        self.order_changed.emit()

    def remove_selected(self, undoable: bool = True) -> None:
        row = self.list.currentRow()
        if row < 0:
            return
        self.list.takeItem(row)
        if undoable:
            self._remember_removed([(row, self._paths[row])])
        else:
            _discard_upload(self._paths[row])
        del self._paths[row]
        if self.list.count():
            self.list.set_current_row_visible(min(row, self.list.count() - 1))
        self._after_change()

    def move_row(self, row: int, target: int) -> bool:
        """Setzt einen Eintrag der Folge an eine andere Stelle. Gibt ``True`` zurück, wenn sich etwas geändert hat."""
        count = self.list.count()
        target = max(0, min(target, count - 1))
        if not 0 <= row < count or row == target:
            return False
        item = self.list.takeItem(row)
        self.list.insertItem(target, item)
        self._paths = media_kinds.move(self._paths, row, target)
        self.list.setCurrentRow(target)
        self.list.set_current_row_visible(target)
        self._after_change()
        self.order_changed.emit()
        return True

    def remove_row(self, row: int, undoable: bool = True) -> None:
        """Ein bestimmtes Bild entfernen (✕ am Bild). ``undoable=False`` für automatisches Aufräumen (Termine)."""
        if 0 <= row < self.list.count():
            self.list.set_current_row_visible(row)
            self.remove_selected(undoable)

    def clear(self) -> None:
        entries = list(enumerate(self._paths))
        if entries:
            self._remember_removed(entries)
        self.list.clear()
        self._paths.clear()
        self._after_change()

    def _after_change(self) -> None:
        count = len(self._paths)
        self.title.setText((f"{count} Bild" if count == 1 else f"{count} Bilder") if count else "Keine Bilder")
        self.empty_label.setVisible(count == 0)
        self.list.fit_height()
        self.list.setVisible(count > 0)
        self.clear_btn.setVisible(count > 0)
        self.images_changed.emit()

    # ------------------------------------------------------------------
    # Bedienung
    # ------------------------------------------------------------------
    def select_row(self, row: int) -> None:
        """Markiert das Bild, das gerade auf dem Beamer läuft (heller Rahmen) und holt es ins Sichtfeld."""
        if 0 <= row < self.list.count() and row != self.list.currentRow():
            self.list.set_current_row_visible(row)
            self.list.scroll_to_row(row)

    def _open_current(self) -> None:
        row = self.list.currentRow()
        if row >= 0:
            self.open_requested.emit(row)

    def _show_menu(self, pos: QPoint) -> None:
        item = self.list.itemAt(pos)
        if item is None:
            return
        self.list.setCurrentItem(item)
        menu = _rounded_menu(self)
        show = menu.addAction("Auf dem Beamer zeigen")
        remove = menu.addAction("Bild entfernen")
        row = self.list.currentRow()
        up = menu.addAction("Nach oben")
        up.setEnabled(row > 0)
        down = menu.addAction("Nach unten")
        down.setEnabled(row < self.list.count() - 1)
        menu.addSeparator()
        clear = menu.addAction("Alle Bilder entfernen")
        chosen = menu.exec(self.list.viewport().mapToGlobal(pos))
        if chosen is up:
            self.move_row(row, row - 1)
        elif chosen is down:
            self.move_row(row, row + 1)
        elif chosen is show:
            self._open_current()
        elif chosen is remove:
            self.remove_selected()
        elif chosen is clear:
            self.clear()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.escape_requested.emit()
            event.accept()
        else:
            super().keyPressEvent(event)
