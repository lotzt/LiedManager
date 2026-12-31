"""Sprachsteuerung: hört über das Mikrofon mit, erkennt Sprache offline (Whisper) und meldet den erkannten Satz.

Nichts verlässt den Computer. Das Sprachmodell (140–570 MB, je nach Wahl) wird beim ersten Einschalten einmalig geladen und im
Programmordner gespeichert. Erkannt wird nur, wenn gesprochen wird (Lautstärke-Schwelle); der Satz wird danach in
``voice_commands`` auf Stichwort und Befehl geprüft."""
import logging
import os
import queue
import threading
import urllib.request
from array import array

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtMultimedia import QAudio, QAudioFormat, QAudioSource, QMediaDevices

from paths import user_data_dir
from services import devices
from services.settings import app_settings
from services.voice_audio import TARGET_RATE, SpeechSegmenter, resample

log = logging.getLogger(__name__)

KEY_ENABLED = "voice_enabled"
KEY_KEYWORD = "voice_keyword"            # früher: ein einzelnes Stichwort
KEY_KEYWORDS = "voice_keywords_v2"       # Zeilen „Wort1, Wort2 = Präfix“
KEY_SENSITIVITY = "voice_sensitivity"        # 1 (unempfindlich) … 5 (sehr empfindlich)
DEFAULT_KEYWORD = "Lied"
DEFAULT_KEYWORDS = "Lied = p\nLasst uns ... singen = p\nWir singen ... = p"
KEY_MODEL = "voice_model"
KEY_COMPACT = "compact_mode"              # Beta: kompakte Ansicht mit Sprachausgabe
KEY_PRESELECT = "voice_preselect"         # Vorwahl: "" = aus, sonst "p:" + Präfix (z. B. "p:s"; "p:" = ohne Präfix)
_BASE_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/"
# Schlüssel -> (Dateiname, Mindestgröße zur Prüfung des Downloads, Anzeigename). „turbo“ versteht Deutsch deutlich besser.
MODELS = {
    "turbo": ("ggml-large-v3-turbo-q5_0.bin", 500_000_000, "Beste Erkennung (ca. 570 MB)"),
    "small": ("ggml-small.bin", 400_000_000, "Gut (ca. 470 MB)"),
    "base": ("ggml-base.bin", 100_000_000, "Einfach, am schnellsten (ca. 140 MB)"),
}
DEFAULT_MODEL = "turbo"
THRESHOLDS = {1: 0.05, 2: 0.035, 3: 0.022, 4: 0.015, 5: 0.01}


def keywords() -> list:
    """Stichwörter mit Präfix: ``[(wort, präfix), …]`` (Einstellung „Stichwörter“, Standard: „Lied“ ohne Präfix)."""
    from services.voice_commands import parse_keywords
    s = app_settings()
    found = parse_keywords(str(s.value(KEY_KEYWORDS, "", type=str)))
    if not found:
        old = str(s.value(KEY_KEYWORD, "", type=str)).strip()          # frühere Einstellung mit nur einem Stichwort
        found = parse_keywords(old) if old else []
    if not found:
        from services.voice_commands import parse_keywords as _parse
        found = _parse(DEFAULT_KEYWORDS)
    return found


def keyword() -> str:
    return keywords()[0][0]


def _is_noise_label(text: str) -> bool:
    """Whisper „hört“ in Geräuschen Beschriftungen wie [Musik], *Klingeln*, (Gespräch) – das ist keine Sprache."""
    text = text.strip()
    if not any(ch.isalnum() for ch in text):                  # nur „...“ und Ähnliches
        return True
    return bool(text) and text[0] in "[(*♪" and text[-1] in "])*♪"


def model_key() -> str:
    key = str(app_settings().value(KEY_MODEL, DEFAULT_MODEL, type=str))
    return key if key in MODELS else DEFAULT_MODEL


def model_path(key: str = "") -> str:
    folder = user_data_dir() / "models"
    folder.mkdir(parents=True, exist_ok=True)
    return str(folder / MODELS[key or model_key()][0])


_engine_error = ""


def engine_available() -> bool:
    global _engine_error
    try:
        from pywhispercpp.model import Model  # noqa: F401
    except Exception as exc:
        _engine_error = f"{type(exc).__name__}: {exc}"
        log.warning("Spracherkennung nicht ladbar", exc_info=True)
        return False
    return True


def engine_error() -> str:
    return _engine_error


