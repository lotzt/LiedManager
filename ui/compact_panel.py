"""Kompakte Ansicht (Beta): unter Suche und Lied steht statt Aufnahme und Pausentimer die Ausgabe der Sprachsteuerung
(was das Programm hört), die Vorwahl des Liederbuchs und der Schalter zurück zum Hauptprogramm."""
import time

from PyQt6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from services import voice, voice_rules
from ui import theme as t

MAX_LINES = 200


class CompactPanel(QFrame):
    """Fläche der kompakten Ansicht. Die Anbindung ans Hauptfenster geschieht dort (``MainWindow.set_compact``)."""

    def __init__(self, controller, on_back, parent=None):
        super().__init__(parent)
        self.ctl = controller
        self.setObjectName("CompactPanel")
        self.setStyleSheet(t.panel_style("CompactPanel"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        head = QHBoxLayout()
        title = QLabel("Gehört (Beta)")
        title.setStyleSheet(t.caption_style())
        self.status = QLabel("")
        self.status.setStyleSheet(t.hint_style())
        head.addWidget(title)
        head.addStretch(1)
        head.addWidget(self.status)
        layout.addLayout(head)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumBlockCount(MAX_LINES)
        self.output.setPlaceholderText("Hier erscheint, was das Programm versteht …")
        self.output.setStyleSheet(t.input_style("QPlainTextEdit", "6px 10px"))
        layout.addWidget(self.output, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        label = QLabel("Vorwahl")
        label.setStyleSheet(t.caption_style())
        self.preselect_combo = QComboBox()
        self.preselect_combo.setStyleSheet(t.combo_style())
        self.preselect_combo.setToolTip("Gilt, wenn im Satz kein Liederbuch genannt wird: „Lied 12“ sucht dann in diesem Buch")
        self.listen_button = QPushButton("Zuhören")
        self.listen_button.setCheckable(True)
        self.listen_button.setStyleSheet(t.pill_button_style(radius=t.RADIUS, font_size=t.FS_SMALL))
        self.listen_button.setToolTip("Sprachsteuerung ein- oder ausschalten")
        back = QPushButton("Hauptprogramm")
        back.setStyleSheet(t.pill_button_style(radius=t.RADIUS, font_size=t.FS_SMALL))
        back.setToolTip("Zurück zur vollen Ansicht (Strg+K)")
        row.addWidget(label)
        row.addWidget(self.preselect_combo, 1)
        row.addWidget(self.listen_button)
        row.addWidget(back)
        layout.addLayout(row)

        self.refresh_books()
        self.preselect_combo.activated.connect(self._preselect_changed)
        self.listen_button.clicked.connect(self._toggle_listening)
        back.clicked.connect(on_back)
        controller.heard_line.connect(self.add_line)
        controller.listener.status.connect(self._set_status)
        self.sync_listening()

    # --- Vorwahl ---------------------------------------------------------------------------------------------------
    def refresh_books(self) -> None:
        """Liederbücher aus den Regeln neu einlesen (nach Änderung in den Einstellungen) und die Vorwahl wählen."""
        combo = self.preselect_combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItem("Keine (alle Bücher)", None)
        seen = set()
        for prefix, words in self.ctl.rules.books:
            if prefix not in seen:
                seen.add(prefix)
                combo.addItem(voice_rules.book_label(words, prefix), prefix)
        current = self.ctl.preselect()
        index = combo.findData(current) if current is not None else 0
        combo.setCurrentIndex(max(0, index))
        combo.blockSignals(False)

    def _preselect_changed(self, _index: int) -> None:
        self.ctl.set_preselect(self.preselect_combo.currentData())

    # --- Zuhören und Ausgabe ---------------------------------------------------------------------------------------------
    def sync_listening(self) -> None:
        self.listen_button.setChecked(self.ctl.enabled())
        if not self.ctl.enabled():
            self.status.setText("Sprachsteuerung aus")

    def _toggle_listening(self) -> None:
        from services.settings import app_settings
        s = app_settings()
        s.setValue(voice.KEY_ENABLED, self.listen_button.isChecked())
        s.sync()
        self.ctl.configure()
        self.sync_listening()

    def _set_status(self, text: str) -> None:
        self.status.setText(text)

    def add_line(self, raw: str, result: str) -> None:
        self.output.appendPlainText(f"{time.strftime('%H:%M:%S')}  „{raw}“\n            {result}")
