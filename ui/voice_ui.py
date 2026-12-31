"""Sprachsteuerung im Hauptfenster: erkannte Sätze in Aktionen umsetzen und aus Korrekturen lernen."""
import logging
import re
import time

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from services import voice, voice_commands as vc, voice_rules, voice_score as vs
from services.settings import app_settings
from services.voice_learning import VoiceLearning

log = logging.getLogger(__name__)

ACCEPT_AFTER_S = 30          # bleibt das Lied so lange unverändert gewählt, gilt es als richtig erkannt
CORRECTION_WITHIN_S = 45     # wählt jemand in dieser Zeit ein anderes Lied, war die Erkennung falsch


class VoiceController(QObject):
    """Verbindet ``VoiceListener`` mit dem Hauptfenster. Ein- und ausgeschaltet wird in den Einstellungen; bei Aufnahme
    und Liedwiedergabe wird automatisch pausiert (Mikrofon und Lautsprecher bleiben frei)."""

    heard_line = pyqtSignal(str, str)         # (gehörter Satz, Ergebnis) – für die Ausgabe der kompakten Ansicht

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.listener = voice.VoiceListener(self)
        self.listener.heard.connect(self._on_heard)
        self.listener.error.connect(self._on_error)
        self.learning = VoiceLearning()
        self.rules = voice_rules.load()
        self.test_window = None
        self._voice_loading = False
        self._pending = None                      # zuletzt per Sprache gewähltes Lied: Satz, Suchtext, Nummer, Zeit, frühere Versuche
        self._accept_timer = QTimer(self)
        self._accept_timer.setSingleShot(True)
        self._accept_timer.timeout.connect(self._accept_pending)
        window.recorder.state_changed.connect(lambda _state: self._sync_pause())
        window.playback.playing_changed.connect(lambda _playing: self._sync_pause())

    # --- Zustand ---------------------------------------------------------------------------------------------------
    def preselect(self):
        """Vorwahl: Präfix, das gilt, wenn im Satz kein Buch und kein Buchstabe genannt wird; ``None`` = aus."""
        value = str(app_settings().value(voice.KEY_PRESELECT, "", type=str))
        return value[2:] if value.startswith("p:") else None

    def set_preselect(self, prefix) -> None:
        app_settings().setValue(voice.KEY_PRESELECT, "" if prefix is None else f"p:{prefix}")

    @staticmethod
    def summary(ev) -> str:
        """Kurzes Ergebnis zu einem ausgewerteten Satz für die Anzeige."""
        if ev is None:
            return "kein Befehl"
        command = ev.command
        if command.kind != vc.SONG:
            return {vc.SHOW: "Lied zeigen", vc.CLOSE: "schließen", vc.NEXT: "weiter", vc.PREV: "zurück"}.get(command.kind, "")
        ranking = ev.ranking
        if ranking is None or not ranking.candidates:
            return f"suche „{command.text}“"
        best = ranking.candidates[0].song
        if ranking.decision == vs.LOAD:
            return f"→ Lied {best.nummer}"
        return "Auswahl: " + ", ".join(str(c.song.nummer) for c in ranking.candidates[:5])

    def enabled(self) -> bool:
        return bool(app_settings().value(voice.KEY_ENABLED, False, type=bool))

    def configure(self) -> None:
        """Nach dem Start und nach den Einstellungen: Zuhören passend zur Einstellung ein- oder ausschalten."""
        self.reload_rules()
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
    def reload_rules(self) -> None:
        self.rules = voice_rules.load()
        for warning in self.rules.warnings:
            log.warning("Sprachsteuerung: Regeln: %s", warning)

    def db_prefixes(self) -> set:
        return {parts[0] for song in self.window.db.all_songs() if (parts := vs.split_number(song.nummer))}

    def open_test_window(self) -> None:
        from ui.voice_test import VoiceTestWindow
        if self.test_window is None:
            self.test_window = VoiceTestWindow(self)
        self.reload_rules()
        self.test_window.show()
        self.test_window.raise_()

    def evaluate(self, text: str):
        """Satz auswerten, ohne etwas zu schalten. ``None``, wenn kein Befehl erkannt wurde."""
        command = vc.parse(text, voice.keywords())
        if command is None:
            return None
        phrase = vc.normalize_phrase(text)
        ev = vs.Evaluation(text, phrase, command)
        if command.kind == vc.SONG:
            ev.signals = vs.analyze(command, self.rules, self.learning, phrase)
            sig, pre = ev.signals, self.preselect()
            if pre is not None and sig.number is not None and sig.forced is None and not sig.unknown_book:
                sig.forced, sig.why_forced = pre, "Vorwahl"
            ev.ranking = vs.rank(self.window.db.all_songs(), ev.signals, self.rules)
        return ev

    def _on_heard(self, text: str) -> None:
        self.handle_text(text)

    def handle_text(self, text: str, source: str = "Sprache", force_dry: bool = False) -> None:
        ev = self.evaluate(text)
        log.info("Sprachsteuerung: „%s“ → %s", text, ev.command if ev else None)
        self.heard_line.emit(text, self.summary(ev))
        window = self.test_window
        if window is not None and window.isVisible():
            window.show_result(ev, source) if ev else window.show_unknown(text)
        if ev is None or force_dry or (window is not None and window.is_dry()):
            return
        try:
            self._run(ev)
        except Exception:
            log.warning("Sprachsteuerung: Befehl %s fehlgeschlagen", ev.command, exc_info=True)

    def _run(self, ev) -> None:
        window, command, phrase = self.window, ev.command, ev.phrase
        if command.kind == vc.SONG:
            retries = self._retries_of_previous()
            sig, ranking = ev.signals, ev.ranking
            self._voice_loading = True
            number, pending_text = None, command.text
            try:
                if sig.number is None or not ranking.candidates:            # Titel/Textstelle oder nichts Passendes
                    text = sig.learned or command.text
                    window.search_input.setText(text)
                    window._execute_search(text)
                    if window.results_list.isVisible() and window._results:     # mehrere Treffer: bester zuerst
                        window._hide_search_list()
                        window._load_song(window._results[0])
                    song = window.current_song_summary
                    number = str(song.nummer) if song is not None else None
                    pending_text = text
                elif ranking.decision == vs.LOAD:
                    best = ranking.candidates[0].song
                    window.search_input.setText(str(best.nummer))
                    window._hide_search_list()
                    window._load_song(best)
                    number = pending_text = str(best.nummer)
                else:                                                         # unsicher: Vorschläge zur Auswahl
                    window._show_song_list([c.song for c in ranking.candidates])
                    number = ""
            finally:
                self._voice_loading = False
            if number is not None:
                self._pending = {"phrase": phrase, "text": pending_text, "number": number, "when": time.time(),
                                 "retries": retries, "book": sig.book}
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
