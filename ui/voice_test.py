"""Sprach-Test: zeigt, wie ein Satz verstanden und bewertet wird – ohne ein Lied zu laden (Probelauf)."""
import json
import os
import shutil
import time

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices, QFont
from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from services import voice_rules, voice_score as vs
from ui import theme as t

LOG_NAME = "voice_testlog.jsonl"


def log_path() -> str:
    from paths import user_data_dir
    return str(user_data_dir() / LOG_NAME)


def describe(ev, rules, db_prefixes=None) -> str:
    """Auswertung als Text: Rohtext, Zerlegung, Kandidaten mit Punkten und Begründung."""
    lines = [f"Rohtext:    „{ev.raw}“"]
    cmd = ev.command
    lines.append(f"Befehl:     {cmd.kind}" + (f" · Stichwort-Präfix „{cmd.prefix}“" if cmd.kind == "song" else ""))
    sig = ev.signals
    if sig is not None:
        if sig.learned:
            lines.append(f"Gelernt:    Satz → {sig.learned}")
        if sig.number is not None:
            forced = "–" if sig.forced is None else f"„{sig.forced}“ ({sig.why_forced})"
            lines.append(f"Zerlegung:  Nummer {sig.number} · festes Präfix {forced}" + (f" · Buchwörter „{sig.book}“" + (" (unbekannt)" if sig.unknown_book else "") if sig.book else ""))
        else:
            lines.append(f"Zerlegung:  Titel/Textstelle „{sig.title}“")
    rk = ev.ranking
    if rk is not None and sig is not None and sig.number is not None:
        lines.append("")
        lines.append(f"Entscheidung: {'LADEN' if rk.decision == vs.LOAD else 'AUSWAHL' if rk.decision == vs.LIST else 'NICHTS GEFUNDEN'} – {rk.note}")
        for index, cand in enumerate(rk.candidates, 1):
            why = "; ".join(f"{text} {points:+d}" for text, points in cand.reasons)
            lines.append(f"  {index}. {cand.song.nummer:<8} {cand.score:>4} P.  {cand.song.titel or ''}  [{why}]")
    elif cmd.kind == "song":
        lines.append("Titel-/Textsuche: wird wie bei der Eingabe in der Suchzeile ausgeführt.")
    if rules.warnings:
        lines.append("")
        lines += [f"⚠ {w}" for w in rules.warnings]
    unknown = sorted(p for p in rules.prefixes() if db_prefixes is not None and p not in db_prefixes)
    if unknown:
        lines.append("⚠ Kein Lied in der Datenbank mit Präfix: " + ", ".join(f"„{p}“" for p in unknown))
    return "\n".join(lines)


