"""Gelerntes der Sprachsteuerung (reine Logik, ohne Qt).

Zu jedem erkannten Satz merkt sich das Programm, welches Lied dabei gemeint war:
* Wurde das gewählte Lied übernommen (auf den Beamer gebracht oder nicht mehr geändert) → Punkt dafür.
* Wurde stattdessen ein anderes Lied gewählt → Punkt dagegen, und der Satz gehört künftig zu dem Lied, das dann gewählt wurde.
Hört das Programm denselben (oder einen fast gleichen) Satz wieder, nimmt es das gelernte Lied."""
import difflib
import json
import logging
import os

log = logging.getLogger(__name__)

MAX_PHRASES = 500
SIMILARITY = 0.85


class VoiceLearning:
    def __init__(self, path: str = ""):
        self._path = path
        self._data = None            # {satz: {suchtext: punkte}}

    # --- Ablage ----------------------------------------------------------------------------------------------------
    def _file(self) -> str:
        if not self._path:
            from paths import user_data_dir
            self._path = str(user_data_dir() / "voice_learning.json")
        return self._path

    def _load(self) -> dict:
        if self._data is None:
            try:
                with open(self._file(), encoding="utf-8") as handle:
                    data = json.load(handle)
                self._data = {str(k): {str(t): int(n) for t, n in v.items()} for k, v in data.items()}
            except (OSError, ValueError, AttributeError):
                self._data = {}
        return self._data

    def _save(self) -> None:
        data = self._load()
        while len(data) > MAX_PHRASES:                    # älteste Sätze zuerst vergessen
            data.pop(next(iter(data)))
        try:
            tmp = self._file() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False)
            os.replace(tmp, self._file())
        except OSError:
            log.debug("Sprachsteuerung: Gelerntes ließ sich nicht speichern", exc_info=True)

    # --- Abfrage ---------------------------------------------------------------------------------------------------
    def _best(self, scores: dict):
        text, score = max(scores.items(), key=lambda item: item[1], default=("", 0))
        return text if score >= 1 else None

    def lookup(self, phrase: str):
        """Gelerntes Lied (Suchtext) zu diesem oder einem fast gleichen Satz, sonst ``None``."""
        data = self._load()
        if not phrase:
            return None
        if phrase in data:
            return self._best(data[phrase])
        digits = "".join(ch for ch in phrase if ch.isdigit())     # Ziffern müssen gleich sein: „512“ ≠ „513“
        same = [k for k in data if "".join(ch for ch in k if ch.isdigit()) == digits]
        close = difflib.get_close_matches(phrase, same, n=1, cutoff=SIMILARITY)
        return self._best(data[close[0]]) if close else None

    def count(self) -> int:
        return len(self._load())

    # --- Lernen ----------------------------------------------------------------------------------------------------
    def _bump(self, phrase: str, text: str, delta: int) -> None:
        data = self._load()
        scores = data.pop(phrase, {})                    # neu einfügen = zuletzt benutzt
        scores[text] = scores.get(text, 0) + delta
        data[phrase] = scores

    def accepted(self, phrase: str, text: str) -> None:
        """Das gewählte Lied war richtig."""
        if phrase and text:
            self._bump(phrase, text, 1)
            self._save()

    def rejected(self, phrase: str, text: str, correct: str = "") -> None:
        """Das gewählte Lied war falsch; ``correct`` ist das Lied, das stattdessen gewählt wurde."""
        if not phrase:
            return
        if text:
            self._bump(phrase, text, -1)
        if correct and correct != text:
            self._bump(phrase, correct, 2)               # Korrektur zählt doppelt: gleich beim nächsten Mal wirksam
        self._save()

    # --- Liederbücher („aus dem schwarzen“ → Präfix s) -----------------------------------------------------------------
    def book_prefix(self, words: str):
        """Gelerntes Präfix für Wörter hinter der Nummer (``""`` = ohne Präfix), sonst ``None``."""
        found = self.lookup("buch:" + words)
        return None if found is None else ("" if found == "-" else found)

    def learn_book(self, words: str, prefix: str) -> None:
        if words:
            self.accepted("buch:" + words, prefix or "-")

    def reset(self) -> None:
        self._data = {}
        self._save()
