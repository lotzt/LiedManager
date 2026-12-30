"""Reiter „Remote“: LiedManager per Handy über die eigene Website bedienen."""

import threading

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QLineEdit

from services import site_access, site_upload
from ui import theme as t
from ui.sync_ui import STATUS_OFF
from ui.web_remote_ui import KEY_DEVICE_NAME, KEY_SITE_ENABLED, KEY_SITE_TOKEN, KEY_SITE_URL


class RemoteTab:
    """Teil von ``SettingsDialog`` (Mixin): baut die Karten dieses Reiters und reagiert auf seine Felder."""

    def create_remote_tab(self):
        """Reiter „Remote“: LiedManager per Handy über die eigene Website bedienen."""
        self.site_checkbox = self._checkbox("Remote-Steuerung einschalten")
        self.site_checkbox.setToolTip("Bedienung per Handy über die Website")
        self.site_url_input = self._line_edit("https://deine-domain.de/steuerung/remote.php")
        self.site_url_input.setToolTip("Adresse von remote.php")
        self.site_token_input = self._line_edit("Token (steht in liedmanager-zugang.php)")
        self.site_token_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.site_token_input.setToolTip("Gemeinsames Token aus liedmanager-zugang.php –\n"
                                         "gilt für Remote-Steuerung, Abgleich (sync.php) und Aufnahmen")
        self.device_name_input = self._line_edit("z. B. Kirche, Büro, Laptop")
        self.device_name_input.setToolTip("Name dieses Computers in der Fernsteuerung")
        self.device_name_input.editingFinished.connect(self._save_device_name)
        self.site_checkbox.toggled.connect(self._site_toggled)
        self.site_url_input.editingFinished.connect(self._save_site_fields)
        self.site_url_input.textChanged.connect(self._update_url_hints)
        self.site_token_input.editingFinished.connect(self._save_site_fields)
        self.site_status_label = QLabel(STATUS_OFF)
        self.site_status_label.setWordWrap(True)
        self.site_status_label.setStyleSheet(t.hint_style())
        self.site_status_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.ftp_host_input = self._line_edit("ftp.deine-domain.de")
        self.ftp_host_input.setToolTip("FTP-Server (verschlüsselt, „FTP über TLS“). Bei All-Inkl: dieselben Daten wie in FileZilla.")
        self.ftp_user_input = self._line_edit("FTP-Benutzer")
        self.ftp_password_input = self._line_edit("FTP-Passwort")
        self.ftp_password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.ftp_password_input.setToolTip("Wird im Schlüsselbund des Computers gespeichert")
        self.ftp_dir_input = self._line_edit("steuerung")
        self.ftp_dir_input.setToolTip("Ordner auf dem Server, in dem remote.php liegt (wird bei Bedarf angelegt)")
        for edit in (self.ftp_host_input, self.ftp_user_input, self.ftp_password_input, self.ftp_dir_input):
            edit.editingFinished.connect(self._save_ftp_fields)
        self.ftp_button = self._outline_button("remote.php jetzt hochladen")
        self.ftp_button.clicked.connect(self._start_upload)
        self.ftp_status_label = QLabel("")
        self.ftp_status_label.setWordWrap(True)
        self.ftp_status_label.setStyleSheet(t.hint_style())
        self.site_upload_done.connect(self._upload_finished)
        self.wizard_btn = self._outline_button("Einrichtungsassistent …")
        self.wizard_btn.setToolTip("Führt Schritt für Schritt durch Adresse, Token, Hochladen und Prüfung")
        self.wizard_btn.clicked.connect(self._open_wizard)
        return {
            "update": self._card(self._two_fields(self._field("FTP-Server", self.ftp_host_input),
                                                  self._field("Ordner auf dem Server", self.ftp_dir_input),
                                                  self._field("FTP-Benutzer", self.ftp_user_input),
                                                  self._field("FTP-Passwort", self.ftp_password_input)),
                                 self.ftp_button, self.ftp_status_label,
                                 title="Website aktualisieren",
                                 info="Lädt die zu diesem Programm passende remote.php auf deine Website – "
                                      "statt sie von Hand per FileZilla hochzuladen. Deine Zugangsdaten "
                                      "(liedmanager-zugang.php) bleiben unberührt."),
            "remote": self._card(self.site_checkbox,
                                 self._two_fields(self._field("Adresse der Website", self.site_url_input),
                                                  self._field("Token", self.site_token_input),
                                                  self._field("Name dieses Computers", self.device_name_input)),
                                 self.site_status_label, self.wizard_btn,
                                 title="Remote-Steuerung",
                                 info="Bedienung per Handy. LiedManager muss laufen; die PIN steht in remote.php."),
        }

    def _open_wizard(self) -> None:
        main = self.parent()
        if main is not None and hasattr(main, "open_setup_wizard"):
            self.accept()                          # Einstellungen schließen (speichert), der Assistent öffnet danach
            main.open_setup_wizard()

    def load_ftp_fields(self) -> None:
        values = site_upload.saved()
        self.ftp_host_input.setText(values[site_upload.KEY_FTP_HOST])
        self.ftp_user_input.setText(values[site_upload.KEY_FTP_USER])
        self.ftp_password_input.setText(values[site_upload.KEY_FTP_PASSWORD])
        self.ftp_dir_input.setText(values[site_upload.KEY_FTP_DIR])

    def _save_ftp_fields(self) -> None:
        s = self.settings
        s.setValue(site_upload.KEY_FTP_HOST, self.ftp_host_input.text().strip())
        s.setValue(site_upload.KEY_FTP_USER, self.ftp_user_input.text().strip())
        s.setValue(site_upload.KEY_FTP_PASSWORD, self.ftp_password_input.text())
        s.setValue(site_upload.KEY_FTP_DIR, self.ftp_dir_input.text().strip())
        s.sync()

    def _start_upload(self) -> None:
        self._save_ftp_fields()
        args = (self.ftp_host_input.text(), self.ftp_user_input.text().strip(),
                self.ftp_password_input.text(), self.ftp_dir_input.text())
        self.ftp_button.setEnabled(False)
        self.ftp_status_label.setText("Wird hochgeladen …")

        def work():
            try:
                self.site_upload_done.emit(True, site_upload.upload(*args))
            except site_upload.UploadError as exc:
                self.site_upload_done.emit(False, str(exc))
            except Exception as exc:                      # nie still hängen bleiben
                self.site_upload_done.emit(False, f"Unerwarteter Fehler: {exc}")

        threading.Thread(target=work, daemon=True).start()

    def _upload_finished(self, ok: bool, message: str) -> None:
        self.ftp_button.setEnabled(True)
        self.ftp_status_label.setText(("✓ " if ok else "✗ ") + message)

    def set_site_status(self, text: str) -> None:
        self.site_status_label.setText(text)

    def _save_device_name(self):
        self.settings.setValue(KEY_DEVICE_NAME, self.device_name_input.text().strip())
        self.settings.sync()
        remote = getattr(self.parent(), "remote", None)
        if remote is not None and remote.site_enabled():
            remote.configure()                 # unter dem neuen Namen neu verbinden

    def _save_site_fields(self):
        s = self.settings
        changed = self.site_token_input.text().strip() != site_access.token()
        s.setValue(KEY_SITE_URL, self.site_url_input.text().strip())
        s.setValue(KEY_SITE_TOKEN, self.site_token_input.text().strip())
        s.sync()
        sync = getattr(self.parent(), "sync", None)
        if changed and sync is not None:
            sync.configure()                   # gemeinsames Token: auch der Abgleich nimmt das neue

    def _update_url_hints(self, *_args):
        """Ist nur eine der beiden Adressen eingetragen, zeigt das leere Feld einen passenden Vorschlag."""
        site, sync = self.site_url_input.text().strip(), self.sync_url_input.text().strip()
        suggestion = site_access.sibling_url(site, "sync", "sync.php") if site else ""
        self.sync_url_input.setPlaceholderText(suggestion or "https://deine-domain.de/sync/sync.php")
        suggestion = site_access.sibling_url(sync, "steuerung", "remote.php") if sync else ""
        self.site_url_input.setPlaceholderText(suggestion or "https://deine-domain.de/steuerung/remote.php")

    def _site_toggled(self, on: bool):
        """Remote sofort ein- oder ausschalten: beim Ausschalten wird die Verbindung getrennt und die Anzeige geleert."""
        self._save_site_fields()
        self.settings.setValue(KEY_SITE_ENABLED, on)
        self.settings.sync()
        remote = getattr(self.parent(), "remote", None)
        if remote is not None:
            remote.configure()
            self.site_status_label.setText(remote.site_status)
