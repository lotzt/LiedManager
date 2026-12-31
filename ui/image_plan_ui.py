"""Bilderfolgen für Termine: Dateien (Bilder, Musik, Videos) für einen Tag vormerken. Am Tag selbst kommen sie in die Ablage,
nach dem Termin werden sie samt Kopien gelöscht. Vormerken geht hier im Programm und von der Website (Datum wählen)."""
import logging
import os
import re
import shutil
from datetime import date, timedelta

from PyQt6.QtCore import QDate, QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QCalendarWidget, QComboBox, QDateEdit, QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem,
    QVBoxLayout,
)

from paths import user_data_dir
from services import file_types, image_plans
from ui.images_panel import image_paths_from_mime, is_sequence_file
from ui import theme as t

log = logging.getLogger(__name__)

FILE_NAME = "bilderfolgen.json"
FOLDER_NAME = "folgen"
CHECK_MS = 5 * 60 * 1000


def _plans_file() -> str:
    return str(user_data_dir() / FILE_NAME)


def _folder_for(day: date):
    return user_data_dir() / FOLDER_NAME / day.isoformat()


def _unique_target(folder, source: str):
    """Zielpfad im Ordner; gibt es den Namen schon (mit anderem Inhalt), wird „name (2)“ daraus."""
    target = folder / os.path.basename(source)
    stem, ext = os.path.splitext(target.name)
    number = 1
    while target.exists() and not os.path.samefile(source, target):
        number += 1
        target = folder / f"{stem} ({number}){ext}"
    return target


