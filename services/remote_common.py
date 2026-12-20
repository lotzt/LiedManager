"""Gemeinsame Bausteine der Website-Steuerung (``services/remote_relay.py`` und ``ui/web_remote_ui.py``)."""

UPLOAD_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".pdf",                 # Bilder
                     ".pptx", ".ppt", ".odp",                                           # PowerPoint
                     ".mp3", ".m4a", ".aac", ".wav", ".ogg", ".opus", ".flac",          # Musik
                     ".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi")                   # Videos
# beim Hochladen vom Handy erlaubt; der Name kann „@JJJJ-MM-TT@“ vorangestellt haben: dann ist es für diesen Termin vorgemerkt


class RemoteError(Exception):
    """Fehler mit Meldung und HTTP-Status für die Weboberfläche."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status
