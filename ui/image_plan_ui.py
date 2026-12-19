"""Bilderfolgen für Termine: Dateien (Bilder, Musik, Videos) für einen Tag vormerken. Am Tag selbst kommen sie in die Ablage,
nach dem Termin werden sie samt Kopien gelöscht. Vormerken geht hier im Programm und von der Website (Datum wählen)."""
import logging
import os
import re
import shutil
from datetime import date, timedelta

from PyQt6.QtCore import QDate, QObject, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QDateEdit, QDialog, QFileDialog, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton, QVBoxLayout,
)

from paths import user_data_dir
from services import image_plans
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
                panel.remove_row(panel.paths().index(path))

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
                    panel.remove_row(panel.paths().index(path))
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

    def open_dialog(self) -> None:
        ImagePlanDialog(self, self.window).exec()


class ImagePlanDialog(QDialog):
    """Liste aller vorgemerkten Termine: Datei-Inhalt ansehen, Reihenfolge ändern, Dateien entfernen, Termin verschieben."""
    FILTER = ("Bilder, PDF, Musik, Videos (*.pdf *.png *.jpg *.jpeg *.gif *.bmp *.webp *.mp3 *.m4a *.aac "
              "*.wav *.ogg *.opus *.flac *.mp4 *.mov *.m4v *.webm *.mkv *.avi);;Alle Dateien (*)")

    def __init__(self, controller: ImagePlanController, parent=None):
        super().__init__(parent)
        self.ctl = controller
        self.setAcceptDrops(True)                  # Dateien direkt auf das Fenster ziehen (der Programm-Filter ruht bei Dialogen)
        self.setWindowTitle("Bilderfolgen planen")
        self.setMinimumSize(640, 460)
        layout = QVBoxLayout(self)
        hint = QLabel("Bilder, PDFs, Musik und Videos für einen Termin vormerken. Am Tag selbst kommen sie in die Ablage, "
                      "nach dem Termin werden sie gelöscht. Dateien lassen sich auch direkt in dieses Fenster ziehen.")
        hint.setWordWrap(True)
        hint.setStyleSheet(t.hint_style())
        layout.addWidget(hint)

        row = QHBoxLayout()
        row.addWidget(QLabel("Datum:"))
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dddd, dd.MM.yyyy")
        today = date.today()
        sunday = today + timedelta(days=(6 - today.weekday()) % 7)      # nächster Sonntag (heute, wenn Sonntag)
        self.date_edit.setDate(QDate(sunday.year, sunday.month, sunday.day))
        row.addWidget(self.date_edit, 1)
        add_btn = QPushButton("Dateien hinzufügen …")
        add_btn.setToolTip("Fügt Dateien für das gewählte Datum hinzu")
        add_btn.clicked.connect(self._add_files)
        take_btn = QPushButton("Aktuelle Ablage vormerken")
        take_btn.setToolTip("Legt die Dateien, die jetzt in der Ablage liegen, für das gewählte Datum zurück")
        take_btn.clicked.connect(self._take_current)
        row.addWidget(add_btn)
        row.addWidget(take_btn)
        layout.addLayout(row)

        columns = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(QLabel("Termine:"))
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._on_plan_selected)
        left.addWidget(self.list, 1)
        plan_buttons = QHBoxLayout()
        move_btn = QPushButton("Auf Datum verschieben")
        move_btn.setToolTip("Legt den gewählten Termin auf das oben eingestellte Datum")
        move_btn.clicked.connect(self._reschedule)
        load_btn = QPushButton("Jetzt laden")
        load_btn.setToolTip("Legt die Dateien des gewählten Termins sofort in die Ablage")
        load_btn.clicked.connect(self._load_now)
        del_btn = QPushButton("Termin löschen")
        del_btn.clicked.connect(self._delete)
        for button in (move_btn, load_btn, del_btn):
            plan_buttons.addWidget(button)
        left.addLayout(plan_buttons)
        columns.addLayout(left, 1)

        right = QVBoxLayout()
        right.addWidget(QLabel("Dateien des Termins:"))
        self.files = QListWidget()
        right.addWidget(self.files, 1)
        file_buttons = QHBoxLayout()
        up_btn = QPushButton("▲")
        up_btn.setToolTip("Eine Stelle nach oben")
        up_btn.clicked.connect(lambda: self._move_file(-1))
        down_btn = QPushButton("▼")
        down_btn.setToolTip("Eine Stelle nach unten")
        down_btn.clicked.connect(lambda: self._move_file(1))
        remove_btn = QPushButton("Datei entfernen")
        remove_btn.clicked.connect(self._remove_file)
        for button in (up_btn, down_btn, remove_btn):
            file_buttons.addWidget(button)
        right.addLayout(file_buttons)
        columns.addLayout(right, 1)
        layout.addLayout(columns, 1)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        close_btn = QPushButton("Schließen")
        close_btn.clicked.connect(self.accept)
        bottom.addWidget(close_btn)
        layout.addLayout(bottom)
        self._refresh()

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
        day = self._day()
        QTimer.singleShot(0, lambda: (self.ctl.add_files(day, files), self._refresh(day.isoformat())))

    def _day(self) -> date:
        d = self.date_edit.date()
        return date(d.year(), d.month(), d.day())

    def _selected(self):
        row = self.list.currentRow()
        return self.ctl.plans[row] if 0 <= row < len(self.ctl.plans) else None

    def _refresh(self, select_key: str = None) -> None:
        """Baut beide Listen neu auf und behält den gewählten Termin (oder wählt ``select_key``)."""
        keep = select_key or (self._selected() or {}).get("date")
        self.list.blockSignals(True)
        self.list.clear()
        today = date.today()
        row = 0
        for number, entry in enumerate(self.ctl.plans):
            self.list.addItem(image_plans.label(entry, today))
            if entry["date"] == keep:
                row = number
        if self.ctl.plans:
            self.list.setCurrentRow(row)
        self.list.blockSignals(False)
        self._fill_files()

    def _fill_files(self, keep_row: int = None) -> None:
        self.files.clear()
        entry = self._selected()
        if entry is None:
            self.files.addItem("Noch nichts vorgemerkt.")
            return
        for number, path in enumerate(entry["paths"], 1):
            self.files.addItem(f"{number}. {os.path.basename(path)}")
        if keep_row is not None and self.files.count():
            self.files.setCurrentRow(max(0, min(keep_row, self.files.count() - 1)))

    def _on_plan_selected(self, _row: int) -> None:
        entry = self._selected()
        if entry is not None:
            day = date.fromisoformat(entry["date"])
            self.date_edit.setDate(QDate(day.year, day.month, day.day))
        self._fill_files()

    def _add_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Dateien für den Termin", "", self.FILTER)
        if paths:
            day = self._day()
            self.ctl.add_files(day, paths)
            self._refresh(day.isoformat())

    def _take_current(self) -> None:
        paths = self.ctl.window.images_panel.paths()
        if not paths:
            QMessageBox.information(self, "Bilderfolgen", "Die Ablage ist leer.")
            return
        day = self._day()
        self.ctl.add_files(day, paths)
        self._refresh(day.isoformat())

    def _load_now(self) -> None:
        entry = self._selected()
        if entry is not None:
            self.ctl.window.add_images([p for p in entry["paths"] if os.path.isfile(p)])

    def _reschedule(self) -> None:
        entry = self._selected()
        if entry is None:
            return
        new_day = self._day()
        if new_day < date.today():
            QMessageBox.information(self, "Bilderfolgen", "Das Datum liegt in der Vergangenheit.")
            return
        if new_day.isoformat() != entry["date"]:
            self.ctl.reschedule(entry["date"], new_day)
            self._refresh(new_day.isoformat())

    def _delete(self) -> None:
        entry = self._selected()
        if entry is not None and QMessageBox.question(self, "Bilderfolgen", f"Termin am {entry['date']} samt Dateien löschen?") \
                == QMessageBox.StandardButton.Yes:
            self.ctl.remove(entry["date"])
            self._refresh()

    def _move_file(self, delta: int) -> None:
        entry, row = self._selected(), self.files.currentRow()
        if entry is not None and row >= 0 and self.ctl.move_file(entry["date"], row, delta):
            self._fill_files(row + delta)

    def _remove_file(self) -> None:
        entry, row = self._selected(), self.files.currentRow()
        if entry is None or row < 0:
            return
        key = entry["date"]
        self.ctl.remove_file(key, row)
        self._refresh(key)
        self._fill_files(row)
