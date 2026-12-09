"""Sprachsteuerung im Hauptfenster: Mikrofon-Knopf, erkannte Sätze in Aktionen umsetzen."""
import logging

from PyQt6.QtCore import QObject, QTimer

from services import voice, voice_commands as vc
from services.settings import app_settings
from ui import theme as t
from ui import widgets as w

log = logging.getLogger(__name__)


class VoiceController(QObject):
    """Verbindet ``VoiceListener`` mit dem Hauptfenster. Der Knopf schaltet das Zuhören ein/aus; währenddessen wird bei
    Aufnahme und Liedwiedergabe automatisch pausiert (Mikrofon und Lautsprecher bleiben frei)."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.listener = voice.VoiceListener(self)
        self.listener.heard.connect(self._on_heard)
        self.listener.status.connect(self._on_status)
        self.listener.error.connect(self._on_error)
        self._status = "Aus"
        self._error = ""
        self.button = w.icon_button(w.ICON_MIC, t.TEXT_MUTED, 20, "", style=t.round_button_style())
        self.button.clicked.connect(self.toggle)
        window.recorder.state_changed.connect(lambda _state: self._sync_pause())
        window.playback.playing_changed.connect(lambda _playing: self._sync_pause())
        self._refresh_button()

    # --- Zustand ---------------------------------------------------------------------------------------------------
    def enabled(self) -> bool:
        return bool(app_settings().value(voice.KEY_ENABLED, False, type=bool))

    def configure(self) -> None:
        """Nach dem Start und nach den Einstellungen: Zuhören passend zur Einstellung ein- oder ausschalten."""
        self._error = ""
        self.listener.stop()
        if self.enabled():
            if self.listener.start():
                self._sync_pause()
            else:
                self._set_enabled(False)
        self._refresh_button()

    def toggle(self) -> None:
        self._set_enabled(not self.enabled())
        self.configure()

    def shutdown(self) -> None:
        self.listener.shutdown()

    def _set_enabled(self, on: bool) -> None:
        s = app_settings()
        s.setValue(voice.KEY_ENABLED, on)
        s.sync()

    def _busy(self) -> bool:
        window = self.window
        return window.recorder.state != "idle" or bool(getattr(window.playback, "is_playing", False))

    def _sync_pause(self) -> None:
        if not self.listener.active:
            return
        (self.listener.pause if self._busy() else self.listener.resume)()

    def _on_status(self, text: str) -> None:
        self._status = text
        self._refresh_button()

    def _on_error(self, text: str) -> None:
        self._error = text
        self._status = "Fehler"
        if not self.listener.active:
            self._set_enabled(False)
        self._refresh_button()
        self.window._show_error("Sprachsteuerung", text)

    def _refresh_button(self) -> None:
        on = self.enabled() and self.listener.active
        color = t.ACCENT if on else t.TEXT_MUTED
        self.button.setIcon(w.themed_icon(w.ICON_MIC, color, 20))
        keyword = voice.keyword()
        if on:
            tip = f"Sprachsteuerung: {self._status}\nSag „{keyword}, Lied 512“. Klick = ausschalten"
        else:
            tip = "Sprachsteuerung: aus. Klick = einschalten"
        self.button.setToolTip(tip)

    # --- Befehle ---------------------------------------------------------------------------------------------------
    def _on_heard(self, text: str) -> None:
        command = vc.parse(text, voice.keyword())
        log.info("Sprachsteuerung: „%s“ → %s", text, command)
        if command is None:
            return
        try:
            self._run(command)
        except Exception:
            log.warning("Sprachsteuerung: Befehl %s fehlgeschlagen", command, exc_info=True)
            return
        self._status = f"Verstanden: {text.strip()}"
        self._refresh_button()
        QTimer.singleShot(4000, self._reset_status)

    def _reset_status(self) -> None:
        if self.listener.active and self._status.startswith("Verstanden"):
            self._status = "Hört zu …"
            self._refresh_button()

    def _run(self, command: vc.Command) -> None:
        window = self.window
        if command.kind == vc.SONG:
            window.search_input.setText(command.text)
            window._execute_search(command.text)
            if window.results_list.isVisible() and window._results:     # mehrere Treffer: bester zuerst
                window._hide_search_list()
                window._load_song(window._results[0])
        elif command.kind == vc.SHOW:
            if window.current_song_full:
                window.open_presentation()
        elif command.kind == vc.CLOSE:
            gallery = window.gallery_window
            if gallery is not None and gallery.isVisible():
                window.close_gallery()
            window.close_beamer_windows()
        elif command.kind in (vc.NEXT, vc.PREV):
            gallery = window.gallery_window
            if gallery is not None and gallery.isVisible():
                gallery.step(1 if command.kind == vc.NEXT else -1)
