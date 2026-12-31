"""Hauptfenster des LiedManager 2.0.

Das Fenster koordiniert nur noch: Suche, Titel, Audio-Bereich, die Leisten (Aufnahme, Pausentimer)
und die Seitenleiste links mit den Reitern „Kamera“ und „Bilder“. Die eigentliche Arbeit steckt in
``services/`` und den Panel-Klassen (``player_panel``, ``recording_panel``, ``pausentimer_panel``,
``camera_panel``, ``images_panel``).
"""
import logging
import os

from PyQt6.QtCore import QEvent, QRect, Qt, QTimer
from PyQt6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidgetItem, QMainWindow, QMessageBox, QPushButton,
    QStackedWidget, QWidget,
)

from database import DatabaseManager
from paths import resolve_db_path
from services import atem, media_kinds, selfcheck, site_access, songlog, songplan
from services.gong import Gong
from services.playback import AudioPlayback
from services.recorder import AudioRecorder
from services.screens import beamer_screen_index
from services.settings import app_settings
from services.settings_keys import KEY_MAIN_WINDOW_X, KEY_MAIN_WINDOW_Y
from services.voice import KEY_COMPACT
from ui import theme as t
from ui import widgets as w
from ui.camera_panel import CameraPanel
from ui.compact_panel import CompactPanel
from ui.gallery_window import AudioDeck, GalleryWindow
from ui.images_panel import ImageDropFilter, ImagesPanel
from ui.pause_window import Pausentimer
from ui.pausentimer_panel import PausentimerPanel
from ui.player_panel import PlayerPanel
from ui.presentation_window import ImagePresentationWindow
from ui.recording_panel import RecordingPanel
from ui.image_plan_ui import ImagePlanController
from ui.recording_upload_ui import RecordingUploader
from ui.settings_dialog import SettingsDialog
from ui.tooltip import show_tip
from ui.songplan_popup import SongPlanPopup, plan_icon, plan_tooltip
from ui.side_panel import TAB_IMAGES, SidePanel
from ui.sync_ui import SyncController
from ui.updater_ui import UpdateController
from ui.voice_ui import VoiceController
from ui.web_remote_ui import RemoteController

log = logging.getLogger(__name__)

BTN, GAP = t.BTN, t.GAP



DEFAULT_AUDIO_NAMES = ("Audio", "Audio 2")     # es wird nur Audio 1 verwendet; frei benennen kann man es nicht mehr

def audio_names() -> tuple:
    """Anzeigenamen der Audiospuren (fest: „Audio“; Spur 2 wird nicht mehr verwendet)."""
    return DEFAULT_AUDIO_NAMES