class ImagePlanController(QObject):
    """Verwaltet die vorgemerkten Folgen: anlegen, am Tag laden, nach dem Tag löschen."""
    changed = pyqtSignal()

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.plans = image_plans.load(_plans_file())
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.tick)
        self._timer.start(CHECK_MS)
        QTimer.singleShot(2500, self.tick)                 # beim Programmstart prüfen

    # --- vormerken ---------------------------------------------------------------------------------------------------
    def add_files(self, day: date, paths) -> int:
        """Kopiert die Dateien in den Ordner des Termins und merkt sie vor. Gibt die Anzahl zurück."""
        folder = _folder_for(day)
        folder.mkdir(parents=True, exist_ok=True)
        copied = []
        for source in paths:
            if not os.path.isfile(source):
                continue
            target = _unique_target(folder, source)
            if not target.exists():
                shutil.copy2(source, target)
            copied.append(str(target))
        if copied:
            image_plans.add(self.plans, day, copied)
            self._save()
            QTimer.singleShot(0, self.tick)                # gilt der Termin schon heute: sofort in die Ablage
        return len(copied)

    def remove(self, day_key: str) -> None:
        self.plans = [e for e in self.plans if e["date"] != day_key]
        shutil.rmtree(_folder_for(date.fromisoformat(day_key)), ignore_errors=True)
        self._save()

    # --- bearbeiten --------------------------------------------------------------------------------------------------
    def _unload(self, folder, paths=()) -> None:
        """Nimmt Dateien dieses Termins (auch daraus entstandene PDF-Seiten) wieder aus der Ablage."""
        panel = self.window.images_panel
        prefix = str(folder) + os.sep
        for path in [p for p in panel.paths() if p in paths or p.startswith(prefix)]:
            if path in panel.paths():
                panel.remove_row(panel.paths().index(path), undoable=False)

    def remove_file(self, day_key: str, index: int) -> bool:
        entry = image_plans.find(self.plans, day_key)
        if entry is None or not 0 <= index < len(entry["paths"]):
            return False
        folder = _folder_for(date.fromisoformat(day_key))
        path = entry["paths"][index]
        self._unload(folder, [path])
        image_plans.remove_file(self.plans, day_key, index)
        try:
            os.remove(path)
        except OSError:
            pass
        if image_plans.find(self.plans, day_key) is None:
            shutil.rmtree(folder, ignore_errors=True)
        self._save()
        return True

    def move_file(self, day_key: str, index: int, delta: int) -> bool:
        if not image_plans.move_file(self.plans, day_key, index, delta):
            return False
        self._save()
        return True

    def reschedule(self, day_key: str, new_day: date) -> bool:
        """Verschiebt einen Termin auf einen anderen Tag (die Dateien ziehen in den neuen Ordner um)."""
        entry = image_plans.find(self.plans, day_key)
        new_key = new_day.isoformat()
        if entry is None or new_key == day_key or new_day < date.today():
            return False
        old_folder = _folder_for(date.fromisoformat(day_key))
        self._unload(old_folder, entry["paths"])
        new_folder = _folder_for(new_day)
        new_folder.mkdir(parents=True, exist_ok=True)
        moved = []
        for source in entry["paths"]:
            if not os.path.isfile(source):
                continue
            target = _unique_target(new_folder, source)
            try:
                shutil.move(source, target)
            except OSError:
                log.warning("Datei konnte nicht verschoben werden: %s", source, exc_info=True)
                continue
            moved.append(str(target))
        image_plans.reschedule(self.plans, day_key, new_key, moved)
        shutil.rmtree(old_folder, ignore_errors=True)
        self._save()
        QTimer.singleShot(0, self.tick)
        return True

    def _save(self) -> None:
        try:
            image_plans.save(_plans_file(), self.plans)
        except OSError:
            log.warning("Bilderfolgen konnten nicht gespeichert werden", exc_info=True)
        self.changed.emit()

    # --- laden und aufräumen -----------------------------------------------------------------------------------------
    def tick(self, today: date = None) -> None:
        today = today or date.today()
        panel = self.window.images_panel
        changed = False
        for entry in image_plans.expired(self.plans, today):          # Termin vorbei: aus der Ablage nehmen, Dateien löschen
            folder = _folder_for(date.fromisoformat(entry["date"]))
            prefix = str(folder) + os.sep
            for path in [p for p in panel.paths() if p in entry["paths"] or p.startswith(prefix)]:   # auch PDF-Seiten
                if path in panel.paths():
                    panel.remove_row(panel.paths().index(path), undoable=False)
            shutil.rmtree(folder, ignore_errors=True)
            self.plans.remove(entry)
            changed = True
        for entry in image_plans.due(self.plans, today):              # Termin heute: in die Ablage laden
            existing = [p for p in entry["paths"] if os.path.isfile(p)]
            if existing:
                self.window.add_images(existing)
            entry["loaded"] = True
            changed = True
        if changed:
            self._save()

    def load_now(self, day_key: str) -> int:
        """Dateien eines (noch nicht fälligen) Termins sofort in die Ablage legen. Der Termin gilt danach als geladen,
        am Tag selbst kommt nichts doppelt. Gibt die Zahl der geladenen Dateien zurück."""
        entry = image_plans.find(self.plans, day_key)
        if entry is None or entry.get("loaded"):
            return 0
        existing = [p for p in entry["paths"] if os.path.isfile(p)]
        if existing:
            self.window.add_images(existing)
            entry["loaded"] = True
            self._save()
        return len(existing)

    def open_dialog(self) -> None:
        ImagePlanDialog(self, self.window).exec()


