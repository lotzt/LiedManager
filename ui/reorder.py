"""Einträge einer Liste per Maus ziehen, um die Reihenfolge zu ändern (eigene, einfache Umsetzung statt Qts InternalMove)."""
from __future__ import annotations

from PyQt6.QtCore import QMimeData, QPoint, Qt
from PyQt6.QtGui import QColor, QDrag, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QApplication, QListWidget

ROW_MIME = "application/x-liedmanager-row"


def final_index(source: int, insert_before: int) -> int:
    """Stelle, an der ein Eintrag nach dem Herausnehmen steht, wenn er vor Position ``insert_before`` eingefügt wird."""
    return insert_before - 1 if insert_before > source else insert_before


class ReorderMixin:
    """Für Unterklassen von QListWidget (Mischklasse zuerst): Ziehen eines Eintrags meldet ``row_moved(von, nach)``."""
    # Die Unterklasse (ein QListWidget) muss das Signal ``row_moved = pyqtSignal(int, int)`` selbst anlegen: (von, nach).

    def _reorder_setup(self) -> None:
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self._drag_start = None
        self._drop_before = None

    # --- Ziehen starten ----------------------------------------------------------------------------------------------
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag_start = None
        super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event):
        start = self._drag_start
        if (start is not None and event.buttons() & Qt.MouseButton.LeftButton
                and (event.position().toPoint() - start).manhattanLength() >= QApplication.startDragDistance()):
            self._drag_start = None
            row = self.indexAt(start).row()
            if row >= 0:
                self._start_drag(row)
                return
        super().mouseMoveEvent(event)

    def _start_drag(self, row: int) -> None:
        mime = QMimeData()
        mime.setData(ROW_MIME, str(row).encode())
        drag = QDrag(self)
        drag.setMimeData(mime)
        rect = self.visualRect(self.model().index(row, 0))
        pixmap = self.viewport().grab(rect)
        if not pixmap.isNull():
            pixmap = pixmap.scaledToWidth(min(pixmap.width(), 220), Qt.TransformationMode.SmoothTransformation)
            drag.setPixmap(pixmap)
            drag.setHotSpot(QPoint(pixmap.width() // 2, pixmap.height() // 2))
        drag.exec(Qt.DropAction.MoveAction)
        self._drop_before = None
        self.viewport().update()

    # --- Ablegen ----------------------------------------------------------------------------------------------------
    def _insert_position(self, pos: QPoint) -> int:
        index = self.indexAt(pos)
        if not index.isValid():
            return self.count() if self.count() == 0 or pos.y() > self.visualRect(self.model().index(self.count() - 1, 0)).bottom() else 0
        rect = self.visualRect(index)
        return index.row() + (1 if pos.y() > rect.center().y() else 0)

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(ROW_MIME) and event.source() is self:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat(ROW_MIME) and event.source() is self:
            self._drop_before = self._insert_position(event.position().toPoint())
            self.viewport().update()
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self._drop_before = None
        self.viewport().update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        if not (event.mimeData().hasFormat(ROW_MIME) and event.source() is self):
            event.ignore()
            return
        source = int(bytes(event.mimeData().data(ROW_MIME)).decode())
        target = final_index(source, self._insert_position(event.position().toPoint()))
        self._drop_before = None
        self.viewport().update()
        event.acceptProposedAction()
        if target != source and 0 <= source < self.count():
            self.row_moved.emit(source, max(0, min(target, self.count() - 1)))

    def paintEvent(self, event):
        super().paintEvent(event)
        before = self._drop_before
        if before is None or not self.count():
            return
        if before >= self.count():
            y = self.visualRect(self.model().index(self.count() - 1, 0)).bottom()
        else:
            y = self.visualRect(self.model().index(before, 0)).top()
        painter = QPainter(self.viewport())
        painter.setPen(QPen(QColor("#d9a35f"), 3))
        painter.drawLine(4, y, self.viewport().width() - 4, y)
        painter.end()
