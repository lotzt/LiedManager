"""Gemeinsame Bausteine der Website-Steuerung (``services/remote_relay.py`` und ``ui/web_remote_ui.py``)."""

from services import file_types

UPLOAD_EXTENSIONS = file_types.upload_extensions()      # Bilder (auch HEIC), PDF, PowerPoint/Keynote, Musik, Videos
# beim Hochladen vom Handy erlaubt; der Name kann „@JJJJ-MM-TT@“ vorangestellt haben: dann ist es für diesen Termin vorgemerkt


class RemoteError(Exception):
    """Fehler mit Meldung und HTTP-Status für die Weboberfläche."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status