class DateDropdown(QComboBox):
    """Datum als Auswahlliste: die nächsten Sonntage, dazu „Anderes Datum …“ (öffnet einen Kalender)."""
    WEEKS = 12
    CUSTOM = "Anderes Datum …"

    def __init__(self, parent=None):
        super().__init__(parent)
        today = date.today()
        first = today + timedelta(days=(6 - today.weekday()) % 7)        # nächster Sonntag (heute, wenn Sonntag)
        for week in range(self.WEEKS):
            self._add_day(first + timedelta(weeks=week))
        self.addItem(self.CUSTOM, None)
        self._last = 0
        self.activated.connect(self._chosen)

    @staticmethod
    def _text(day: date) -> str:
        return QDate(day.year, day.month, day.day).toString("dddd, dd.MM.yyyy")

    def _add_day(self, day: date, at: int = None) -> None:
        if at is None:
            self.addItem(self._text(day), day.isoformat())
        else:
            self.insertItem(at, self._text(day), day.isoformat())

    def day(self) -> date:
        key = self.currentData()
        return date.fromisoformat(key) if key else date.today()

    def date(self) -> QDate:                      # wie QDateEdit.date(): so bleibt der übrige Code unverändert
        d = self.day()
        return QDate(d.year, d.month, d.day)

    def select_day(self, day: date) -> None:
        index = self.findData(day.isoformat())
        if index < 0:
            index = 0
            self._add_day(day, 0)
        self.setCurrentIndex(index)
        self._last = index

    def _chosen(self, index: int) -> None:
        if self.itemData(index) is not None:
            self._last = index
            return
        picker = QDialog(self)
        picker.setWindowTitle("Datum wählen")
        box = QVBoxLayout(picker)
        calendar = QCalendarWidget()
        calendar.setMinimumDate(QDate.currentDate())
        calendar.setSelectedDate(self.date())
        box.addWidget(calendar)
        calendar.activated.connect(lambda *_: picker.accept())        # Doppelklick übernimmt das Datum
        ok = QPushButton("Übernehmen")
        ok.setDefault(True)
        ok.clicked.connect(picker.accept)
        box.addWidget(ok)
        if picker.exec() == QDialog.DialogCode.Accepted:
            d = calendar.selectedDate()
            self.select_day(date(d.year(), d.month(), d.day()))
        else:
            self.setCurrentIndex(self._last)


