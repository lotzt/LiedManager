"""Reiter „Sprache“: Sprachsteuerung für Lieder (offline, Stichwort)."""
from PyQt6.QtWidgets import QComboBox

from services import voice


class VoiceTab:
    """Teil von ``SettingsDialog`` (Mixin): baut die Karte dieses Reiters."""

    def create_voice_tab(self):
        self.voice_checkbox = self._checkbox("Sprachsteuerung einschalten")
        self.voice_checkbox.setToolTip("Das Programm hört mit und reagiert auf das Stichwort")
        self.voice_keyword_input = self._line_edit(voice.DEFAULT_KEYWORD)
        self.voice_keyword_input.setToolTip("Wort, mit dem jeder Befehl beginnt, z. B. „Computer“")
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
                self._two_fields(self._field("Stichwort", self.voice_keyword_input),
                                 self._field("Empfindlichkeit", self.voice_sens_combo), equal=True),
                self._field("Erkennungsmodell", self.voice_model_combo),
                title="Sprachsteuerung",
                info="Befehle: „Computer, Lied 512“ · „Computer, Lied p 102“ · „Computer, Lied Großer Gott“ · "
                     "„Computer, zeigen“ · „Computer, schließen“ · „Computer, weiter / zurück“ (Galerie). "
                     "Die Erkennung läuft offline im Programm; beim ersten Einschalten wird einmalig das Sprachmodell "
                     "geladen (je nach Wahl 140–570 MB). Mikrofon: siehe Reiter „Audio“. Während Aufnahme oder Liedwiedergabe "
                     "pausiert die Sprachsteuerung automatisch."),
        }

    def load_voice_settings(self):
        s = self.settings
        self.voice_checkbox.setChecked(s.value(voice.KEY_ENABLED, False, type=bool))
        self.voice_keyword_input.setText(s.value(voice.KEY_KEYWORD, "", type=str))
        self._select_data(self.voice_sens_combo, s.value(voice.KEY_SENSITIVITY, 3, type=int))
        self._select_data(self.voice_model_combo, voice.model_key())

    def save_voice_settings(self):
        s = self.settings
        s.setValue(voice.KEY_ENABLED, self.voice_checkbox.isChecked())
        s.setValue(voice.KEY_KEYWORD, self.voice_keyword_input.text().strip())
        s.setValue(voice.KEY_SENSITIVITY, self.voice_sens_combo.currentData())
        s.setValue(voice.KEY_MODEL, self.voice_model_combo.currentData())
