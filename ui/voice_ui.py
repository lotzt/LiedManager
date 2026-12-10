"""Sprachsteuerung im Hauptfenster: erkannte Sätze in Aktionen umsetzen und aus Korrekturen lernen."""
import logging
import re
import time

from PyQt6.QtCore import QObject, QTimer

from services import voice, voice_commands as vc
from services.settings import app_settings
from services.voice_learning import VoiceLearning

log = logging.getLogger(__name__)

ACCEPT_AFTER_S = 30          # bleibt das Lied so lange unverändert gewählt, gilt es als richtig erkannt
CORRECTION_WITHIN_S = 45     # wählt jemand in dieser Zeit ein anderes Lied, war die Erkennung falsch


class VoiceController(QObject):
    """Verbindet ``VoiceListener`` mit dem Hauptfenster. Ein- und ausgeschaltet wird in den Einstellungen; bei Aufnahme
    und Liedwiedergabe wird automatisch pausiert (Mikrofon und Lautsprecher bleiben frei)."""

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.listener = voice.VoiceListener(self)
        self.listener.heard.connect(self._on_heard)
        self.listener.error.connect(self._on_error)
        self.learning = VoiceLearning()
        self._voice_loading = False
        self._pending = None                      # zuletzt per Sprache gewähltes Lied: Satz, Suchtext, Nummer, Zeit, frühere Versuche
        self._accept_timer = QTimer(self)
        self._accept_timer.setSingleShot(True)
        self._accept_timer.timeout.connect(self._accept_pending)
        window.recorder.state_changed.connect(lambda _state: self._sync_pause())
        window.playback.playing_changed.connect(lambda _playing: self._sync_pause())

    # --- Zustand ---------------------------------------------------------------------------------------------------
    def enabled(self) -> bool:
        return bool(app_settings().value(voice.KEY_ENABLED, False, type=bool))

    def configure(self) -> None:
        """Nach dem Start und nach den Einstellungen: Zuhören passend zur Einstellung ein- oder ausschalten."""
        self.listener.stop()
        if self.enabled() and self.listener.start():
            self._sync_pause()

    def shutdown(self) -> None:
        self.listener.shutdown()

    def _busy(self) -> bool:
        window = self.window
        return window.recorder.state != "idle" or bool(getattr(window.playback, "is_playing", False))

    def _sync_pause(self) -> None:
        if not self.listener.active:
            return
        (self.listener.pause if self._busy() else self.listener.resume)()

    def _on_error(self, text: str) -> None:
        if not self.listener.active:
            s = app_settings()
            s.setValue(voice.KEY_ENABLED, False)
            s.sync()
        self.window._show_error("Sprachsteuerung", text)

    # --- Befehle ---------------------------------------------------------------------------------------------------
    def _on_heard(self, text: str) -> None:
        command = vc.parse(text, voice.keywords())
        log.info("Sprachsteuerung: „%s“ → %s", text, command)
        if command is None:
            return
        phrase = vc.normalize_phrase(text)
        if command.kind == vc.SONG:
            learned = self.learning.lookup(phrase)
            if learned:
                log.info("Sprachsteuerung: gelernt: „%s“ → %s (statt %s)", phrase, learned, command.text)
                command = vc.Command(vc.SONG, learned)
        try:
            self._run(command, phrase)
        except Exception:
            log.warning("Sprachsteuerung: Befehl %s fehlgeschlagen", command, exc_info=True)

    def _run(self, command: vc.Command, phrase: str) -> None:
        window = self.window
        if command.kind == vc.SONG:
            retries = self._retries_of_previous()
            text, book, choices = self._resolve_book(command.text, command.prefix)
            self._voice_loading = True
            try:
                if choices:                                                  # Liederbuch unbekannt: zur Auswahl anzeigen
                    window._show_song_list(choices)
                else:
                    window.search_input.setText(text)
                    window._execute_search(text)
                    if window.results_list.isVisible() and window._results:     # mehrere Treffer: bester zuerst
                        window._hide_search_list()
                        window._load_song(window._results[0])
            finally:
                self._voice_loading = False
            song = window.current_song_summary
            number = "" if choices else (str(song.nummer) if song is not None else None)
            if number is not None:
                self._pending = {"phrase": phrase, "text": command.text if choices else text, "number": number, "when": time.time(),
                                 "retries": retries, "book": book}
                self._accept_timer.start(ACCEPT_AFTER_S * 1000)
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

    def _resolve_book(self, text: str, default_prefix: str = ""):
        """„30 aus dem schwarzen“: Wörter hinter der Nummer sind das Liederbuch. Gelerntes Präfix → ``(suchtext, buch, None)``;
        unbekanntes Buch → alle Lieder mit dieser Nummer zur Auswahl ``(text, buch, lieder)``; sonst unverändert."""
        match = re.match(r"^(\d+)\s+(\D.*)$", text)
        if not match:
            return text, "", None
        number, book = int(match.group(1)), match.group(2).strip()
        prefix = self.learning.book_prefix(book)                 # Gelerntes zuerst, dann die festen Liederbücher
        if prefix is None:
            prefix = vc.book_prefix(book)
        if prefix is not None:
            return f"{prefix}{number}", book, None
        found, seen = [], set()
        for summary in self.window.db.all_songs():
            key = str(summary.nummer).lower().replace(" ", "")
            parts = re.fullmatch(r"([a-z]*)0*(\d+)", key)
            if parts and int(parts.group(2)) == number:
                for song in self.window.db.search_songs(f"{parts.group(1)}{number}"):
                    if song.rowid not in seen:
                        seen.add(song.rowid)
                        found.append(song)
        if len(found) == 1:
            return f"{self._prefix_of(found[0])}{number}", book, None
        if not found:                                            # kein Lied mit dieser Nummer: Standard-Präfix des Stichworts
            return f"{default_prefix}{number}", book, None
        return text, book, found

    @staticmethod
    def _prefix_of(song) -> str:
        match = re.match(r"[a-z]*", str(song.nummer).lower().replace(" ", ""))
        return match.group(0) if match else ""

    def _learn_book_of(self, pending: dict, song) -> None:
        book = pending.get("book")
        if book and song is not None:
            self.learning.learn_book(book, self._prefix_of(song))

    # --- Lernen ----------------------------------------------------------------------------------------------------
    def on_song_loaded(self, song) -> None:
        """Vom Hauptfenster bei jedem geladenen Lied. Per Hand gewählt kurz nach einem Sprachbefehl = Korrektur."""
        if self._voice_loading or self._pending is None:
            return
        pending = self._pending
        if str(song.nummer) == pending["number"]:
            return                                            # dasselbe Lied noch einmal geladen (z. B. von der Suchzeile)
        self._pending = None
        self._accept_timer.stop()
        if time.time() - pending["when"] <= CORRECTION_WITHIN_S:
            self._learn_book_of(pending, song)
            self.learning.rejected(pending["phrase"], pending["text"], str(song.nummer))
            for phrase, text, _number in pending["retries"]:          # auch die früheren Versuche meinten dieses Lied
                self.learning.rejected(phrase, text, str(song.nummer))
            log.info("Sprachsteuerung: Korrektur gelernt: „%s“ → %s", pending["phrase"], song.nummer)

    def on_presented(self) -> None:
        """Vom Hauptfenster, wenn ein Lied auf den Beamer kommt: das gewählte Lied war richtig."""
        self._accept_pending()

    def _accept_pending(self) -> None:
        self._resolve_pending()

    def _retries_of_previous(self) -> list:
        """Neuer Sprachbefehl kurz nach dem letzten, ohne dass das Lied gezeigt wurde = Wiederholung, der erste war falsch
        verstanden. Der alte Satz wird erst zugeordnet, wenn das neue Lied übernommen wird."""
        pending = self._pending
        if pending is None:
            return []
        self._pending = None
        self._accept_timer.stop()
        if time.time() - pending["when"] <= CORRECTION_WITHIN_S:
            return pending["retries"] + [(pending["phrase"], pending["text"], pending["number"])]
        current = self.window.current_song_summary                    # lange stehen gelassen: war richtig
        if current is not None and str(current.nummer) == pending["number"]:
            self.learning.accepted(pending["phrase"], pending["text"])
        return []

    def _resolve_pending(self) -> None:
        """Das gewählte Lied wurde übernommen (Beamer oder 30 s unverändert): war richtig."""
        pending = self._pending
        if pending is None:
            return
        self._pending = None
        self._accept_timer.stop()
        current = self.window.current_song_summary
        if current is None or str(current.nummer) != pending["number"]:
            return
        self.learning.accepted(pending["phrase"], pending["text"])
        self._learn_book_of(pending, current)
        for phrase, text, number in pending["retries"]:               # frühere Versuche meinten dieses Lied
            if number != pending["number"]:
                self.learning.rejected(phrase, text, pending["number"])
        log.info("Sprachsteuerung: bestätigt: „%s“ → %s", pending["phrase"], pending["text"])