class ImagePlanDialog(QDialog):
    """Termine für Bilderfolgen: Datum wählen, Dateien hineinziehen – am Tag selbst kommen sie in die Ablage."""
    FILTER = file_types.dialog_filter()

    def __init__(self, controller: ImagePlanController, parent=None):
        super().__init__(parent)
        self.ctl = controller
        self.setAcceptDrops(True)                  # Dateien direkt auf das Fenster ziehen (der Programm-Filter ruht bei Dialogen)
        self.setWindowTitle("Bilderfolgen planen")
        self.setMinimumSize(520, 520)
        self.setStyleSheet(
            t.input_style("QDateEdit", "0 12px") + t.input_style("QComboBox", "0 12px") + f"""
            QDateEdit::drop-down, QComboBox::drop-down {{ border: 0; width: 26px; }}
            QComboBox QAbstractItemView {{ background: {t.SURFACE}; color: {t.TEXT_PRIMARY}; selection-background-color: {t.ACCENT_DEEP}; outline: 0; }}
            QCalendarWidget QWidget {{ background: {t.SURFACE}; color: {t.TEXT_PRIMARY}; }}
            QCalendarWidget QAbstractItemView {{ selection-background-color: {t.ACCENT_DEEP};
                selection-color: {t.TEXT_PRIMARY}; outline: 0; }}
            QCalendarWidget QToolButton {{ color: {t.TEXT_PRIMARY}; background: transparent; border: 0; padding: 4px 8px; }}
            QTreeWidget {{ background: {t.SURFACE}; border: 1px solid {t.BORDER}; border-radius: {t.RADIUS}px;
                color: {t.TEXT_PRIMARY}; font-size: {t.FS}px; padding: 6px; outline: 0; }}
            QTreeWidget::item {{ padding: 7px 6px; border-radius: 8px; }}
            QTreeWidget::item:hover {{ background: rgba(255,255,255,0.04); }}
            QTreeWidget::item:selected {{ background: {t.ACCENT_TINT}; color: {t.ACCENT_LIGHT}; }}
            QTreeWidget::branch {{ background: transparent; }}
            """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        title = QLabel("Bilderfolgen planen")
        title.setStyleSheet(f"font-size: 18px; font-weight: 600; color: {t.TEXT_PRIMARY}; background: transparent;")
        layout.addWidget(title)

        row = QHBoxLayout()
        row.setSpacing(10)
        self.date_edit = DateDropdown()
        self.date_edit.setFixedHeight(t.BTN)
        row.addWidget(self.date_edit, 1)
        add_btn = QPushButton("Dateien hinzufügen …")
        add_btn.setFixedHeight(t.BTN)
        add_btn.setStyleSheet(t.pill_button_style())
        add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        add_btn.setToolTip("Dateien für das gewählte Datum aussuchen")
        add_btn.clicked.connect(self._add_files)
        row.addWidget(add_btn)
        layout.addLayout(row)

        self.drop_hint = QLabel("Bilder, PDFs, PowerPoint, Keynote, Musik oder Videos hierher ziehen")
        self.drop_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.drop_hint.setFixedHeight(64)
        self.drop_hint.setStyleSheet(
            f"color: {t.TEXT_MUTED}; font-size: {t.FS}px; background: transparent; "
            f"border: 1px dashed {t.ACCENT_BORDER}; border-radius: {t.RADIUS}px;")
        layout.addWidget(self.drop_hint)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(18)
        self.tree.setToolTip("Doppelklick auf einen Termin: Datum ändern")
        self.tree.itemDoubleClicked.connect(self._edit_date)
        layout.addWidget(self.tree, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.up_btn = self._pill("▲", "Datei eine Stelle nach oben", lambda: self._move_file(-1), 46)
        self.down_btn = self._pill("▼", "Datei eine Stelle nach unten", lambda: self._move_file(1), 46)
        self.load_btn = self._pill("Jetzt laden", "Die Dateien dieses Termins sofort in die Ablage legen – "
                                   "auch wenn der Tag noch nicht da ist", self._load_now, 110)
        self.remove_btn = self._pill("Entfernen", "Gewählte Datei oder den ganzen Termin entfernen", self._remove)
        close_btn = self._pill("Fertig", "", self.accept)
        close_btn.setDefault(True)
        for button in (self.up_btn, self.down_btn, self.load_btn, self.remove_btn):
            buttons.addWidget(button)
        buttons.addStretch(1)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)
        self.tree.currentItemChanged.connect(lambda *_: self._sync_buttons())
        self._refresh()

    @staticmethod
    def _pill(text, tip, slot, width=None):
        button = QPushButton(text)
        button.setFixedHeight(40)
        if width:
            button.setFixedWidth(width)
        button.setStyleSheet(t.pill_button_style(radius=20))
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        if tip:
            button.setToolTip(tip)
        button.clicked.connect(slot)
        return button

    # --- Liste ------------------------------------------------------------------------------------------------------
    def _day(self) -> date:
        d = self.date_edit.date()
        return date(d.year(), d.month(), d.day())

    def _current(self):
        """(Datumsschlüssel, Dateiindex oder None) des gewählten Eintrags."""
        item = self.tree.currentItem()
        if item is None:
            return None, None
        parent = item.parent()
        if parent is None:
            return item.data(0, Qt.ItemDataRole.UserRole), None
        return parent.data(0, Qt.ItemDataRole.UserRole), parent.indexOfChild(item)

    def _refresh(self, select_key: str = None, select_file: int = None) -> None:
        keep_key, keep_file = self._current()
        select_key = select_key or keep_key
        if select_file is None and select_key == keep_key:
            select_file = keep_file
        self.tree.clear()
        today = date.today()
        target = None
        for entry in self.ctl.plans:
            top = QTreeWidgetItem([image_plans.label(entry, today)])
            top.setData(0, Qt.ItemDataRole.UserRole, entry["date"])
            font = top.font(0)
            font.setBold(True)
            top.setFont(0, font)
            for number, path in enumerate(entry["paths"], 1):
                child = QTreeWidgetItem([f"{number}.  {os.path.basename(path)}"])
                top.addChild(child)
            self.tree.addTopLevelItem(top)
            top.setExpanded(True)
            if entry["date"] == select_key:
                target = top if select_file is None or not 0 <= select_file < top.childCount() else top.child(select_file)
        if target is None and self.tree.topLevelItemCount():
            target = self.tree.topLevelItem(0)
        if target is not None:
            self.tree.setCurrentItem(target)
        self.drop_hint.setVisible(True)
        self._sync_buttons()

    def _sync_buttons(self) -> None:
        key, index = self._current()
        self.remove_btn.setEnabled(key is not None)
        plan = image_plans.find(self.ctl.plans, key) if key else None
        self.load_btn.setEnabled(plan is not None and not plan.get("loaded") and bool(plan["paths"]))
        self.up_btn.setEnabled(index is not None and index > 0)
        entry = image_plans.find(self.ctl.plans, key) if key else None
        self.down_btn.setEnabled(index is not None and entry is not None and index < len(entry["paths"]) - 1)

    # --- Aktionen ---------------------------------------------------------------------------------------------------
    def _add_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Dateien für den Termin", "", self.FILTER)
        if paths:
            self._add(paths)

    def _add(self, paths: list) -> None:
        day = self._day()
        if day < date.today():
            QMessageBox.information(self, "Bilderfolgen", "Das Datum liegt in der Vergangenheit.")
            return
        self.ctl.add_files(day, paths)
        self._refresh(day.isoformat())

    def _load_now(self) -> None:
        key, _index = self._current()
        if key is None:
            return
        loaded = self.ctl.load_now(key)
        if loaded:
            QMessageBox.information(self, "Bilderfolgen", f"{loaded} Datei(en) liegen jetzt in der Ablage.")
        else:
            QMessageBox.information(self, "Bilderfolgen", "Dieser Termin hat keine Dateien, die noch vorhanden sind.")
        self._refresh(key)

    def _edit_date(self, item, _column=0) -> None:
        if item.parent() is not None:
            return
        key = item.data(0, Qt.ItemDataRole.UserRole)
        old = date.fromisoformat(key)
        picker = QDialog(self)
        picker.setWindowTitle("Termin verschieben")
        box = QVBoxLayout(picker)
        box.setContentsMargins(20, 18, 20, 18)
        box.setSpacing(12)
        edit = QDateEdit(QDate(old.year, old.month, old.day))
        edit.setCalendarPopup(True)
        edit.setDisplayFormat("dddd, dd.MM.yyyy")
        edit.setMinimumDate(QDate.currentDate())
        edit.setFixedHeight(t.BTN)
        edit.setStyleSheet(self.styleSheet())
        box.addWidget(edit)
        row = QHBoxLayout()
        row.addStretch(1)
        cancel = self._pill("Abbrechen", "", picker.reject)
        ok = self._pill("Verschieben", "", picker.accept)
        ok.setDefault(True)
        row.addWidget(cancel)
        row.addWidget(ok)
        box.addLayout(row)
        if picker.exec() == QDialog.DialogCode.Accepted:
            d = edit.date()
            new_day = date(d.year(), d.month(), d.day())
            if self.ctl.reschedule(key, new_day):
                self._refresh(new_day.isoformat())

    def _move_file(self, delta: int) -> None:
        key, index = self._current()
        if key is not None and index is not None and self.ctl.move_file(key, index, delta):
            self._refresh(key, index + delta)

    def _remove(self) -> None:
        key, index = self._current()
        if key is None:
            return
        if index is None:
            if QMessageBox.question(self, "Bilderfolgen", "Termin samt Dateien entfernen?") \
                    == QMessageBox.StandardButton.Yes:
                self.ctl.remove(key)
                self._refresh()
            return
        self.ctl.remove_file(key, index)
        self._refresh(key, index)

    # --- Dateien auf das Fenster ziehen --------------------------------------------------------------------------------
    def dragEnterEvent(self, event):
        if image_paths_from_mime(event.mimeData()):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if image_paths_from_mime(event.mimeData()):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        paths = image_paths_from_mime(event.mimeData())
        if not paths:
            super().dropEvent(event)
            return
        event.acceptProposedAction()
        files = []
        for path in paths:
            if os.path.isdir(path):                       # Ordner: alle passenden Dateien darin, in natürlicher Reihenfolge
                names = sorted(os.listdir(path), key=lambda n: [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", n)])
                files += [os.path.join(path, n) for n in names if is_sequence_file(os.path.join(path, n))]
            else:
                files.append(path)
        QTimer.singleShot(0, lambda: self._add(files))
