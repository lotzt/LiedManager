"""Vorgemerkte Lieder: Die Liste klappt aus der Suchzeile auf (Symbol rechts im Suchfeld) und zeigt nur „Nummer – Titel“.
Per Klick wandert ein Lied in die Suchzeile, ziehen ändert die Reihenfolge, Entf/Rechtsklick nimmt es heraus.
Vormerken geht nur über die Suchzeile („+“ oder Strg+Enter).

Gleiche Liste wie auf der Website (``services/songplan.py``): die Lieder kommen nacheinander in die Suchzeile und
fallen erst heraus, wenn sie auf dem Beamer waren.
"""
from PyQt6.QtCore import QEvent, QPoint, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QFrame, QLabel, QListWidget, QListWidgetItem, QMenu, QPushButton, QVBoxLayout

from services import songplan
from ui import theme as t
from ui import widgets as w
from ui.reorder import ReorderMixin

ICON_LIST = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"
  stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
  <path d="M9 6h11M9 12h11M9 18h11"></path><circle cx="4.5" cy="6" r="1"></circle>
  <circle cx="4.5" cy="12" r="1"></circle><circle cx="4.5" cy="18" r="1"></circle>
</svg>"""

def plan_icon(count: int, size: int = 18) -> QIcon:
    """Listen-Symbol für die Suchzeile; mit Anzahl der vorgemerkten Lieder als kleine Plakette."""
    base = w.themed_icon(ICON_LIST, t.ACCENT_LIGHT if count else t.TEXT_MUTED, size)
    if not count:
        return base
    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.drawPixmap(0, 0, base.pixmap(size * scale, size * scale))
    text = str(count) if count < 10 else "9+"
    badge = QRectF(size * scale * 0.42, size * scale * 0.42, size * scale * 0.58, size * scale * 0.58)
    painter.setPen(QColor(t.CARD_BG))
    painter.setBrush(QColor(t.ACCENT))
    painter.drawEllipse(badge)
    font = QFont()
    font.setPixelSize(int(size * scale * 0.42))
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor("#1A1210"))
    painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, text)
    painter.end()
    pixmap.setDevicePixelRatio(scale)
    return QIcon(pixmap)


def plan_tooltip(count: int) -> str:
    if not count:
        return "Vorgemerkte Lieder – keine. Klicken: Liste bearbeiten"
    return (f"Vorgemerkte Lieder: {count} – sie kommen nacheinander in die Suchzeile.\n"
            "Klicken: Liste ansehen und bearbeiten")


class _PlanList(ReorderMixin, QListWidget):
    row_moved = pyqtSignal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._reorder_setup()


def song_label(db, number: str) -> str:
    """„Nummer – Titel“ für eine vorgemerkte Nummer (ohne Titel: nur die Nummer, unbekannt: Hinweis)."""
    songs = db.search_songs(number) if db is not None else []
    if len(songs) == 1:
        song = songs[0]
        title = song.titel if song.titel and song.titel != "None" else ""
        return f"{song.nummer}  –  {title}" if title else str(song.nummer)
    return f"{number}  –  nicht gefunden" if not songs else f"{number}  –  keine eindeutige Nummer"


class SongPlanPopup(QFrame):
    """Aufklappliste unter der Suchzeile. ``changed``: Liste wurde bearbeitet; ``picked``: Nummer ins Suchfeld."""
    changed = pyqtSignal()
    picked = pyqtSignal(str)

    def __init__(self, db, parent=None):
        super().__init__(parent, Qt.WindowType.Popup)
        self.db = db
        self.setObjectName("songPlanPopup")
        self.setStyleSheet(
            f"QFrame#songPlanPopup {{ background: {t.SURFACE_LOW}; border: 1px solid {t.ACCENT_BORDER}; "
            f"border-radius: {t.PANEL_RADIUS}px; }}")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 12)
        layout.setSpacing(8)
        self.list = _PlanList()
        self.list.setStyleSheet(t.list_style().replace(f"border: 1px solid {t.ACCENT};", "border: 0;")
                                .replace(f"background: {t.SURFACE};", "background: transparent;"))
        self.list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setToolTip("Klick: Lied in die Suchzeile · ziehen: Reihenfolge · Entf oder Rechtsklick: entfernen")
        self.list.itemClicked.connect(self._pick)
        self.list.row_moved.connect(self._moved)
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._context_menu)
        self.list.installEventFilter(self)
        layout.addWidget(self.list)
        self.empty = QLabel("Noch nichts vorgemerkt.")
        self.empty.setStyleSheet(t.hint_style() + "padding: 4px 8px;")
        layout.addWidget(self.empty)
        self.clear_btn = QPushButton("Liste leeren")
        self.clear_btn.setStyleSheet(t.pill_button_style())
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.setToolTip("Alle vorgemerkten Lieder entfernen")
        self.clear_btn.clicked.connect(self._clear)
        layout.addWidget(self.clear_btn)
        self._undo_songs = None                       # Liste vor dem letzten Entfernen (nur solange das Fenster offen ist)
        self.undo_btn = QPushButton("↶ Rückgängig")
        self.undo_btn.setStyleSheet(t.pill_button_style())
        self.undo_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.undo_btn.setToolTip("Das Entfernen zurücknehmen")
        self.undo_btn.clicked.connect(self._undo)
        self.undo_btn.hide()
        layout.addWidget(self.undo_btn)
        self.refresh()

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        songs = songplan.get()
        self.list.clear()
        for number in songs:
            item = QListWidgetItem(song_label(self.db, number))
            item.setData(Qt.ItemDataRole.UserRole, number)
            self.list.addItem(item)
        self.list.setVisible(bool(songs))
        self.empty.setVisible(not songs)
        self.clear_btn.setVisible(bool(songs))
        row_height = 38
        self.list.setFixedHeight(min(len(songs), 9) * row_height + 10)

    def show_below(self, anchor) -> None:
        self.refresh()
        self.setFixedWidth(max(320, anchor.width()))
        self.adjustSize()
        self.move(anchor.mapToGlobal(QPoint(0, anchor.height() + 6)))
        self.show()

    def _save(self, songs: list) -> None:
        songplan.set_songs(songs)
        self.refresh()
        self.changed.emit()

    def _pick(self, item) -> None:
        number = item.data(Qt.ItemDataRole.UserRole)
        self.close()
        if number:
            self.picked.emit(str(number))

    def _moved(self, source: int, target: int) -> None:
        songs = songplan.get()
        if 0 <= source < len(songs):
            songs.insert(target, songs.pop(source))
            self._save(songs)

    def _remove_row(self, row: int) -> None:
        songs = songplan.get()
        if 0 <= row < len(songs):
            self._undo_songs = list(songs)
            del songs[row]
            self._save(songs)
            self.undo_btn.show()

    def _clear(self) -> None:
        self._undo_songs = songplan.get()
        self._save([])
        self.undo_btn.show()                        # Fenster bleibt offen, damit man es zurücknehmen kann
        self.adjustSize()

    def _undo(self) -> None:
        if self._undo_songs is not None:
            songs, self._undo_songs = self._undo_songs, None
            self.undo_btn.hide()
            self._save(songs)
            self.adjustSize()

    def hideEvent(self, event):
        self._undo_songs = None
        self.undo_btn.hide()
        super().hideEvent(event)

    def _context_menu(self, pos) -> None:
        row = self.list.row(self.list.itemAt(pos)) if self.list.itemAt(pos) else -1
        if row < 0:
            return
        menu = QMenu(self)
        menu.addAction("Aus der Liste nehmen", lambda: self._remove_row(row))
        menu.exec(self.list.viewport().mapToGlobal(pos))

    def eventFilter(self, obj, event):
        if obj is self.list and event.type() == QEvent.Type.KeyPress and event.key() in (
                Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self._remove_row(self.list.currentRow())
            return True
        return super().eventFilter(obj, event)