class VoiceListener(QObject):
    """Signale: ``heard(text)`` – erkannter Satz; ``status(text)`` – Zustand für die Anzeige; ``error(text)``."""

    heard = pyqtSignal(str)
    status = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._source = None
        self._io = None
        self._rate = TARGET_RATE
        self._tail = b""
        self._segmenter = SpeechSegmenter()
        self._jobs: queue.Queue = queue.Queue(maxsize=4)
        self._worker = None
        self._model = None
        self._model_loaded_key = ""
        self._stop_worker = False
        self.active = False

    # --- Steuerung ------------------------------------------------------------------------------------------------
    def start(self) -> bool:
        if self.active:
            return True
        if not engine_available():
            self.error.emit("Die Spracherkennung (pywhispercpp) lässt sich nicht laden.\n" + engine_error())
            return False
        try:
            self._open_capture()
        except Exception as exc:
            log.warning("Sprachsteuerung: Mikrofon nicht startbar: %s", exc)
            self.error.emit(str(exc))
            return False
        self.active = True
        self._ensure_worker()
        self.status.emit("Hört zu …" if self._model is not None else "Wird vorbereitet …")
        return True

    def stop(self) -> None:
        self.active = False
        self._release_capture()
        self._segmenter.reset()
        self.status.emit("Aus")

    def pause(self) -> None:
        """Mikrofon kurz freigeben (Aufnahme oder Liedwiedergabe läuft)."""
        if self.active:
            self._release_capture()
            self._segmenter.reset()
            self.status.emit("Pausiert")

    def resume(self) -> None:
        if self.active and self._source is None:
            try:
                self._open_capture()
                self.status.emit("Hört zu …")
            except Exception as exc:
                log.warning("Sprachsteuerung: Mikrofon nicht startbar: %s", exc)
                self.error.emit(str(exc))

    def shutdown(self) -> None:
        self.stop()
        self._stop_worker = True
        try:
            self._jobs.put_nowait(None)
        except queue.Full:
            pass

    # --- Mikrofon -------------------------------------------------------------------------------------------------
    def _open_capture(self) -> None:
        s = app_settings()
        device = devices.find_input(str(s.value(devices.KEY_INPUT, "")))
        if device is None:
            device = QMediaDevices.defaultAudioInput()
        if device.isNull():
            raise RuntimeError("Es wurde kein Mikrofon gefunden.")
        fmt = QAudioFormat()
        fmt.setSampleRate(TARGET_RATE)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        if not device.isFormatSupported(fmt):
            fmt = device.preferredFormat()
            fmt.setChannelCount(1)
            fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        self._rate = fmt.sampleRate()
        level = int(s.value(KEY_SENSITIVITY, 3, type=int))
        self._segmenter = SpeechSegmenter(threshold=THRESHOLDS.get(level, THRESHOLDS[3]))
        self._tail = b""
        self._source = QAudioSource(device, fmt, self)
        self._io = self._source.start()
        if self._io is None or self._source.error() != QAudio.Error.NoError:
            self._release_capture()
            raise RuntimeError("Das Mikrofon konnte nicht gestartet werden.\n"
                               "Bitte Mikrofon-Zugriff in den Systemeinstellungen erlauben.")
        self._io.readyRead.connect(self._on_ready_read)

    def _release_capture(self) -> None:
        if self._source is not None:
            self._source.stop()
            self._source.deleteLater()
            self._source = None
        self._io = None

    def _on_ready_read(self) -> None:
        if self._io is None:
            return
        data = self._tail + bytes(self._io.readAll())
        use = len(data) & ~1
        self._tail = data[use:]
        if not use:
            return
        samples = resample(array("h", data[:use]), self._rate)
        for segment in self._segmenter.feed(samples):
            try:
                self._jobs.put_nowait(segment)
            except queue.Full:
                log.debug("Sprachsteuerung: Erkennung hinkt hinterher, Abschnitt verworfen")

    # --- Erkennung (eigener Thread) ------------------------------------------------------------------------------
    def _ensure_worker(self) -> None:
        if self._worker is None or not self._worker.is_alive():
            self._stop_worker = False
            self._worker = threading.Thread(target=self._work, name="voice-whisper", daemon=True)
            self._worker.start()

    def _work(self) -> None:
        try:
            self._load_model()
        except Exception as exc:
            log.warning("Sprachsteuerung: Modell nicht ladbar: %s", exc, exc_info=True)
            self.error.emit(f"Das Sprachmodell konnte nicht geladen werden: {exc}")
            self.active = False
            return
        self.status.emit("Hört zu …")
        while not self._stop_worker:
            segment = self._jobs.get()
            if segment is None:
                break
            if not self.active:
                continue
            try:
                if self._model_loaded_key != model_key():        # in den Einstellungen anderes Modell gewählt
                    self._load_model()
                    self.status.emit("Hört zu …")
                text = self._transcribe(segment)
            except Exception:
                log.warning("Sprachsteuerung: Erkennung fehlgeschlagen", exc_info=True)
                continue
            if text and not _is_noise_label(text):
                self.heard.emit(text)

    def _load_model(self) -> None:
        key = model_key()
        if self._model is not None and self._model_loaded_key == key:
            return
        self._model = None
        path = model_path(key)
        if not os.path.isfile(path) or os.path.getsize(path) < MODELS[key][1]:
            self._download(path, key)
        from pywhispercpp.model import Model
        self.status.emit("Lädt Sprachmodell …")
        self._model = Model(path, n_threads=4, print_progress=False, print_realtime=False)
        self._model_loaded_key = key

    def _download(self, path: str, key: str) -> None:
        tmp = path + ".part"
        with urllib.request.urlopen(_BASE_URL + MODELS[key][0], timeout=30) as response, open(tmp, "wb") as out:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            last = -1
            while True:
                block = response.read(1 << 20)
                if not block:
                    break
                out.write(block)
                done += len(block)
                percent = int(done * 100 / total) if total else 0
                if percent != last and percent % 5 == 0:
                    last = percent
                    self.status.emit(f"Lädt Sprachmodell … {percent} %")
        if os.path.getsize(tmp) < MODELS[key][1]:
            os.remove(tmp)
            raise RuntimeError("Der Download des Sprachmodells war unvollständig.")
        os.replace(tmp, path)

    @staticmethod
    def _prompt() -> str:
        """Beispielsätze als Hinweis für die Erkennung (Stichwörter und Zahlen); Auslassungen werden durch eine Zahl ersetzt."""
        samples = []
        for word, _prefix in keywords():
            for dots in ("...", "…"):
                word = word.replace(dots, "102")
            samples.append(word if any(ch.isdigit() for ch in word) else f"{word} 102")
        return ". ".join(samples) + "."

    def _transcribe(self, segment: array) -> str:
        import numpy as np
        audio = np.frombuffer(segment.tobytes(), dtype=np.int16).astype(np.float32) / 32768.0
        parts = self._model.transcribe(audio, language="de", initial_prompt=self._prompt())
        return " ".join(getattr(p, "text", str(p)).strip() for p in parts).strip()
