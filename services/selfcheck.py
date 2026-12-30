"""Selbstprüfung nach dem Start: sammelt, was nicht stimmt, als kurze Sätze (leer = alles in Ordnung).

Die Funktion ist rein (bekommt nur Werte) und lässt sich deshalb ohne Oberfläche testen; ``MainWindow`` sammelt die
Werte und zeigt das Ergebnis einmal nach dem Start.
"""


def problems(*, db_available: bool, camera_states: list, camera_names: list, atem_enabled: bool, atem_ip: str,
             atem_module: bool, site_enabled: bool, site_status: str, site_url: str, site_token: bool) -> list:
    found = []
    if not db_available:
        found.append("Die Liederdatenbank wurde nicht gefunden (Einstellungen → Lieder → Datenbank).")
    for number, (state, name) in enumerate(zip(camera_states, camera_names), start=1):
        if name and name != "Keine Kamera" and state == "missing":
            found.append(f"Kamera {number} („{name}“) ist nicht angeschlossen oder wird nicht erkannt.")
    if atem_enabled:
        if not atem_module:
            found.append("Videomischer eingeschaltet, aber das ATEM-Modul fehlt in diesem Programm.")
        elif not atem_ip.strip():
            found.append("Videomischer eingeschaltet, aber keine IP-Adresse eingetragen.")
    if site_enabled:
        if not site_url.strip() or not site_token:
            found.append("Remote-Steuerung eingeschaltet, aber Adresse oder Token fehlt (Einstellungen → Remote).")
        elif site_status.startswith(("Keine Verbindung", "Nicht gestartet")):
            found.append(f"Website nicht erreichbar: {site_status}")
    return found
