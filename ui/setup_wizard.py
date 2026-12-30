"""Einrichtungsassistent für die eigene Website: Adresse und Token eintragen, remote.php hochladen, alles prüfen.

Erscheint beim ersten Start (solange noch keine Website eingetragen ist) und lässt sich jederzeit in Einstellungen →
Remote wieder öffnen.
"""
import threading

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QStackedWidget, QVBoxLayout, QWidget,
)

from services import site_setup, site_upload
from services.remote_relay import token_problem
from services.server_sync import url_problem
from services.settings import app_settings
from ui import theme as t
from ui.settings.form import FormBuilder
from ui.web_remote_ui import KEY_DEVICE_NAME, KEY_SITE_ENABLED, KEY_SITE_TOKEN, KEY_SITE_URL

KEY_SETUP_DONE = "setup_wizard_done"          # der Assistent wurde einmal gezeigt (fertig oder übersprungen)


def should_offer() -> bool:
    """Beim Start anbieten, solange keine Website eingetragen ist und der Assistent noch nie lief."""
    s = app_settings()
    return not str(s.value(KEY_SITE_URL, "", type=str)).strip() and not s.value(KEY_SETUP_DONE, False, type=bool)


class SetupWizard(QDialog, FormBuilder):
    upload_done = pyqtSignal(bool, str)
    check_done = pyqtSignal(list)

    INTRO, ACCESS, UPLOAD, CHECK = range(4)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Website einrichten")
        self.setModal(True)
        self.setMinimumWidth(520)
        self.setStyleSheet(f"QDialog {{ background: {t.CARD_BG}; }} QLabel {{ color: {t.TEXT_PRIMARY}; }}")
        self.settings = app_settings()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 22, 24, 20)
        outer.setSpacing(14)
        self.heading = QLabel("")
        self.heading.setStyleSheet(f"font-size: {t.FS + 4}px; font-weight: 700; color: {t.TEXT_PRIMARY};")
        outer.addWidget(self.heading)
        self.stack = QStackedWidget()
        self.stack.addWidget(self._intro_page())
        self.stack.addWidget(self._access_page())
        self.stack.addWidget(self._upload_page())
        self.stack.addWidget(self._check_page())
        outer.addWidget(self.stack, 1)
        self.error = QLabel("")
        self.error.setWordWrap(True)
        self.error.setStyleSheet("color: #E57373;")
        outer.addWidget(self.error)
        buttons = QHBoxLayout()
        self.back_btn = self._outline_button("Zurück")
        self.skip_btn = self._outline_button("Später")
        self.next_btn = self._outline_button("Weiter")
        self.back_btn.clicked.connect(self._back)
        self.skip_btn.clicked.connect(self.reject)
        self.next_btn.clicked.connect(self._next)
        buttons.addWidget(self.skip_btn)
        buttons.addStretch()
        buttons.addWidget(self.back_btn)
        buttons.addWidget(self.next_btn)
        outer.addLayout(buttons)
        self.upload_done.connect(self._upload_finished)
        self.check_done.connect(self._show_check)
        self._go(self.INTRO)

    # --- Seiten ---------------------------------------------------------------------------------------------------
    @staticmethod
    def _text(message: str) -> QLabel:
        label = QLabel(message)
        label.setWordWrap(True)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setStyleSheet(f"color: {t.TEXT_PRIMARY}; font-size: {t.FS}px;")
        return label

    def _page(self, *widgets) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        for widget in widgets:
            layout.addWidget(widget)
        layout.addStretch()
        return page

    def _intro_page(self) -> QWidget:
        return self._page(self._text(
            "Mit der Website bedienst du LiedManager vom Handy aus, auch Lieder vormerken und Bilder hochladen geht, "
            "wenn das Programm aus ist.\n\n"
            "Du brauchst dafür:\n"
            "• Webspace mit PHP und MySQL (z. B. All-Inkl) und eine Domain mit HTTPS\n"
            "• die Datei liedmanager-zugang.php mit Token, PIN und Datenbank (Vorlage: liedmanager-zugang.beispiel.php), "
            "bereits auf dem Server\n"
            "• die FTP-Zugangsdaten – damit lädt der Assistent remote.php für dich hoch\n\n"
            "Es dauert etwa fünf Minuten."))

    def _access_page(self) -> QWidget:
        self.url_input = self._line_edit("https://deine-domain.de/steuerung/remote.php")
        self.token_input = self._line_edit("Token aus liedmanager-zugang.php")
        self.token_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.name_input = self._line_edit("z. B. Kirche, Büro, Laptop")
        return self._page(
            self._text("Wo liegt die Website später, und wie heißt dieser Computer?"),
            self._field("Adresse von remote.php", self.url_input,
                        "Mit https:// – die Datei muss nicht schon dort liegen, der nächste Schritt lädt sie hoch."),
            self._field("Token", self.token_input, "Mindestens 16 Zeichen, dasselbe wie in liedmanager-zugang.php."),
            self._field("Name dieses Computers", self.name_input, "So erscheint er in der Fernsteuerung."))

    def _upload_page(self) -> QWidget:
        self.ftp_host = self._line_edit("ftp.deine-domain.de")
        self.ftp_user = self._line_edit("FTP-Benutzer")
        self.ftp_password = self._line_edit("FTP-Passwort")
        self.ftp_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.ftp_dir = self._line_edit("steuerung")
        self.ftp_btn = self._outline_button("remote.php jetzt hochladen")
        self.ftp_btn.clicked.connect(self._start_upload)
        self.ftp_status = QLabel("")
        self.ftp_status.setWordWrap(True)
        self.ftp_status.setStyleSheet(t.hint_style())
        return self._page(
            self._text("remote.php auf den Server laden (verschlüsselt per FTPS). Liegt sie schon dort, kannst du "
                       "diesen Schritt mit „Weiter“ überspringen."),
            self._two_fields(self._field("FTP-Server", self.ftp_host), self._field("Ordner", self.ftp_dir)),
            self._two_fields(self._field("FTP-Benutzer", self.ftp_user), self._field("FTP-Passwort", self.ftp_password)),
            self.ftp_btn, self.ftp_status)

    def _check_page(self) -> QWidget:
        self.check_label = self._text("")
        self.check_label.setTextFormat(Qt.TextFormat.PlainText)
        return self._page(self._text("Der Assistent prüft jetzt, ob alles zusammenpasst:"), self.check_label)

    # --- Ablauf ---------------------------------------------------------------------------------------------------
    def _go(self, page: int) -> None:
        self.error.setText("")
        self.stack.setCurrentIndex(page)
        self.heading.setText(("Willkommen", "Schritt 1 von 3: Zugang", "Schritt 2 von 3: Datei hochladen",
                              "Schritt 3 von 3: Prüfen")[page])
        self.back_btn.setVisible(page > self.INTRO)
        self.next_btn.setText(("Los geht’s", "Weiter", "Weiter", "Fertig")[page])
        self.next_btn.setEnabled(True)
        if page == self.ACCESS:
            self.url_input.setText(self.url_input.text() or str(self.settings.value(KEY_SITE_URL, "", type=str)))
        if page == self.UPLOAD:
            saved = site_upload.saved()
            self.ftp_host.setText(self.ftp_host.text() or saved[site_upload.KEY_FTP_HOST])
            self.ftp_user.setText(self.ftp_user.text() or saved[site_upload.KEY_FTP_USER])
            self.ftp_password.setText(self.ftp_password.text() or saved[site_upload.KEY_FTP_PASSWORD])
            self.ftp_dir.setText(self.ftp_dir.text() or saved[site_upload.KEY_FTP_DIR]
                                 or self._folder_from_url())
        if page == self.CHECK:
            self._start_check()

    def _folder_from_url(self) -> str:
        parts = self.url_input.text().strip().split("/")
        return parts[-2] if len(parts) >= 5 and parts[-1].lower().endswith(".php") else ""

    def _back(self) -> None:
        self._go(max(self.INTRO, self.stack.currentIndex() - 1))

    def _next(self) -> None:
        page = self.stack.currentIndex()
        if page == self.ACCESS:
            problem = url_problem(self.url_input.text()) or token_problem(self.token_input.text())
            if problem:
                self.error.setText(problem)
                return
        if page == self.CHECK:
            self._finish()
            return
        self._go(page + 1)

    def _start_upload(self) -> None:
        args = (self.ftp_host.text(), self.ftp_user.text().strip(), self.ftp_password.text(), self.ftp_dir.text())
        for key, value in ((site_upload.KEY_FTP_HOST, args[0].strip()), (site_upload.KEY_FTP_USER, args[1]),
                           (site_upload.KEY_FTP_PASSWORD, args[2]), (site_upload.KEY_FTP_DIR, args[3].strip())):
            self.settings.setValue(key, value)
        self.ftp_btn.setEnabled(False)
        self.ftp_status.setText("Wird hochgeladen …")

        def work():
            try:
                self.upload_done.emit(True, site_upload.upload(*args))
            except site_upload.UploadError as exc:
                self.upload_done.emit(False, str(exc))
            except Exception as exc:
                self.upload_done.emit(False, f"Unerwarteter Fehler: {exc}")

        threading.Thread(target=work, daemon=True).start()

    def _upload_finished(self, ok: bool, message: str) -> None:
        self.ftp_btn.setEnabled(True)
        self.ftp_status.setText(("✓ " if ok else "✗ ") + message)

    def _start_check(self) -> None:
        self.check_label.setText("Prüfe …")
        self.next_btn.setEnabled(False)
        url, token = self.url_input.text().strip(), self.token_input.text().strip()

        def work():
            try:
                self.check_done.emit(site_setup.run(url, token))
            except Exception as exc:
                self.check_done.emit([("Prüfung", False, f"Unerwarteter Fehler: {exc}")])

        threading.Thread(target=work, daemon=True).start()

    def _show_check(self, results: list) -> None:
        self.check_label.setText("\n".join(f"{'✓' if ok else '✗'} {label}" + ("" if ok else f" – {hint}")
                                           for label, ok, hint in results))
        everything = bool(results) and all(ok for _label, ok, _hint in results)
        self.next_btn.setEnabled(True)
        self.next_btn.setText("Fertig" if everything else "Trotzdem speichern")
        self.error.setText("" if everything else "Bitte die markierten Punkte beheben (Zurück) – oder später in "
                                                 "Einstellungen → Remote nachholen.")

    def _finish(self) -> None:
        s = self.settings
        s.setValue(KEY_SITE_URL, self.url_input.text().strip())
        s.setValue(KEY_SITE_TOKEN, self.token_input.text().strip())
        if self.name_input.text().strip():
            s.setValue(KEY_DEVICE_NAME, self.name_input.text().strip())
        s.setValue(KEY_SITE_ENABLED, True)
        s.setValue(KEY_SETUP_DONE, True)
        s.sync()
        self.accept()

    def reject(self) -> None:
        self.settings.setValue(KEY_SETUP_DONE, True)          # beim nächsten Start nicht noch einmal fragen
        self.settings.sync()
        super().reject()