class VoiceTestWindow(QDialog):
    """Nicht blockierend. Gehörte Sätze erscheinen hier; im Probelauf (Standard) wird nichts geschaltet."""

    def __init__(self, controller):
        super().__init__(controller.window)
        self.ctl = controller
        self.last = None
        self.setWindowTitle("Sprach-Test")
        self.setModal(False)
        self.resize(760, 560)
        layout = QVBoxLayout(self)
        self.dry = QCheckBox("Probelauf: nichts schalten und nichts lernen, nur anzeigen")
        self.dry.setChecked(True)
        self.dry.setStyleSheet(t.checkbox_style())
        layout.addWidget(self.dry)
        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Satz statt Sprache, z. B. „Lied 30 aus dem schwarzen“ – Enter")
        self.input.setStyleSheet(t.input_style("QLineEdit", "0 12px"))
        self.input.returnPressed.connect(self._submit)
        row.addWidget(self.input, 1)
        run = QPushButton("Auswerten")
        run.clicked.connect(self._submit)
        row.addWidget(run)
        layout.addLayout(row)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        mono = QFont("Menlo" if os.name != "nt" else "Consolas")
        mono.setStyleHint(QFont.StyleHint.Monospace)
        self.output.setFont(mono)
        layout.addWidget(self.output, 1)
        self.status = QLabel("")
        self.status.setStyleSheet(t.hint_style())
        layout.addWidget(self.status)
        buttons = QHBoxLayout()
        for text, slot in (("Richtig", self._right), ("Falsch, richtig ist …", self._wrong),
                           ("Lerndaten zurücksetzen", self._reset), ("Regeln öffnen", self._open_rules),
                           ("Regeln neu laden", self._reload), ("Protokoll speichern …", self._export)):
            button = QPushButton(text)
            button.clicked.connect(slot)
            buttons.addWidget(button)
        layout.addLayout(buttons)

    # --- Anzeige ---------------------------------------------------------------------------------------------------
    def is_dry(self) -> bool:
        return self.isVisible() and self.dry.isChecked()

    def show_result(self, ev, source: str = "Sprache") -> None:
        self.last = ev
        self.output.setPlainText(describe(ev, self.ctl.rules, self.ctl.db_prefixes()))
        self.status.setText(f"{source} · {time.strftime('%H:%M:%S')}" + (" · Probelauf" if self.dry.isChecked() else ""))
        self._log(ev, source)

    def show_unknown(self, raw: str) -> None:
        self.last = None
        self.output.setPlainText(f"Rohtext:    „{raw}“\nKein Befehl erkannt (Stichwort fehlt oder nichts Verständliches danach).")
        self.status.setText(time.strftime("%H:%M:%S"))
        self._log_line({"raw": raw, "result": "kein Befehl"})

    def _submit(self) -> None:
        text = self.input.text().strip()
        if text:
            self.ctl.handle_text(text, source="Eingabe", force_dry=True)

    # --- Lernen und Hilfen -------------------------------------------------------------------------------------------
    def _best_text(self) -> str:
        ev = self.last
        if ev is None or ev.ranking is None or not ev.ranking.candidates:
            return ""
        return str(ev.ranking.candidates[0].song.nummer)

    def _right(self) -> None:
        if self.last is None or not self._best_text():
            return
        self.ctl.learning.accepted(self.last.phrase, self._best_text())
        self.status.setText(f"Gelernt: „{self.last.phrase}“ → {self._best_text()}")
        self._log_line({"raw": self.last.raw, "bewertung": "richtig", "lied": self._best_text()})

    def _wrong(self) -> None:
        if self.last is None:
            return
        correct, ok = QInputDialog.getText(self, "Falsch", "Richtige Liednummer (z. B. p512):")
        correct = correct.strip().lower().replace(" ", "")
        if ok and correct:
            self.ctl.learning.rejected(self.last.phrase, self._best_text(), correct)
            self.status.setText(f"Korrigiert: „{self.last.phrase}“ → {correct}")
            self._log_line({"raw": self.last.raw, "bewertung": "falsch", "lied": self._best_text(), "richtig": correct})

    def _reset(self) -> None:
        self.ctl.learning.reset()
        self.status.setText("Lerndaten zurückgesetzt.")

    def _open_rules(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(voice_rules.ensure_file()))
        self.status.setText("Regeln geöffnet – nach dem Speichern „Regeln neu laden“.")

    def _reload(self) -> None:
        self.ctl.reload_rules()
        self.status.setText("Regeln neu geladen." + (f" {len(self.ctl.rules.warnings)} Hinweis(e)." if self.ctl.rules.warnings else ""))
        if self.last is not None:
            self.ctl.handle_text(self.last.raw, source="Wiederholung", force_dry=True)

    def _export(self) -> None:
        if not os.path.exists(log_path()):
            self.status.setText("Noch kein Protokoll.")
            return
        target, _ = QFileDialog.getSaveFileName(self, "Protokoll speichern", LOG_NAME, "JSON-Zeilen (*.jsonl)")
        if target:
            shutil.copyfile(log_path(), target)

    # --- Protokoll ---------------------------------------------------------------------------------------------------
    def _log(self, ev, source: str) -> None:
        top = [{"lied": str(c.song.nummer), "punkte": c.score} for c in (ev.ranking.candidates[:3] if ev.ranking else [])]
        sig = ev.signals
        self._log_line({"raw": ev.raw, "quelle": source, "nummer": getattr(sig, "number", None),
                        "präfix": getattr(sig, "forced", None), "buch": getattr(sig, "book", ""),
                        "entscheidung": ev.ranking.decision if ev.ranking else "", "top": top})

    @staticmethod
    def _log_line(data: dict) -> None:
        data = {"zeit": time.strftime("%Y-%m-%d %H:%M:%S"), **data}
        try:
            with open(log_path(), "a", encoding="utf-8") as handle:
                handle.write(json.dumps(data, ensure_ascii=False) + "\n")
        except OSError:
            pass