class MainWindow(QMainWindow):
    """PyQt6-Hauptfenster des LiedManager 2.0."""

    AUDIO_EMPTY, AUDIO_SELECT, AUDIO_PLAYER, AUDIO_NOTFOUND = range(4)
    @property
    def AUDIO_NAMES(self) -> tuple:  # noqa: N802  (Name bleibt: auch die Remote-Steuerung liest ihn)
        """Anzeigenamen von Audio 1 und Audio 2 (Einstellungen → Audio)."""
        return audio_names()

    WIDTH = 396
    FRAME_L, FRAME_R, FRAME_V = 6, 12, 12      # Abstand des Rahmens: links (zur Seitenleiste), rechts, oben/unten
    FRAME_PAD = 12                             # Innenabstand im Rahmen
    PAD_X = FRAME_L + 12                       # Inhalt beginnt 12 px im Rahmen
    PAD_Y = FRAME_V + FRAME_PAD
    CONTENT_W = WIDTH - PAD_X - (FRAME_R + 12)
    PANEL_H = 58
    TITLE_H = 24
    GAP_HINT = 0

    Y_SEARCH = PAD_Y
    Y_TITLE = Y_SEARCH + BTN + GAP
    Y_AUDIO = Y_TITLE + TITLE_H + GAP
    Y_REC = Y_AUDIO + PANEL_H + GAP
    Y_PT = Y_REC + PANEL_H + 10          # Abstand zur Trennlinie: oben, unter der Linie und unter den Knöpfen je 10 px

    BOTTOM_PAD = FRAME_V                 # der Pausentimer-Kopf bringt seinen Abstand (10 px) selbst mit
    COLLAPSED_HEIGHT = (Y_PT + PausentimerPanel.BORDER + PausentimerPanel.HEADER_HEIGHT + BOTTOM_PAD)

    def __init__(self):
        super().__init__()
        self._update_title()
        self.setFixedWidth(SidePanel.WIDTH + self.WIDTH)
        self.setFixedHeight(self.COLLAPSED_HEIGHT)
        self._restore_position()
        # Beim Start erst unsichtbar zeigen und nach dem ersten Zeichnen einblenden – sonst blitzt kurz ein weißes Fenster auf
        self.setWindowOpacity(0.0)
        self._revealed = False

        self.db = DatabaseManager()
        self.presentation_window = None
        self.gallery_window = None
        self.audio_deck = AudioDeck(self)
        self.audio_deck.state.connect(self._on_deck_state)
        self.current_song_summary = None
        self.current_song_full = None
        self._last_searched_query = ""
        self._results = []

        self.playback = AudioPlayback(self)
        self.gong = Gong(self)
        self.recorder = AudioRecorder(self)
        self.pausentimer = Pausentimer(self)           # ohne PowerPoint (Standard) oder mit – siehe Einstellungen

        self._build_ui()
        self._connect_services()
        self._refresh_audio_section()
        self.voice = VoiceController(self)       # Sprachsteuerung (nur wenn eingeschaltet)
        self._compact = False
        self.compact_panel = CompactPanel(self.voice, lambda: self.set_compact(False), self.card)   # Beta: kompakte Ansicht
        self.compact_panel.hide()
        self.remote = RemoteController(self)     # Steuerung über die eigene Website – startet nur, wenn eingeschaltet
        self.uploader = RecordingUploader(self)  # Aufnahmen automatisch auf die Website laden (wenn eingeschaltet)
        self.sync = SyncController(self)         # teilt Datenbank-Änderungen über den Sync-Server (im Hintergrund)
        self.updates = UpdateController(self)   # Update-Suche (GitHub-Releases); startet erst auf Anforderung

        # Bilder dürfen überall auf das Programm gezogen werden; die Seitenleiste wechselt dann auf „Bilder“
        self.setAcceptDrops(True)
        self._image_drop_filter = ImageDropFilter(self.add_images, self)

        self.refresh_plan_button()
        QTimer.singleShot(0, self.prefill_planned_song)   # vorgemerktes Lied gleich beim Start in die Suchzeile
        if app_settings().value(KEY_COMPACT, False, type=bool):
            QTimer.singleShot(0, lambda: self.set_compact(True, save=False))
        QTimer.singleShot(1500, self.voice.configure)     # Sprachsteuerung nach dem Start einschalten, falls gewünscht
        QTimer.singleShot(1500, self._offer_setup_wizard)    # Erststart: Website einrichten
        QTimer.singleShot(20000, self._startup_check)     # Selbstprüfung, wenn Kameras und Verbindung Zeit hatten

    # ------------------------------------------------------------------
    # Aufbau
    # ------------------------------------------------------------------
    def _build_ui(self):
        # Links die Seitenleiste (Kamera / Bilder), rechts die bisherige Karte mit Suche, Audio und Pausentimer
        self.root = QWidget(self)
        self.root.setObjectName("Root")
        self.root.setStyleSheet(f"QWidget#Root {{ background: {t.CARD_BG}; }}")
        self.setCentralWidget(self.root)

        self.camera_panel = CameraPanel()
        self.images_panel = ImagesPanel()
        self.side_panel = SidePanel(self.camera_panel, self.images_panel)   # wächst mit dem Fenster (Ansagen aufgeklappt)

        self.card = QWidget(self.root)
        self.card.setObjectName("Card")
        self.card.setStyleSheet(f"QWidget#Card {{ background: {t.CARD_BG}; }}")
        self.card.setFont(t.body_font())
        self.card.setFixedWidth(self.WIDTH)

        row = QHBoxLayout(self.root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self.side_panel)
        row.addWidget(self.card)

        self.search_input = self._build_search_field()
        self.settings_button = w.icon_button(
            w.ICON_GEAR, t.ACCENT, 20, "Einstellungen", style=t.round_button_style()
        )
        self.settings_button.clicked.connect(self.open_settings)
        self.gong_button = w.icon_button(
            w.ICON_BELL, t.ACCENT, 20, "Gong an/aus", style=t.round_button_style())
        self.gong_button.clicked.connect(self.gong.toggle)   # 1 Klick an, 1 Klick aus
        self.title_label = self._build_title_label()
        self.audio_section = self._build_audio_section()
        self.results_list = self._build_results_list()
        # Rahmen um das Hauptfeld: gleicher Stil wie der Rahmen der Seitenleiste, endet auf derselben Höhe
        self.main_frame = QFrame(self.card)
        self.main_frame.setObjectName("MainFrame")
        self.main_frame.setStyleSheet(
            f"QFrame#MainFrame {{ background: {t.SURFACE_LOW}; border: 1px solid {t.BORDER}; "
            f"border-radius: {t.RADIUS}px; }}")
        self.main_frame.lower()
        # Titel und Audio sitzen auf einer gemeinsamen Karte (nur sichtbar, solange ein Lied gewählt ist)
        self.song_card = QFrame(self.card)
        self.song_card.setObjectName("SongCard")
        self.song_card.setStyleSheet(
            f"QFrame#SongCard {{ background: {t.SURFACE}; border: 1px solid {t.BORDER}; border-radius: {t.RADIUS}px; }}")
        self.song_card.hide()
        self.title_label.installEventFilter(self)
        self.recording_panel = RecordingPanel(self.recorder)
        self.pausentimer_panel = PausentimerPanel(width=self.CONTENT_W)
        self._apply_announcement_box()
        field_top = self.Y_PT + PausentimerPanel.BORDER + PausentimerPanel.HEADER_HEIGHT     # Oberkante des Ansagen-Textfelds im Fenster
        self.side_panel.set_align_source(self.pausentimer_panel.title, self.pausentimer_panel.text_edit)
        self.side_panel.set_field_span(field_top - (SidePanel.MARGIN_V + 1 + SidePanel.PAD), self.pausentimer_panel.text_height,
                                       PausentimerPanel.HEADER_HEIGHT)

        for child in (self.search_input, self.gong_button, self.settings_button, self.title_label,
                      self.audio_section, self.results_list, self.recording_panel,
                      self.pausentimer_panel):
            child.setParent(self.card)
        self.song_card.stackUnder(self.title_label)       # über dem Rahmen, unter Titel und Audio
        self.results_list.hide()
        self.title_label.hide()
        self._build_empty_hint()

        # ESC wirkt im ganzen Hauptfenster, egal welches Element gerade den Fokus hat
        self._esc_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self._esc_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        self._esc_shortcut.activated.connect(self._on_escape_shortcut)
        # Strg+K (Mac: Cmd+K) schaltet zwischen kompakter Ansicht (Beta) und Hauptprogramm um
        self._compact_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self._compact_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        self._compact_shortcut.activated.connect(lambda: self.set_compact(not self._compact))
        # Strg+S (Mac: Cmd+S) springt in die Suche – die Suche wird sonst nie von selbst angewählt
        self._search_shortcut = QShortcut(QKeySequence("Ctrl+S"), self)
        self._search_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        self._search_shortcut.activated.connect(lambda: self.focus_search(force=True))

    def _connect_services(self):
        # Wiedergabe
        self.playback.progress.connect(self.player_panel.set_progress)
        self.playback.playing_changed.connect(self.player_panel.set_playing)
        self.player_panel.toggle_requested.connect(self.playback.toggle)
        self.player_panel.seek_requested.connect(self.playback.seek_percent)
        self.player_panel.stop_requested.connect(self._stop_playback)

        # Auf dem Beamer ist immer nur eines zu sehen
        self.camera_panel.fullscreen_opening.connect(lambda: self.close_beamer_windows(keep="camera"))

        # Seitenleiste
        self.images_panel.open_requested.connect(self._open_media)
        self.image_plans = ImagePlanController(self)       # Folgen für Termine (am Tag in die Ablage, danach gelöscht)
        self.images_panel.plan_requested.connect(self.image_plans.open_dialog)
        self.images_panel.order_changed.connect(
            lambda: self.gallery_window.reorder(self.images_panel.paths()) if self.gallery_window is not None else None)
        self.images_panel.audio_toggle_requested.connect(
            lambda: self._media_control("audio_toggle"))
        self.images_panel.audio_stop_requested.connect(
            lambda: self._media_control("audio_stop"))
        self.images_panel.audio_seek_requested.connect(
            lambda ms: self._media_control("audio_seek", ms))
        self.images_panel.escape_requested.connect(self.handle_escape)
        self.images_panel.images_changed.connect(
            lambda: self.side_panel.set_images_count(self.images_panel.count()))

        # Fehlermeldungen
        self.recorder.error.connect(lambda msg: self._show_error("Aufnahme", msg))
        self.pausentimer.error.connect(lambda msg: self._show_error("Pausentimer", msg))

        # Pausentimer
        self.pausentimer_panel.start_clicked.connect(self._on_pausentimer_start_clicked)
        self.pausentimer_panel.end_time_changed.connect(self.pausentimer.set_end_time)
        self.pausentimer_panel.toggled.connect(self._on_pausentimer_toggled)
        self.pausentimer_panel.text_edit.textChanged.connect(          # Ansagen ändern sich sofort auf dem Beamer
            lambda: self.pausentimer.update_lines(self.pausentimer_panel.lines()))
        self.pausentimer.running_changed.connect(self.pausentimer_panel.set_running)
        self.pausentimer.running_changed.connect(
            lambda running: self.close_beamer_windows(keep="pause") if running else None)   # Pausenfolie ersetzt Lied/Bilder/Kamera
        # keep="pause": der Mischer bleibt auf „Präsentation“ (sonst schaltete das Schließen ihn gleich wieder zurück)

    def _offer_setup_wizard(self):
        from services.settings import TEST_DIR_ENV
        from ui import setup_wizard
        if not os.environ.get(TEST_DIR_ENV) and setup_wizard.should_offer():      # in Tests nie ein Fenster öffnen
            self.open_setup_wizard()

    def open_setup_wizard(self):
        from ui.setup_wizard import SetupWizard
        if SetupWizard(self).exec():
            self.remote.configure()                           # Fernsteuerung startet gleich mit den neuen Angaben
            self.sync.configure()

    def _startup_check(self):
        """Prüft einmal nach dem Start, ob Datenbank, Kameras, Videomischer und Website zu den Einstellungen passen."""
        from services.settings import TEST_DIR_ENV, app_settings
        if os.environ.get(TEST_DIR_ENV):
            return                                              # in Tests nie ein Fenster öffnen
        from services.settings_keys import KEY_ATEM_ENABLED, KEY_ATEM_IP, KEY_CAMERA_1_NAME, KEY_CAMERA_2_NAME
        settings = app_settings()
        slots = self.camera_panel.slots
        found = selfcheck.problems(
            db_available=self.db.available,
            camera_states=[getattr(slot, "state", "") for slot in slots],
            camera_names=[str(settings.value(key, "", type=str)) for key in (KEY_CAMERA_1_NAME, KEY_CAMERA_2_NAME)],
            atem_enabled=bool(settings.value(KEY_ATEM_ENABLED, False, type=bool)),
            atem_ip=str(settings.value(KEY_ATEM_IP, "", type=str)),
            atem_module=atem.available(),
            site_enabled=self.remote.site_enabled(), site_status=self.remote.site_status,
            site_url=self.remote.site_url(), site_token=bool(site_access.token()))
        self.startup_problems = found
        if found:
            QMessageBox.information(self, "Beim Start aufgefallen", "\n\n".join("• " + line for line in found))

    def _show_error(self, title: str, message: str):
        QMessageBox.warning(self, title, message)

    def _build_search_field(self):
        search_input = QLineEdit()
        search_input.setPlaceholderText("Suche")
        search_input.setToolTip("Enter: suchen · nochmal Enter: anzeigen\nEsc: schließen · Doppelklick: leeren")
        search_input.setClearButtonEnabled(False)
        search_input.addAction(
            w.themed_icon(w.ICON_SEARCH, t.TEXT_MUTED, 17),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        # rechts im Suchfeld: vorgemerkte Lieder (mit Anzahl) – Klick öffnet die Liste
        self.add_plan_action = search_input.addAction(
            w.themed_icon(w.ICON_PLUS, t.ACCENT_LIGHT, 18), QLineEdit.ActionPosition.TrailingPosition)
        self.add_plan_action.setToolTip("Lied vormerken (Strg+Enter)")
        self.add_plan_action.setVisible(False)
        self.add_plan_action.triggered.connect(self.add_current_to_plan)
        self.plan_action = search_input.addAction(plan_icon(0), QLineEdit.ActionPosition.TrailingPosition)
        self.plan_action.triggered.connect(self.open_song_plan)
        search_input.setStyleSheet(t.input_style("QLineEdit", "0 12px"))
        search_input.installEventFilter(self)
        search_input.textChanged.connect(self._on_search_text_changed)
        search_input.returnPressed.connect(self._on_search_return_pressed)
        return search_input

    def _build_results_list(self):
        results_list = w.SmoothListWidget()          # sanftes Mausrad-Scrollen wie bei den Bildern
        results_list.setStyleSheet(t.list_style())
        results_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # Tastatur bleibt im Suchfeld
        results_list.setUniformItemSizes(True)
        results_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        results_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        # Einfachklick markiert nur; Doppelklick wählt das Lied vor, danach zeigt Enter es auf dem Beamer
        results_list.itemDoubleClicked.connect(self._on_result_clicked)
        return results_list

    def _build_empty_hint(self):
        """Ruhiger Hinweis, solange unter dem Suchfeld nichts angezeigt wird."""
        self.empty_hint = QLabel(self.card)
        self.empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_hint.setWordWrap(True)
        self.empty_hint.setText(
            "Liednummer, Titel oder Textstelle\neingeben, um ein Lied zu finden")
        self.empty_hint.setStyleSheet(
            f"background: transparent; border: 0; color: {t.TEXT_MUTED}; font-size: 14px;")
        self.empty_hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._hint_watched = (self.title_label, self.results_list)
        for widget in self._hint_watched:
            widget.installEventFilter(self)
        self._update_empty_hint()

    def _update_empty_hint(self):
        self.empty_hint.setVisible(
            not self.current_song_full and all(w_.isHidden() for w_ in self._hint_watched))

    def _build_title_label(self):
        title_label = w.ElidingLabel("")
        title_label.setStyleSheet(f"""
            font-family: {t.SERIF};
            font-weight: 700;
            font-size: 17px;
            color: {t.TEXT_PRIMARY};
        """)
        title_label.setHint("Klick: Nummer ins Suchfeld")
        title_label.clicked.connect(self._on_title_clicked)
        return title_label

    def _make_pill_button(self, label):
        btn = QPushButton(label)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        btn.setFixedHeight(BTN)
        btn.setCheckable(True)
        btn.setStyleSheet(t.pill_button_style())
        btn.setToolTip(f"{label} abspielen")
        return btn

    def _build_audio_section(self):
        self.audio_stack = QStackedWidget()
        self.audio_stack.addWidget(QWidget())                # AUDIO_EMPTY
        self.audio_stack.addWidget(self._build_select_page())  # AUDIO_SELECT
        self.player_panel = PlayerPanel()
        self.audio_stack.addWidget(self.player_panel)        # AUDIO_PLAYER
        self.audio_stack.addWidget(self._build_notfound_page())  # AUDIO_NOTFOUND
        return self.audio_stack

    def _build_select_page(self):
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(GAP)
        vcenter = Qt.AlignmentFlag.AlignVCenter

        self.pill_audio1 = self._make_pill_button(self.AUDIO_NAMES[0])
        self.pill_audio2 = self._make_pill_button(self.AUDIO_NAMES[1])
        self.pill_audio1.clicked.connect(lambda: self._play_audio_slot(0))
        self.pill_audio2.clicked.connect(lambda: self._play_audio_slot(1))
        layout.addWidget(self.pill_audio1, 1, vcenter)
        layout.addWidget(self.pill_audio2, 1, vcenter)

        self.no_audio_label = QLabel("Keine Audiodatei vorhanden")
        self.no_audio_label.setStyleSheet(f"color: {t.TEXT_MUTED}; font-size: {t.FS}px;")
        self.no_audio_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.no_audio_label.setToolTip("Kein Audio zu diesem Lied")
        layout.addWidget(self.no_audio_label, 1, vcenter)
        return page

    def _build_notfound_page(self):
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        label = QLabel("Kein Lied gefunden")
        label.setStyleSheet(f"color: {t.TEXT_MUTED}; font-size: {t.FS}px;")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)
        return page

    # ------------------------------------------------------------------
    # Geometrie & Fenster-Ereignisse
    # ------------------------------------------------------------------
    def showEvent(self, event):
        super().showEvent(event)
        if not self._revealed:
            self._revealed = True
            from ui.theme import dark_title_bar
            dark_title_bar(self)                              # Windows: vor dem Einblenden, damit auch die Leiste dunkel erscheint
            QTimer.singleShot(120, lambda: self.setWindowOpacity(1.0))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._layout_children()

    def _layout_children(self) -> None:
        content_width = self.CONTENT_W
        right = self.PAD_X + content_width

        self.search_input.setGeometry(self.PAD_X, self.Y_SEARCH, content_width - 2 * (BTN + GAP), BTN)
        self.gong_button.setGeometry(right - 2 * BTN - GAP, self.Y_SEARCH, BTN, BTN)
        self.settings_button.setGeometry(right - BTN, self.Y_SEARCH, BTN, BTN)
        self.empty_hint.setGeometry(self.PAD_X, self.Y_TITLE, content_width, self.Y_REC - self.Y_TITLE - self.GAP_HINT)
        self.title_label.setGeometry(self.PAD_X + 8, self.Y_TITLE, content_width - 16, self.TITLE_H)   # Luft zum Rand der Karte
        self.audio_section.setGeometry(self.PAD_X + 4, self.Y_AUDIO, content_width - 8, self.PANEL_H)
        self.song_card.setGeometry(self.PAD_X - 6, self.Y_TITLE - 5, content_width + 12,
                                   self.Y_AUDIO + self.PANEL_H - self.Y_TITLE + 10)

        compact = getattr(self, "_compact", False)
        list_h = (self.Y_AUDIO + self.PANEL_H if compact else self.Y_REC + self.PANEL_H) - self.Y_TITLE
        if compact:
            self.compact_panel.setGeometry(self.PAD_X, self.Y_REC, content_width, self.height() - self.FRAME_V - 10 - self.Y_REC)
        self.results_list.setGeometry(self.PAD_X, self.Y_TITLE, content_width, list_h)
        self.recording_panel.setGeometry(self.PAD_X, self.Y_REC, content_width, self.PANEL_H)

        self.main_frame.setGeometry(self.FRAME_L, self.FRAME_V, self.WIDTH - self.FRAME_L - self.FRAME_R,
                                    max(0, self.height() - 2 * self.FRAME_V))
        pt_height = self.pausentimer_panel.collapsed_height()
        if self.pausentimer_panel.is_open():
            pt_height += self.pausentimer_panel.open_extra_height()
        self.pausentimer_panel.setGeometry(self.PAD_X, self.Y_PT, content_width, pt_height)

    def _restore_position(self):
        """Öffnet das Fenster dort, wo es zuletzt stand – sofern dieser Platz noch auf einem Bildschirm liegt."""
        settings = app_settings()
        x, y = settings.value(KEY_MAIN_WINDOW_X, None), settings.value(KEY_MAIN_WINDOW_Y, None)
        try:
            x, y = int(x), int(y)
        except (TypeError, ValueError):
            return
        frame = QRect(x, y, self.width(), self.height())
        for screen in QGuiApplication.screens():
            visible = screen.availableGeometry().intersected(frame)
            if visible.width() >= 120 and visible.height() >= 60:       # Titelleiste muss erreichbar sein
                self.move(x, y)
                return

    def _save_position(self):
        settings = app_settings()
        settings.setValue(KEY_MAIN_WINDOW_X, self.x())
        settings.setValue(KEY_MAIN_WINDOW_Y, self.y())

    def closeEvent(self, event):
        self._save_position()
        # Laufende Aufnahme sichern, statt eine Temp-Datei zurückzulassen (startet ggf. den Upload)
        self.recorder.stop_and_save(self.recording_panel.preacher_input.text())
        self.uploader.wait_on_close(self)  # läuft ein Upload: Fortschritt und Restzeit zeigen, warten oder beenden
        self.hide()                       # sofort weg vom Bildschirm; das Aufräumen (Abgleich, Mischer …) läuft danach
        QApplication.processEvents()
        self.voice.shutdown()
        self.playback.stop()
        self.camera_panel.stop_streams()
        self.pausentimer.shutdown()
        if self.presentation_window:
            self.presentation_window.close()
        if self.gallery_window:
            self.gallery_window.close()
        self.sync.shutdown()
        self.remote.shutdown()
        self.uploader.shutdown()
        self.db.close()
        atem.wait_idle()
        event.accept()

    # ------------------------------------------------------------------
    # Pausentimer
    # ------------------------------------------------------------------
    OPEN_BOTTOM_GAP = 14

    def _align_images_field(self) -> None:
        self.side_panel.align_field(self.pausentimer_panel.text_edit)

    def set_compact(self, on: bool, save: bool = True) -> None:
        """Beta: kompakte Ansicht (Suche, Bilder, Audio, Gehörtes, Vorwahl) ein- oder ausschalten; die Wahl bleibt gespeichert."""
        on = bool(on)
        if save:
            app_settings().setValue(KEY_COMPACT, on)
        self._compact = on
        for widget in (self.recording_panel, self.pausentimer_panel, self.gong_button):
            widget.setVisible(not on)
        self.compact_panel.setVisible(on)
        if on:
            self.compact_panel.refresh_books()
            self.compact_panel.sync_listening()
        self._on_pausentimer_toggled(False if on else self.pausentimer_panel.is_open(), force=True)
        self._layout_children()
        self.focus_search(force=True)

    def _on_pausentimer_toggled(self, is_open: bool, force: bool = False):
        if self._compact and not force:
            return                                           # in der kompakten Ansicht bleibt die Fenstergröße fest
        self.side_panel.set_open(is_open)
        extra = self.pausentimer_panel.open_extra_height() + self.OPEN_BOTTOM_GAP if is_open else 0   # Luft unter dem Textfeld
        pos = self.pos()
        self.setFixedHeight(self.COLLAPSED_HEIGHT + extra)
        self.updateGeometry()
        self.move(pos)                                         # Oberkante bleibt, das Fenster wächst nur nach unten
        QTimer.singleShot(0, lambda: self.move(pos))
        if is_open:
            for delay in (80, 300):                               # nach dem Layout (und nach dem Fenster-Resize): Feld exakt auf Höhe des Textfelds
                QTimer.singleShot(delay, self._align_images_field)

    def _apply_announcement_box(self):
        """Ansagen-Feld so groß wie das Textfeld der Pausenfolie (passt sich Jahreszeit und Schriftgröße an)."""
        try:
            from ui.pause_window import announcement_box
            self.pausentimer_panel.set_box(announcement_box())
        except Exception:                                  # nie den Programmstart verhindern
            log.exception("Ansagen-Feld der Pausenfolie nicht lesbar")
            self.pausentimer_panel.set_box(None)
        if hasattr(self, "side_panel"):                  # Fensterhöhe und Bilder-Feld an die neue Feldhöhe anpassen
            if self.pausentimer_panel.is_open():
                self._on_pausentimer_toggled(True)
            QTimer.singleShot(0, lambda: self.side_panel.align_field(self.pausentimer_panel.text_edit))

    def _on_pausentimer_start_clicked(self):
        if self.pausentimer.running:
            self.pausentimer.stop()
        else:
            self.pausentimer_panel.apply_dates(force=True)         # Vorbeigegangenes Datum raus, heutiges → HEUTE
            self.pausentimer.start(self.pausentimer_panel.lines(), self.pausentimer_panel.end_time())
            self._apply_announcement_box()       # beim ersten Start wird die Vorlage evtl. erst übernommen

    # ------------------------------------------------------------------
    # Tastatur & Suche
    # ------------------------------------------------------------------
    def focus_search(self, force: bool = False):
        """Fenster nach vorn; die Suche wird nur angewählt, wenn nicht gerade etwas anderes bedient wird (Ablage,
        Prediger-Feld, Ansagen). ``force`` (Strg/Cmd+S): immer in die Suche springen und den Text markieren."""
        self.activateWindow()
        if force:
            self.search_input.setFocus()
            self.search_input.selectAll()
        else:
            self._focus_search_if_idle()

    def _focus_search_if_idle(self) -> None:
        focused = QApplication.focusWidget()
        if (focused is None or focused is self or focused is self.search_input
                or focused is self.results_list or self.results_list.isAncestorOf(focused)):
            self.search_input.setFocus()

    def eventFilter(self, obj, event):
        if obj is self.title_label and event.type() in (QEvent.Type.Show, QEvent.Type.Hide):
            self.song_card.setVisible(event.type() == QEvent.Type.Show)
        if obj in getattr(self, "_hint_watched", ()) and event.type() in (QEvent.Type.Show, QEvent.Type.Hide):
            QTimer.singleShot(0, self._update_empty_hint)
        if obj is self.search_input and event.type() == QEvent.Type.MouseButtonDblClick:
            self._on_search_double_click()
            return True
        if obj is self.search_input and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Escape:
                self.handle_escape()
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self.add_current_to_plan()
                return True
            if (self.gallery_window is not None and self.gallery_window.isVisible()
                    and key in (Qt.Key.Key_PageDown, Qt.Key.Key_PageUp)):
                self.gallery_window.step(1 if key == Qt.Key.Key_PageDown else -1)
                return True
            if self.results_list.isVisible() and self.results_list.count() > 0:
                row = self.results_list.currentRow()
                if key == Qt.Key.Key_Down:
                    self.results_list.setCurrentRow(min(row + 1, self.results_list.count() - 1))
                    return True
                if key == Qt.Key.Key_Up:
                    self.results_list.setCurrentRow(max(row - 1, 0))
                    return True
        return super().eventFilter(obj, event)

    def _beamer_showing(self) -> bool:
        return (any(win is not None and win.isVisible() for win in (self.presentation_window, self.gallery_window))
                or bool(self.camera_panel.fullscreen_indices()))

    def _on_search_double_click(self):
        """Doppelklick in die Suchzeile: läuft etwas auf dem Beamer, wird nur die Zeile geleert (Bild und Audio bleiben);
        sonst wie das letzte Esc – Suche leeren und Audio entfernen."""
        if self._beamer_showing():
            self.search_input.clear()
            self.prefill_planned_song()
        else:
            self.handle_escape()

    def _on_escape_shortcut(self):
        if self.pausentimer_panel.text_edit.hasFocus():  # beim Tippen der Ansagen nicht die Suche leeren
            return
        self.handle_escape()

    def handle_escape(self):
        """ESC: schließt zuerst das Beamer-Bild bzw. Kamera-Vollbild; sonst (oder bei leerer Suchzeile gleich mit) Audio stoppen und Suche leeren."""
        closed = False
        if self.gallery_window is not None and self.gallery_window.isVisible():
            self.close_gallery()  # Bilder-Galerie liegt oben -> zuerst schließen
            closed = True
        elif self.presentation_window is not None and self.presentation_window.isVisible():
            self.close_presentation()
            closed = True
        elif self.camera_panel.close_all_fullscreen():  # offenes Kamera-Vollbild zuerst schließen
            closed = True

        if closed:
            atem.switch("default")        # der Mischer schaltet beim Schließen zurück, wie beim Schließen im Web
            self.focus_search()
            if self.search_input.text().strip():
                return                    # Suchzeile noch gefüllt: Audio bleibt bis zum nächsten Esc
            # Suchzeile schon leer (z. B. per Doppelklick geleert): Audio geht gleich mit weg

        self.playback.stop()
        self._set_audio_state(self.AUDIO_EMPTY)
        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.search_input.blockSignals(False)
        self._hide_search_list()
        self._last_searched_query = ""
        self.prefill_planned_song()
        self._focus_search_if_idle()

    def refresh_plan_button(self) -> None:
        """Anzahl der vorgemerkten Lieder am Symbol in der Suchzeile aktualisieren."""
        count = len(songplan.get())
        self.plan_action.setIcon(plan_icon(count))
        self.plan_action.setToolTip(plan_tooltip(count))

    def open_song_plan(self) -> None:
        """Liste der vorgemerkten Lieder klappt unter der Suchzeile auf."""
        popup = SongPlanPopup(self.db, self)
        popup.changed.connect(self.refresh_plan_button)
        popup.picked.connect(self._on_plan_song_picked)
        popup.destroyed.connect(lambda *_: self.refresh_plan_button())
        self.song_plan_popup = popup
        popup.show_below(self.search_input)

    def _on_plan_song_picked(self, number: str) -> None:
        self.search_input.setText(number)
        self._on_search_return_pressed()
        self.focus_search()

    def add_current_to_plan(self) -> None:
        """Lied aus der Suchzeile vormerken: der markierte Treffer, sonst die eindeutige Nummer."""
        text = self.search_input.text().strip()
        number = None
        if self.results_list.isVisible() and self.results_list.currentItem() is not None:
            index = self.results_list.currentItem().data(Qt.ItemDataRole.UserRole)
            if index is not None and 0 <= index < len(self._results):
                number = str(self._results[index].nummer)
        elif text:
            songs = self.db.search_songs(text)
            if len(songs) == 1:
                number = str(songs[0].nummer)
        if number is None:
            show_tip("Nicht eindeutig – erst das Lied suchen", self.search_input.mapToGlobal(
                self.search_input.rect().bottomLeft()))
            return
        songs = songplan.get()
        if number.lower() not in [s.lower() for s in songs]:
            songplan.set_songs(songs + [number])
        self.search_input.clear()
        self._hide_search_list()
        self.refresh_plan_button()
        show_tip(f"Nr. {number} vorgemerkt", self.search_input.mapToGlobal(self.search_input.rect().bottomLeft()))

    def prefill_planned_song(self) -> None:
        """Leere Suchzeile: das nächste vorgemerkte Lied eintragen (markiert – wer etwas tippt, ersetzt es).
        Zweimal Enter zeigt es wie gewohnt; erst dann fällt es aus der Liste."""
        if self.search_input.text().strip():
            return
        songs = songplan.get()
        if not songs:
            return
        self.search_input.blockSignals(True)
        self.search_input.setText(songs[0])
        self.search_input.selectAll()
        self.search_input.blockSignals(False)
        self._last_searched_query = ""

    def _on_sync_requested(self, url: str, token: str):
        """„Jetzt abgleichen“ im Einstellungsdialog: Adresse/Token sind schon gespeichert, der Zeitgeber wird gestartet."""
        self.sync.configure()
        self.sync.run_now(url, token)

    def _on_sync_force_requested(self, url: str, token: str):
        """„Alles neu hochladen“ (im Dialog bereits bestätigt): die lokale Datenbank wird der Stand für alle Geräte."""
        self.sync.configure()
        self.sync.run_now(url, token, force=True)

    def _update_title(self):
        """Fenstertitel; im Testmodus (Lieder werden nicht gespeichert) steht das gut sichtbar dabei."""
        suffix = " – Testmodus" if songlog.is_test_mode() else ""
        self.setWindowTitle(f"LiedManager{suffix}")

    def open_settings(self):
        dialog = SettingsDialog(self, updates_available=self.updates.available)
        dialog.update_check_requested.connect(lambda: self.updates.check(manual=True))
        self.updates.status_changed.connect(dialog.set_update_status)
        dialog.sync_requested.connect(self._on_sync_requested)
        dialog.sync_force_requested.connect(self._on_sync_force_requested)
        dialog.set_sync_status(self.sync.status)
        self.sync.status_changed.connect(dialog.set_sync_status)
        dialog.set_site_status(self.remote.site_status)
        dialog.set_upload_status(self.uploader.status)
        self.uploader.status_changed.connect(dialog.set_upload_status)
        self.remote.site_status_changed.connect(dialog.set_site_status)
        accepted = dialog.exec()
        self.remote.site_status_changed.disconnect(dialog.set_site_status)
        self.uploader.status_changed.disconnect(dialog.set_upload_status)
        self.updates.status_changed.disconnect(dialog.set_update_status)
        self.sync.status_changed.disconnect(dialog.set_sync_status)
        if accepted:
            self._update_title()
            self._apply_announcement_box()
            self.camera_panel.update_streams_from_settings()
            self.pill_audio1.setText(self.AUDIO_NAMES[0])
            self.pill_audio2.setText(self.AUDIO_NAMES[1])
            self.playback.apply_output_device()
            self.gong.apply_output_device()
            self._reload_database_if_changed()
            self.sync.configure()
            self.sync.run_now()
            self.remote.configure()
            self.uploader.configure()
            self.voice.configure()
            if app_settings().value(KEY_COMPACT, False, type=bool) != self._compact:
                self.set_compact(not self._compact, save=False)
            elif self._compact:
                self.compact_panel.refresh_books()

    def _reload_database_if_changed(self):
        """Lädt die Datenbank neu, wenn in den Einstellungen eine andere ausgewählt wurde."""
        new_path = resolve_db_path()
        same = os.path.normcase(os.path.abspath(new_path)) == os.path.normcase(os.path.abspath(self.db.db_name))
        if same:
            return
        log.info("Datenbank gewechselt: %s", new_path)
        self.playback.stop()
        self.db.close()
        self.db = DatabaseManager(new_path)

        # alles zurücksetzen, was zum alten Datenbestand gehörte
        self.current_song_summary = None
        self.current_song_full = None
        self._results = []
        self._last_searched_query = ""
        self.results_list.clear()
        self.title_label.hide()
        self._hide_search_list()
        self._set_audio_state(self.AUDIO_EMPTY)
        self.search_input.blockSignals(True)
        self.search_input.clear()
        self.search_input.blockSignals(False)
        self._focus_search_if_idle()

        if not self.db.available:
            QMessageBox.warning(self, "Datenbank fehlt",
                                f"Die ausgewählte Datenbank wurde nicht gefunden:\n{new_path}")

    def _on_search_text_changed(self, text):
        self.add_plan_action.setVisible(bool(text.strip()))
        if not text.strip():
            self._hide_search_list()
            self._last_searched_query = ""

    def _hide_search_list(self):
        self.results_list.hide()
        self.audio_section.show()
        self.recording_panel.show()
        if self.current_song_summary:
            self.title_label.show()

    def _on_search_return_pressed(self):
        text = self.search_input.text().strip()
        if not text:
            return              # leere Suchzeile + Enter: nichts zeigen (sonst erscheint ein schwarzes Beamer-Bild ohne Lied)

        if self.results_list.isVisible() and self.results_list.count() > 0:
            return        # Trefferliste: gewählt wird nur per Doppelklick auf einen Treffer

        if self.current_song_summary is not None and text.lower() == self._last_searched_query:
            self.open_presentation()
            return

        self._execute_search(text)

    def _execute_search(self, text):
        self.results_list.clear()
        self._last_searched_query = text.strip().lower()
        songs = self.db.search_songs(text)

        if not songs:
            self._hide_search_list()
            self._set_audio_state(self.AUDIO_NOTFOUND)
            return

        if len(songs) == 1:
            self._hide_search_list()
            self._load_song(songs[0])
            return

        self._show_song_list(songs)

    def _show_song_list(self, songs):
        """Zeigt mehrere Treffer zur Auswahl (statt eines geladenen Lieds)."""
        self.results_list.clear()
        self._results = songs
        self.title_label.hide()
        self.audio_section.setVisible(False)
        self.recording_panel.setVisible(False)

        for index, song in enumerate(songs):
            label = f"Nr. {song.nummer}"
            if song.titel and song.titel != "None":
                label += f" - {song.titel}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, index)
            self.results_list.addItem(item)

        self.results_list.setCurrentRow(0)
        self.results_list.show()

    def _on_result_clicked(self, item):
        index = item.data(Qt.ItemDataRole.UserRole)
        if index is not None and 0 <= index < len(self._results):
            self._hide_search_list()
            self._load_song(self._results[index])

    def _on_title_clicked(self):
        if self.current_song_summary:
            self._remember_query(self.current_song_summary.nummer)
            self.title_label.show()
            self.audio_section.setVisible(True)
            # Audio-Auswahl wieder anzeigen (z. B. nach Esc) – eine laufende Wiedergabe bleibt unberührt
            if self.current_song_full and self.audio_stack.currentIndex() in (self.AUDIO_EMPTY, self.AUDIO_NOTFOUND):
                self._refresh_audio_section()
            self._focus_search_if_idle()

    def _remember_query(self, nummer):
        """Zeigt die Liednummer im Suchfeld an, ohne eine neue Suche auszulösen."""
        if not nummer:
            return
        self.search_input.blockSignals(True)
        self.search_input.setText(str(nummer))
        self.search_input.blockSignals(False)
        self._last_searched_query = str(nummer).strip().lower()

    # ------------------------------------------------------------------
    # Lied laden / anzeigen
    # ------------------------------------------------------------------
    def _load_song(self, song):
        self.playback.stop()
        self.current_song_summary = song
        self.current_song_full = self.db.get_song_full_data(song.rowid)

        text = f"{song.nummer}"
        if song.titel and song.titel != "None":
            text += f" - {song.titel}"
        self.title_label.setText(text)
        self.title_label.setVisible(bool(text))
        self._refresh_audio_section()
        self.audio_section.setVisible(True)
        self.recording_panel.setVisible(True)
        self._remember_query(song.nummer)
        self._focus_search_if_idle()
        voice_control = getattr(self, "voice", None)
        if voice_control is not None:
            voice_control.on_song_loaded(song)

    # ------------------------------------------------------------------
    # Bilder-Ablage (Drag & Drop) und Beamer-Galerie
    # ------------------------------------------------------------------
    def add_images(self, paths):
        """Bilder (oder Ordner voller Bilder) in die Ablage legen und auf den Reiter „Bilder“ wechseln."""
        try:
            added, failed = self.images_panel.add_paths(paths)
        except Exception as exc:                          # nie stillschweigend scheitern
            log.exception("Bilder konnten nicht hinzugefügt werden")
            QMessageBox.warning(self, "Bilder", f"Die Bilder konnten nicht hinzugefügt werden:\n{exc}")
            return
        if added:
            self.side_panel.show_tab(TAB_IMAGES)
        if failed:
            names = "\n".join(f"• {name}" for name in failed[:8])
            if len(failed) > 8:
                names += f"\n… und {len(failed) - 8} weitere"
            QMessageBox.warning(self, "Bilder", f"Diese Dateien konnten nicht als Bild gelesen werden:\n\n{names}")

    def _open_media(self, row):
        """Doppelklick in der Ablage: Musik startet für sich (ohne Bild), Bilder und Videos gehen auf den Beamer."""
        paths = self.images_panel.paths()
        if 0 <= row < len(paths) and media_kinds.kind_of(paths[row]) == "audio":
            if self.gallery_window is not None and self.gallery_window.isVisible():
                self.gallery_window.play_audio_at(row)   # Folge läuft schon: Bild bleibt, Lied startet (auch erneut)
            else:
                self.audio_deck.start(paths[row])
            return
        self.open_gallery(row)

    def _on_deck_state(self, state):
        if self.gallery_window is None or not self.gallery_window.isVisible():
            self.images_panel.set_audio_state(state)

    def _media_control(self, name, *args):
        if self.gallery_window is not None and self.gallery_window.isVisible():
            getattr(self.gallery_window, name)(*args)
            return
        deck_name = {"audio_toggle": "toggle", "audio_stop": "stop", "audio_seek": "seek"}[name]
        getattr(self.audio_deck, deck_name)(*args)

    def open_gallery(self, start_index=0):
        """Zeigt die abgelegten Bilder ab ``start_index`` auf dem Beamer (dort per Klick weiter, Button zum Schließen)."""
        paths = self.images_panel.paths()
        if not paths:
            return
        atem.switch("presentation")
        screen_index = beamer_screen_index()
        running = self.gallery_window
        if (running is not None and running.isVisible()
                and sorted(running._paths) == sorted(paths)):
            if list(running._paths) != paths:
                running.reorder(paths)
            running.goto(start_index)             # die laufende Folge bleibt: Musik läuft weiter, nur das Bild wechselt
            self.images_panel.select_row(start_index)
            return
        self.close_beamer_windows()      # neues Bild ersetzt alles, was vorher auf dem Beamer war
        self.gallery_window = GalleryWindow(paths, start_index, screen_index, main_window=self, audio_deck=self.audio_deck)
        self.gallery_window.audio_state.connect(self.images_panel.set_audio_state)
        self.gallery_window.close_requested.connect(self._on_gallery_close_requested)
        self.gallery_window.index_changed.connect(self.images_panel.select_row)   # heller Rahmen folgt dem Beamer
        self.images_panel.select_row(start_index)
        self.gallery_window.show_on_target_screen()

    def close_presentation(self):
        if self.presentation_window is not None:
            window, self.presentation_window = self.presentation_window, None
            window.close()

    def close_beamer_windows(self, keep=None):
        """Schließt alles, was gerade auf dem Beamer-Bildschirm steht (Lied, Bilder-Galerie, Kamera-Vollbild).

        ``keep``: "presentation", "gallery" oder "camera" – das, was gleich neu angezeigt wird und deshalb bleibt.
        """
        was_showing = (any(w is not None and w.isVisible() for w in (self.presentation_window, self.gallery_window))
                       or bool(self.camera_panel.fullscreen_indices()))
        if keep != "presentation":
            self.close_presentation()
        if keep != "gallery":
            self.close_gallery()
        if keep != "camera":
            self.camera_panel.close_all_fullscreen()
        if keep is None and was_showing:
            atem.switch("default")        # Beamer ist leer: Mischer zurück auf den Standardkanal

    def close_gallery(self):
        self.images_panel.set_audio_state(self.audio_deck.current_state())   # Musik läuft nach den Bildern weiter
        if self.gallery_window is not None:
            window, self.gallery_window = self.gallery_window, None
            window.close()
            window.deleteLater()

    def _on_gallery_close_requested(self):
        self.close_gallery()
        self.focus_search()

    def open_presentation(self):
        if not self.current_song_full:
            return

        voice_control = getattr(self, "voice", None)
        if voice_control is not None:
            voice_control.on_presented()
        atem.switch("presentation")
        if self.current_song_summary is not None:
            songlog.record(self.current_song_summary.nummer, self.current_song_summary.titel)
            if songplan.shown(self.current_song_summary.nummer):    # vorgemerktes Lied war auf dem Beamer: nächstes folgt
                self.refresh_plan_button()
        screen_index = beamer_screen_index()
        self.close_beamer_windows(keep="presentation")   # Galerie und Kamera-Vollbild weichen dem Lied

        if self.presentation_window is None:
            self.presentation_window = ImagePresentationWindow(
                self.current_song_full, screen_index, main_window=self
            )
        else:
            self.presentation_window.target_screen_index = screen_index
            self.presentation_window.main_window = self
            self.presentation_window.load_song(self.current_song_full)

        self.presentation_window.show_on_target_screen()

    # ------------------------------------------------------------------
    # Audio-Bereich
    # ------------------------------------------------------------------
    AUDIO_COLUMN = 6          # Datensatz-Spalte des Lieder-Audios: audio2 (audio1 wird nicht mehr verwendet)

    def _audio_blob(self, slot_index):
        idx = self.AUDIO_COLUMN          # es gibt nur noch ein Audio; die Nummer des Platzes spielt keine Rolle mehr
        if not self.current_song_full or idx >= len(self.current_song_full):
            return None
        data = self.current_song_full[idx]
        return data if data and isinstance(data, (bytes, bytearray)) else None

    def _refresh_audio_section(self):
        self._update_empty_hint()
        if not self.current_song_full:
            self._set_audio_state(self.AUDIO_EMPTY)
            return

        has1 = self._audio_blob(0) is not None
        self.pill_audio1.setVisible(has1)                    # es wird nur noch Audio 1 verwendet
        self.pill_audio2.setVisible(False)
        self.no_audio_label.setVisible(not has1)
        self.pill_audio1.setChecked(False)
        self.pill_audio2.setChecked(False)
        self._set_audio_state(self.AUDIO_SELECT)

    def _set_audio_state(self, index):
        self.audio_stack.setCurrentIndex(index)

    def _play_audio_slot(self, slot_index):
        data = self._audio_blob(slot_index)
        if data is None:
            return
        self.player_panel.set_track_name(self.AUDIO_NAMES[slot_index])
        self.playback.play_bytes(data)
        self._set_audio_state(self.AUDIO_PLAYER)

    def _stop_playback(self):
        self.playback.stop()
        if self.current_song_full:
            self._refresh_audio_section()
        else:
            self._set_audio_state(self.AUDIO_EMPTY)
