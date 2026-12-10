"""Sprache aus dem Mikrofon-Strom herausschneiden (reine Logik, ohne Qt).

Der Strom kommt als 16-Bit-Mono-Samples. Sobald es lauter wird als die Schwelle, beginnt ein Abschnitt; er endet nach
einer kurzen Stille. So wird nur gesprochene Sprache an die Erkennung gegeben – im Leerlauf kostet das kaum Rechenzeit."""
from array import array

TARGET_RATE = 16000


def resample(samples: array, rate: int, target: int = TARGET_RATE) -> array:
    """Einfaches Umrechnen auf 16 kHz (Mittelwert über die Quell-Samples; reicht für Sprache)."""
    if rate == target or not len(samples):
        return samples
    out = array("h")
    step = rate / target
    position = 0.0
    total = len(samples)
    while position < total:
        start = int(position)
        end = max(start + 1, min(total, int(position + step)))
        chunk = samples[start:end]
        out.append(int(sum(chunk) / len(chunk)))
        position += step
    return out


def rms(samples: array) -> float:
    if not len(samples):
        return 0.0
    return (sum(s * s for s in samples) / len(samples)) ** 0.5 / 32768.0


class SpeechSegmenter:
    """``feed(samples)`` liefert fertige Sprachabschnitte (``array('h')``, 16 kHz) zurück."""

    def __init__(self, threshold: float = 0.02, rate: int = TARGET_RATE, silence_s: float = 0.7,
                 min_s: float = 0.5, max_s: float = 12.0, pre_s: float = 0.3):
        self.threshold = threshold
        self.rate = rate
        self.silence_samples = int(silence_s * rate)
        self.min_samples = int(min_s * rate)
        self.max_samples = int(max_s * rate)
        self.pre_samples = int(pre_s * rate)
        self._pre = array("h")
        self._speech = array("h")
        self._quiet = 0
        self._active = False
        self._noise = None                             # laufender Grundpegel des Raums (leise Abschnitte)

    def reset(self) -> None:
        self._pre = array("h")
        self._speech = array("h")
        self._quiet = 0
        self._active = False

    def feed(self, samples: array) -> list:
        done = []
        level = rms(samples)
        loud = level >= max(self.threshold, (self._noise or 0.0) * 2.5)    # laute Räume: Schwelle wandert mit dem Grundpegel
        if self._noise is None:
            self._noise, loud = level, False                       # erster Pegel = Grundpegel des Raums
        elif not loud:
            self._noise = self._noise * 0.95 + level * 0.05
        if not self._active:
            if loud:
                self._active = True
                self._speech = array("h", self._pre)     # etwas Vorlauf, damit der Wortanfang nicht fehlt
                self._speech.extend(samples)
                self._quiet = 0
                self._pre = array("h")
            else:
                self._pre.extend(samples)
                if len(self._pre) > self.pre_samples:
                    self._pre = self._pre[-self.pre_samples:]
            return done
        self._speech.extend(samples)
        self._quiet = 0 if loud else self._quiet + len(samples)
        if self._quiet >= self.silence_samples or len(self._speech) >= self.max_samples:
            if len(self._speech) - self._quiet >= self.min_samples:
                done.append(self._speech)
            self.reset()
        return done
