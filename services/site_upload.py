"""``remote.php`` per FTP auf die eigene Website laden (Einstellungen → Remote → „Website aktualisieren“).

``remote.php`` enthält keine Zugangsdaten (die stehen in ``liedmanager-zugang.php``), darf also einfach überschrieben
werden. Verbunden wird verschlüsselt (FTP über TLS, „FTPS“); die Datei kommt erst unter einem Hilfsnamen an und
ersetzt die alte erst, wenn sie vollständig ist – ein abgebrochener Upload zerstört die laufende Seite nicht.
"""
import ftplib
import socket
import sys
from pathlib import Path

from services.settings import app_settings

KEY_FTP_HOST = "site_ftp_host"
KEY_FTP_USER = "site_ftp_user"
KEY_FTP_PASSWORD = "site_ftp_password"          # liegt im Schlüsselbund (siehe settings.SECRET_KEYS)
KEY_FTP_DIR = "site_ftp_dir"

FILENAME = "remote.php"
TEMP_NAME = "remote.php.neu"


class UploadError(Exception):
    """Fehlermeldung in Klartext für die Anzeige."""


def bundled_remote_php() -> Path:
    """Die ``remote.php`` dieser Programmversion (im gebauten Programm unter ``server/``)."""
    base = Path(getattr(sys, "_MEIPASS", "")) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
    return base / "server" / FILENAME


def split_host(value: str) -> tuple:
    """``ftp.beispiel.de`` oder ``ftp.beispiel.de:2121`` -> (Host, Port). Ein vorangestelltes ``ftp://`` wird ignoriert."""
    text = (value or "").strip()
    for prefix in ("ftps://", "ftp://"):
        if text.lower().startswith(prefix):
            text = text[len(prefix):]
    text = text.split("/", 1)[0]
    host, _, port = text.partition(":")
    try:
        number = int(port) if port else 21
    except ValueError:
        raise UploadError("Der Port der FTP-Adresse ist keine Zahl.") from None
    return host.strip(), number


def clean_folder(value: str) -> list:
    """``/steuerung/`` -> ``['steuerung']``; leer = Hauptordner des FTP-Zugangs."""
    return [part for part in (value or "").replace("\\", "/").split("/") if part and part != "."]


def upload(host: str, user: str, password: str, folder: str, local: Path = None) -> str:
    """Lädt ``remote.php`` hoch. Gibt eine Erfolgsmeldung zurück, sonst ``UploadError``."""
    local = Path(local) if local is not None else bundled_remote_php()
    host, port = split_host(host)
    if not host or not user or not password:
        raise UploadError("FTP-Server, Benutzer und Passwort eintragen.")
    if not local.is_file():
        raise UploadError("In diesem Programm steckt keine remote.php (nur im gebauten Programm vorhanden).")
    data_size = local.stat().st_size
    ftp = ftplib.FTP_TLS(timeout=30)
    try:
        try:
            ftp.connect(host, port)
            ftp.login(user, password)
            ftp.prot_p()                                   # auch die Datenverbindung verschlüsseln
        except ftplib.error_perm as exc:
            raise UploadError(f"Anmeldung abgelehnt (Benutzer oder Passwort falsch?): {exc}") from None
        except (socket.timeout, TimeoutError):
            raise UploadError("Der FTP-Server antwortet nicht (Adresse und Port prüfen).") from None
        except (OSError, ftplib.Error) as exc:
            raise UploadError(f"Verbindung nicht möglich (der Server muss FTPS/„FTP über TLS“ anbieten): {exc}") from None
        for part in clean_folder(folder):
            try:
                ftp.cwd(part)
            except ftplib.error_perm:
                try:
                    ftp.mkd(part)
                    ftp.cwd(part)
                except ftplib.error_perm as exc:
                    raise UploadError(f"Ordner „{part}“ nicht vorhanden und nicht anlegbar: {exc}") from None
        try:
            with local.open("rb") as handle:
                ftp.storbinary(f"STOR {TEMP_NAME}", handle)
            if ftp.size(TEMP_NAME) not in (None, data_size):
                raise UploadError("Die Datei kam unvollständig an – bitte noch einmal versuchen.")
            try:
                ftp.delete(FILENAME)
            except ftplib.error_perm:
                pass                                       # gab es noch nicht
            ftp.rename(TEMP_NAME, FILENAME)
        except UploadError:
            raise
        except (OSError, ftplib.Error) as exc:
            raise UploadError(f"Hochladen fehlgeschlagen: {exc}") from None
        return f"remote.php hochgeladen ({data_size // 1024} KB)."
    finally:
        try:
            ftp.quit()
        except Exception:
            ftp.close()


def saved() -> dict:
    """Gespeicherte Zugangsdaten für den Upload."""
    s = app_settings()
    return {key: str(s.value(key, "", type=str) or "") for key in (KEY_FTP_HOST, KEY_FTP_USER, KEY_FTP_PASSWORD, KEY_FTP_DIR)}
