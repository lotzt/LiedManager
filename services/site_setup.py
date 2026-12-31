"""Einrichtungsassistent: prüft Schritt für Schritt, ob die eigene Website bereit ist (Datei da, Zugangsdaten, Token)."""
import urllib.error
import urllib.request

from services.remote_relay import RemoteApi
from services.server_sync import SyncError, url_problem

CHECK_TIMEOUT = 15


def fetch_check_page(url: str, context=None) -> str:
    """Text der Prüfseite ``remote.php?check``; wirft ``SyncError`` mit verständlicher Meldung."""
    target = url.strip() + ("&" if "?" in url else "?") + "check"
    request = urllib.request.Request(target, headers={"User-Agent": "LiedManager-Setup"})
    try:
        with urllib.request.urlopen(request, timeout=CHECK_TIMEOUT, context=context) as response:
            return response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise SyncError("Unter dieser Adresse liegt keine remote.php (404). Ordner und Dateiname prüfen oder "
                            "remote.php hochladen.", 404) from exc
        raise SyncError(f"Der Server antwortet mit Fehler {exc.code}.", exc.code) from exc
    except (urllib.error.URLError, OSError) as exc:
        raise SyncError(f"Server nicht erreichbar ({getattr(exc, 'reason', exc)}).") from exc


def evaluate_check_page(text: str) -> list:
    """Wertet die Prüfseite aus: Liste von (Bezeichnung, in Ordnung, Hinweis)."""
    results = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(("LiedManager", "–")) or ":" not in line:
            continue
        label, _, value = line.partition(":")
        value = value.strip()
        if value.startswith(("OK", "NEIN", "FEHLER", "zu alt")):
            results.append((label.strip(), value.startswith("OK"), value))
    return results


def run(url: str, token: str) -> list:
    """Alle Prüfungen nacheinander. Liste von (Bezeichnung, in Ordnung, Hinweis); bricht beim ersten harten Fehler ab."""
    problem = url_problem(url)
    if problem:
        return [("Adresse", False, problem)]
    api = RemoteApi(url, token, CHECK_TIMEOUT)
    try:
        page = fetch_check_page(url, getattr(api, "_context", None))
    except SyncError as exc:
        return [("remote.php erreichbar", False, str(exc))]
    results = [("remote.php erreichbar", True, "OK")] + evaluate_check_page(page)
    if not all(ok for _label, ok, _hint in results):
        return results
    if not token.strip():
        return results + [("Token", False, "Token eintragen (steht in liedmanager-zugang.php).")]
    try:
        api.call("songs_hash")
        results.append(("Token stimmt", True, "OK"))
    except SyncError as exc:
        results.append(("Token stimmt", False, str(exc)))
    return results
