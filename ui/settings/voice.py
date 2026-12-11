"""Reiter „Sprache“: Sprachsteuerung für Lieder (offline, Stichwort)."""
from PyQt6.QtWidgets import QComboBox

from PyQt6.QtWidgets import QPlainTextEdit

from services import voice
from ui import theme as t


class VoiceTab:
    """Teil von ``SettingsDialog`` (Mixin): baut die Karte dieses Reiters."""

    def create_voice_tab(self):
        self.voice_checkbox = self._checkbox("Sprachsteuerung einschalten")
        self.voice_checkbox.setToolTip("Das Programm hört mit und reagiert auf das Stichwort")
        self.voice_keyword_input = QPlainTextEdit()
        self.voice_keyword_input.setFixedHeight(100)
        self.voice_keyword_input.setStyleSheet(t.input_style("QPlainTextEdit", "6px 12px"))
        self.voice_keyword_input.setPlaceholderText(voice.DEFAULT_KEYWORDS)
        self.voice_keyword_input.setToolTip("Eine Zeile je Gruppe: Wörter, durch Komma getrennt, dann = und das Präfix.\n"
                                            "„Lied =“ sucht ohne Präfix, „Psalm = p“ sucht „Psalm 23“ als p23.\n"
                                            "Mit … dazwischen sind ganze Satzmuster möglich: „Lasst uns … singen“.")
        self.voice_reset_btn = self._outline_button("Gelerntes zurücksetzen")
        self.voice_reset_btn.setToolTip("Vergisst, welche Sätze zu welchem Lied gehörten")
        self.voice_reset_btn.clicked.connect(self._reset_voice_learning)
        self.voice_test_btn = self._outline_button("Sprach-Test öffnen")
        self.voice_test_btn.setToolTip("Zeigt, wie ein Satz verstanden und bewertet wird – ohne etwas zu schalten")
        self.voice_test_btn.clicked.connect(self._open_voice_test)
        self.voice_rules_btn = self._outline_button("Liederbücher und Regeln öffnen")
        self.voice_rules_btn.setToolTip("Datei mit Liederbüchern (z. B. „schwarz“ → s), Vorrang und Punkten; neue Bücher einfach ergänzen")
        self.voice_rules_btn.clicked.connect(self._open_voice_rules)
        self.voice_sens_combo = QComboBox()
        for level, label in ((1, "Unempfindlich (lauter Raum)"), (2, "Eher unempfindlich"), (3, "Normal"),
                             (4, "Eher empfindlich"), (5, "Sehr empfindlich (leise Stimme)")):
            self.voice_sens_combo.addItem(label, level)
        self.voice_sens_combo.setToolTip("Ab welcher Lautstärke das Programm Sprache annimmt")
        self.voice_model_combo = QComboBox()
        for key, (_file, _size, label) in voice.MODELS.items():
            self.voice_model_combo.addItem(label, key)
        self.voice_model_combo.setToolTip("Größeres Modell = besseres Verstehen. Wird beim ersten Mal einmalig geladen.")
        return {
            "voice": self._card(
                self.voice_checkbox,
                self._field("Stichwörter und Präfix", self.voice_keyword_input),
                self._two_fields(self._field("Empfindlichkeit", self.voice_sens_combo),
                                 self._field("Erkennungsmodell", self.voice_model_combo), equal=True),
                self._two_fields(self.voice_test_btn, self.voice_rules_btn, equal=True),
                self.voice_reset_btn,
                title="Sprachsteuerung",
                info="Stichwörter: je Zeile „Wort = Präfix“. Nach dem = steht nur der Buchstabe (z. B. p), "
                     "ohne Buchstabe wird ohne Präfix gesucht. „Psalm = p“: „Psalm 23“ sucht p23. Satzmuster mit … für die "
                     "Nummer: „Lasst uns … singen =“ oder „Wir singen … aus dem schwarzen = s“ (eine Zeile je Muster). Befehle (hier mit „Lied“): „Lied 512“ · „Lied p 102“ · „Lied Großer Gott“ · "
                     "„Lied zeigen“ · „Lied schließen“ · „Lied weiter / zurück“ (Galerie). "
                     "Das Programm lernt mit: Wird das gewählte Lied übernommen (Beamer) oder bleibt es stehen, merkt es sich den "
                     "Satz; wählst du stattdessen ein anderes, gehört der Satz künftig dazu. "
                     "Die Erkennung läuft offline im Programm; beim ersten Einschalten wird einmalig das Sprachmodell "
                     "geladen (je nach Wahl 140–570 MB). Mikrofon: siehe Reiter „Audio“. Während Aufnahme oder Liedwiedergabe "
                     "pausiert die Sprachsteuerung automatisch."),
        }

    def _open_voice_test(self):
        control = getattr(self.parent(), "voice", None)
        if control is not None:
            control.open_test_window()

    def _open_voice_rules(self):
        from PyQt6.QtCore import QUrl
        from PyQt6.QtGui import QDesktopServices
        from services import voice_rules
        QDesktopServices.openUrl(QUrl.fromLocalFile(voice_rules.ensure_file()))

    def _reset_voice_learning(self):
        control = getattr(self.parent(), "voice", None)
        if control is not None:
            control.learning.reset()
        else:
            from services.voice_learning import VoiceLearning
            VoiceLearning().reset()

    def load_voice_settings(self):
        s = self.settings
        self.voice_checkbox.setChecked(s.value(voice.KEY_ENABLED, False, type=bool))
        saved = s.value(voice.KEY_KEYWORDS, "", type=str) or "\n".join(f"{w} = {p}" for w, p in voice.keywords())
        self.voice_keyword_input.setPlainText(saved)
        self._select_data(self.voice_sens_combo, s.value(voice.KEY_SENSITIVITY, 3, type=int))
        self._select_data(self.voice_model_combo, voice.model_key())

    def save_voice_settings(self):
        s = self.settings
        s.setValue(voice.KEY_ENABLED, self.voice_checkbox.isChecked())
        s.setValue(voice.KEY_KEYWORDS, self.voice_keyword_input.toPlainText().strip())
        s.setValue(voice.KEY_SENSITIVITY, self.voice_sens_combo.currentData())
        s.setValue(voice.KEY_MODEL, self.voice_model_combo.currentData())
