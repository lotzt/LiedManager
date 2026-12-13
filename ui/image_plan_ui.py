"""Bilderfolgen für Termine: Dateien (Bilder, Musik, Videos) für einen Tag vormerken. Am Tag selbst kommen sie in die Ablage,
nach dem Termin werden sie samt Kopien gelöscht. Vormerken geht hier im Programm und von der Website (Datum wählen)."""
import logging
import os
import shutil
from datetime import date, timedelta

from PyQt6.QtCore import QDate, QObject, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QDateEdit, QDialog, QFileDialog, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton, QVBoxLayout,
)

from paths import user_data_dir
from services import image_plans
from ui import theme as t

log = logging.getLogger(__name__)

FILE_NAME = "bilderfolgen.json"
FOLDER_NAME = "folgen"
CHECK_MS = 5 * 60 * 1000


def _plans_file() -> str:
    return str(user_data_dir() / FILE_NAME)


def _folder_for(day: date):
    return user_data_dir() / FOLDER_NAME / day.isoformat()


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
            target = folder / os.path.basename(source)
            stem, ext = os.path.splitext(target.name)
            number = 1
            while target.exists() and not os.path.samefile(source, target):
                number += 1
                target = folder / f"{stem} ({number}){ext}"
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
    def __init__(self, controller: ImagePlanController, parent=None):
        super().__init__(parent)
        self.ctl = controller
        self.setWindowTitle("Bilderfolgen planen")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        hint = QLabel("Bilder, Musik und Videos für einen Termin vormerken. Am Tag selbst kommen sie in die Ablage, "
                      "nach dem Termin werden sie gelöscht.")
        hint.setWordWrap(True)
        hint.setStyleSheet(t.hint_style())
        layout.addWidget(hint)
        row = QHBoxLayout()
        row.addWidget(QLabel("Termin:"))
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dddd, dd.MM.yyyy")
        today = date.today()
        sunday = today + timedelta(days=(6 - today.weekday()) % 7)      # nächster Sonntag (heute, wenn Sonntag)
        self.date_edit.setDate(QDate(sunday.year, sunday.month, sunday.day))
        row.addWidget(self.date_edit, 1)
        layout.addLayout(row)
        buttons = QHBoxLayout()
        add_btn = QPushButton("Dateien hinzufügen …")
        add_btn.clicked.connect(self._add_files)
        take_btn = QPushButton("Aktuelle Ablage vormerken")
        take_btn.setToolTip("Legt die Dateien, die jetzt in der Ablage liegen, für den Termin zurück")
        take_btn.clicked.connect(self._take_current)
        buttons.addWidget(add_btn)
        buttons.addWidget(take_btn)
        layout.addLayout(buttons)
        layout.addWidget(QLabel("Vorgemerkt:"))
        self.list = QListWidget()
        self.list.setMinimumHeight(140)
        layout.addWidget(self.list, 1)
        bottom = QHBoxLayout()
        load_btn = QPushButton("Jetzt in die Ablage laden")
        load_btn.clicked.connect(self._load_now)
        del_btn = QPushButton("Vormerkung löschen")
        del_btn.clicked.connect(self._delete)
        close_btn = QPushButton("Schließen")
        close_btn.clicked.connect(self.accept)
        bottom.addWidget(load_btn)
        bottom.addWidget(del_btn)
        bottom.addStretch(1)
        bottom.addWidget(close_btn)
        layout.addLayout(bottom)
        self._refresh()

    def _day(self) -> date:
        d = self.date_edit.date()
        return date(d.year(), d.month(), d.day())

    def _refresh(self) -> None:
        self.list.clear()
        today = date.today()
        for entry in self.ctl.plans:
            self.list.addItem(image_plans.label(entry, today))
        if not self.ctl.plans:
            self.list.addItem("Noch nichts vorgemerkt.")

    def _selected(self):
        row = self.list.currentRow()
        return self.ctl.plans[row] if 0 <= row < len(self.ctl.plans) else None

    def _add_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Dateien für den Termin", "",
                                                "Bilder, PDF, Musik, Videos (*.pdf *.png *.jpg *.jpeg *.gif *.bmp *.webp *.mp3 *.m4a *.aac "
                                                "*.wav *.ogg *.opus *.flac *.mp4 *.mov *.m4v *.webm *.mkv *.avi);;Alle Dateien (*)")
        if paths:
            self.ctl.add_files(self._day(), paths)
            self._refresh()

    def _take_current(self) -> None:
        paths = self.ctl.window.images_panel.paths()
        if not paths:
            QMessageBox.information(self, "Bilderfolgen", "Die Ablage ist leer.")
            return
        self.ctl.add_files(self._day(), paths)
        self._refresh()

    def _load_now(self) -> None:
        entry = self._selected()
        if entry is not None:
            self.ctl.window.add_images([p for p in entry["paths"] if os.path.isfile(p)])

    def _delete(self) -> None:
        entry = self._selected()
        if entry is not None and QMessageBox.question(self, "Bilderfolgen", f"Vormerkung für den {entry['date']} löschen?") \
                == QMessageBox.StandardButton.Yes:
            self.ctl.remove(entry["date"])
            self._refresh()
