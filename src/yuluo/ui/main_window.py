"""The YuLuo main window: four quiet pages, the slim voice bar and tray integration."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..config import LANGUAGES, OUTPUT_MODES, THEMES
from ..controller import AppController
from ..i18n import UI_LANGUAGES, current_language, normalize_language, output_label, recognition_label, set_language, tr
from ..paths import AppPaths
from ..playback import PlaybackError, WavPlayer
from ..postprocess import parse_hotwords, parse_rules
from ..recordings import build_history_rows, scan_recordings
from ..trigger_spec import (
    TRIGGER_PRESETS,
    is_preset,
    trigger_label,
)
from . import theme
from .hud import Hud
from .widgets import HistoryItem, NavButton, ToggleSwitch, Toast, TriggerChip, VoiceBar

log = logging.getLogger(__name__)

# Sidebar order is also the stack order.  Voice settings is the first screen.
PAGE_KEYS = ("settings", "history", "hotwords", "about")
STATE_KEYS = ("ready", "listening", "recognizing", "loading", "error", "paused", "unloaded", "stopped")
_STATE_DOTS = {
    "ready": "primary",
    "listening": "voice_listening_ink",
    "recognizing": "muted",
    "loading": "faint",
    "error": "primary",
    "paused": "faint",
    "unloaded": "faint",
    "stopped": "faint",
}
_LANGUAGE_NAMES = {"zh": "简体中文", "en": "English"}


def _hline() -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setObjectName("hline")
    line.setStyleSheet(f"background:{theme.COLORS['border']}; border:none;")
    return line


def _label(text: str = "", object_name: str = "", wrap: bool = False) -> QLabel:
    label = QLabel(text)
    if object_name:
        label.setObjectName(object_name)
    if wrap:
        label.setWordWrap(True)
    return label


def _guide_rows(rows: list[tuple[str, str]]) -> QFrame:
    """Compact, aligned usage rows for the hotword and rule editors."""
    box = QFrame()
    box.setObjectName("guidePanel")
    grid = QGridLayout(box)
    grid.setContentsMargins(12, 9, 12, 9)
    grid.setHorizontalSpacing(8)
    grid.setVerticalSpacing(4)
    grid.setColumnStretch(1, 1)
    for index, (tag, text) in enumerate(rows):
        marker = _label(tag, "guideLabel")
        marker.setFixedWidth(58 if current_language() == "en" else 32)
        marker.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        body = _label(text, "guideText")
        body.setTextFormat(Qt.TextFormat.PlainText)
        grid.addWidget(marker, index, 0)
        grid.addWidget(body, index, 1)
    return box


def _button(
    text: str,
    object_name: str,
    icon_name: str = "",
    icon_color: str = "",
    tooltip: str = "",
) -> QPushButton:
    btn = QPushButton(text)
    btn.setObjectName(object_name)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    if icon_name:
        color = icon_color or theme.COLORS["secondary"]
        btn.setIcon(theme.icon(icon_name, color, 16))
        btn.setIconSize(QSize(16, 16))
    if tooltip:
        btn.setToolTip(tooltip)
    return btn


class MainWindow(QMainWindow):
    def __init__(self, controller: AppController, paths: AppPaths) -> None:
        super().__init__()
        self.c = controller
        self.paths = paths
        initial = controller.config
        set_language(normalize_language(initial.ui_language) or "zh")
        theme.set_theme(initial.theme if initial.theme in THEMES else "light")
        self._ui_language = current_language()
        self._ui_theme = theme.current_theme()
        self._quitting = False
        self._tray_hint_shown = False
        self._syncing = False
        self._capturing_trigger = False
        self._custom_rendered: tuple[str, ...] | None = None
        self._custom_before_capture: tuple[str, ...] = ()
        self._current_page = 0
        self._playing_path: str | None = None
        self._open_audio_button: QPushButton | None = None
        self._tray: QSystemTrayIcon | None = None
        self._tray_menu: QMenu | None = None
        self._tray_toggle: QAction | None = None
        self._tray_recent: QAction | None = None
        self._prefs_scheduled = False
        self.history_rows: list[HistoryItem] = []

        self._apply_app_style()
        self.setWindowIcon(theme.brand_icon())
        self.resize(1140, 770)
        self.setMinimumSize(1000, 680)

        self._hud = Hud(controller)
        self._hud.set_enabled(bool(initial.show_hud))
        self._player = WavPlayer(self)
        self._player.finished.connect(self._on_playback_finished)
        self._meter_timer = QTimer(self)
        self._meter_timer.setInterval(40)
        self._meter_timer.timeout.connect(self._update_meter)

        self._build_interface()

        controller.state_changed.connect(self._on_state_changed)
        controller.error_changed.connect(self._on_error_changed)
        controller.notice.connect(self._on_notice)
        controller.result_ready.connect(self._on_result)
        controller.history_changed.connect(self._rebuild_history)
        controller.config_changed.connect(self._on_config_changed)
        controller.bridge.captured.connect(self._on_trigger_captured)
        controller.bridge.capture_cancelled.connect(self._on_trigger_capture_cancelled)

        self._build_tray()
        self._render_state(controller.current_state())

    def _apply_app_style(self) -> None:
        app = QApplication.instance()
        if app is not None:
            app.setFont(theme.ui_font(10))
            app.setStyleSheet(theme.stylesheet())
        self.setWindowTitle(tr("brand.window_title"))

    def _build_interface(self) -> None:
        """Build every visible widget from the active language and theme."""
        self._custom_rendered = None
        self._trigger_buttons = {}
        self._custom_trigger_buttons = {}
        self._open_audio_button = None
        self._capturing_trigger = False
        root = QFrame()
        root.setObjectName("root")
        self.setCentralWidget(root)
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        root_layout.addWidget(self._build_sidebar())

        self._content = QWidget()
        content_layout = QVBoxLayout(self._content)
        content_layout.setContentsMargins(24, 18, 24, 18)
        content_layout.setSpacing(12)
        content_layout.addLayout(self._build_header())
        content_layout.addWidget(self._build_error_banner())
        self.stack = QStackedWidget()
        # Four pages only: settings first (also the default), then history, rules, about.
        self.stack.addWidget(self._build_settings_page())
        self.stack.addWidget(self._build_history_page())
        self.stack.addWidget(self._build_hotword_page())
        self.stack.addWidget(self._build_about_page())
        content_layout.addWidget(self.stack, 1)
        root_layout.addWidget(self._content, 1)

        self._toast = Toast(root)
        self._load_config_into_ui()
        self._rebuild_history()
        self._select_page(self._current_page)
        self._render_state(self.c.current_state())

    # ======================================================================
    # Sidebar
    # ======================================================================
    def _build_sidebar(self) -> QFrame:
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(208 if self._ui_language == "en" else 184)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(4)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        mark = QLabel()
        mark.setPixmap(theme.logo_pixmap(38, 2.0))
        mark.setFixedSize(38, 38)
        brand.addWidget(mark)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(_label(tr("brand.name"), "brandTitle"))
        brand_sub = f"YULUO · {tr('brand.sub')}" if self._ui_language == "zh" else tr("brand.sub")
        names.addWidget(_label(brand_sub, "brandSub"))
        brand.addLayout(names, 1)
        layout.addLayout(brand)
        layout.addSpacing(26)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: list[NavButton] = []
        nav_specs = [
            ("nav.settings", "sliders"),
            ("nav.history", "history"),
            ("nav.hotwords", "hotword"),
            ("nav.about", "info"),
        ]
        for index, (text_key, icon_name) in enumerate(nav_specs):
            # A single ampersand is a Qt shortcut marker; draw it literally.
            btn = NavButton(tr(text_key).replace("&", "&&"), icon_name)
            btn.setObjectName("navButton")
            self._nav_group.addButton(btn, index)
            self._nav_buttons.append(btn)
            layout.addWidget(btn)
        self._nav_group.idClicked.connect(self._select_page)
        layout.addStretch(1)

        line = QFrame()
        line.setObjectName("sidebarLine")
        line.setFixedHeight(1)
        layout.addWidget(line)
        layout.addSpacing(8)
        layout.addWidget(_label(tr("sidebar.local"), "sideFooterStrong"))
        layout.addWidget(_label(tr("sidebar.offline"), "sideFooter"))
        layout.addWidget(_label(f"v{__version__}", "sideFooter"))
        return side

    # ======================================================================
    # Header / error banner
    # ======================================================================
    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(12)
        titles = QVBoxLayout()
        titles.setSpacing(1)
        self.page_title = _label(tr("page.settings.title"), "pageTitle")
        self.page_subtitle = _label("", "pageSubtitle", wrap=True)
        titles.addWidget(self.page_title)
        titles.addWidget(self.page_subtitle)
        header.addLayout(titles, 1)

        pill = QFrame()
        self._pill = pill
        pill.setObjectName("statusPill")
        pill.setFixedHeight(28)
        pill_layout = QHBoxLayout(pill)
        pill_layout.setContentsMargins(10, 0, 11, 0)
        pill_layout.setSpacing(6)
        self._pill_dot = QLabel()
        self._pill_dot.setFixedSize(6, 6)
        self._pill_text = _label(tr("status.ready"), "statusPillText")
        pill_layout.addWidget(self._pill_dot)
        pill_layout.addWidget(self._pill_text)
        header.addWidget(pill, 0, Qt.AlignmentFlag.AlignVCenter)
        return header

    def _build_error_banner(self) -> QFrame:
        self._error_banner = QFrame()
        self._error_banner.setObjectName("errorBanner")
        layout = QHBoxLayout(self._error_banner)
        layout.setContentsMargins(12, 9, 10, 9)
        layout.setSpacing(10)
        icon = QLabel()
        icon.setPixmap(theme.icon_pixmap("info", theme.COLORS["secondary"], 19, 2.0))
        icon.setFixedSize(19, 19)
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addWidget(_label(tr("error.title"), "errorTitle"))
        self._error_body = _label("", "errorBody", wrap=True)
        self._error_body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        texts.addWidget(self._error_body)
        layout.addLayout(texts, 1)
        retry = _button(tr("error.retry"), "secondaryButton", "refresh")
        retry.clicked.connect(self._retry_engine)
        layout.addWidget(retry, 0, Qt.AlignmentFlag.AlignVCenter)
        self._error_banner.hide()
        return self._error_banner

    # ======================================================================
    # History page (compact list; the latest result lives at its top)
    # ======================================================================
    def _build_history_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._history_host = QWidget()
        self._history_layout = QVBoxLayout(self._history_host)
        self._history_layout.setContentsMargins(0, 0, 6, 4)
        self._history_layout.setSpacing(6)
        scroll.setWidget(self._history_host)
        layout.addWidget(scroll, 1)
        return page

    def _rebuild_history(self) -> None:
        self._stop_playback()
        while self._history_layout.count():
            item = self._history_layout.takeAt(0)
            if item.widget():
                old = item.widget()
                # Detach immediately so quick consecutive rebuilds never leave
                # a stale row or empty hint painted underneath the new list.
                old.hide()
                old.setParent(None)
                old.deleteLater()
        self.history_rows = []
        rows = build_history_rows(
            list(self.c.config.history),
            scan_recordings(self.paths.audio_dir),
        )
        if not rows:
            empty = _label(tr("history.empty"), "emptyState")
            empty.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            self._history_layout.addWidget(empty)
            self._history_layout.addStretch(1)
            return
        for data in rows:
            row = HistoryItem(
                data.entry,
                latest=data.latest,
                recording=data.recording,
                playing=False,
            )
            row.copy_requested.connect(self._copy_text)
            row.redeliver_requested.connect(self._redeliver)
            row.play_requested.connect(self._toggle_playback)
            self.history_rows.append(row)
            self._history_layout.addWidget(row)
        self._history_layout.addStretch(1)

    def _on_playback_finished(self, path: str) -> None:
        if self._playing_path != path:
            return
        self._playing_path = None
        self._sync_playback_buttons()

    def _sync_playback_buttons(self) -> None:
        for row in self.history_rows:
            row.set_playing(row.audio_path is not None and row.audio_path == self._playing_path)

    def _stop_playback(self) -> None:
        had_playback = self._playing_path is not None
        self._playing_path = None
        self._player.stop()
        if had_playback:
            self._sync_playback_buttons()

    def _toggle_playback(self, path: str, duration: float) -> None:
        if not path:
            return
        if self._playing_path == path:
            self._stop_playback()
            return
        self._stop_playback()
        try:
            self._player.play(path, duration)
        except PlaybackError as exc:
            log.warning("录音播放失败: %s", exc)
            self._toast.show_message(tr("history.playback_failed"), "error", 3200)
            self._rebuild_history()
            return
        self._playing_path = path
        self._sync_playback_buttons()

    # ======================================================================
    # Hotwords & rules page
    # ======================================================================
    def _build_hotword_page(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget()
        layout = QHBoxLayout(host)
        layout.setContentsMargins(0, 0, 6, 4)
        layout.setSpacing(12)

        # hotwords card
        hot_card = QFrame()
        hot_card.setObjectName("card")
        hot = QVBoxLayout(hot_card)
        hot.setContentsMargins(18, 16, 18, 14)
        hot.setSpacing(7)
        hot.addWidget(_label(tr("hotword.title"), "cardHeading"))
        hot.addWidget(_label(tr("hotword.subtitle"), "muted"))
        hot.addWidget(
            _guide_rows(
                [
                    (tr("hotword.guide.format.label"), tr("hotword.guide.format.value")),
                    (tr("hotword.guide.variant.label"), tr("hotword.guide.variant.value")),
                    (tr("hotword.guide.note.label"), tr("hotword.guide.note.value")),
                    (tr("hotword.guide.limit.label"), tr("hotword.guide.limit.value")),
                ]
            )
        )
        self.hot_editor = QPlainTextEdit()
        self.hot_editor.setPlaceholderText(tr("hotword.placeholder"))
        self.hot_editor.setMinimumHeight(180)
        self.hot_editor.setTabChangesFocus(True)
        hot.addWidget(self.hot_editor, 1)
        hot_footer = QHBoxLayout()
        hot_footer.setSpacing(10)
        hot_footer.addWidget(_label(tr("hotword.footer"), "faint"), 0, Qt.AlignmentFlag.AlignVCenter)
        hot_footer.addStretch(1)
        hot_save = _button(tr("hotword.save"), "primaryButton", "check", theme.COLORS["on_primary"])
        hot_save.clicked.connect(self._save_hotwords)
        hot_footer.addWidget(hot_save)
        hot.addLayout(hot_footer)
        layout.addWidget(hot_card, 1)

        # rules card
        rule_card = QFrame()
        rule_card.setObjectName("card")
        rule = QVBoxLayout(rule_card)
        rule.setContentsMargins(18, 16, 18, 14)
        rule.setSpacing(7)
        rule.addWidget(_label(tr("rule.title"), "cardHeading"))
        rule.addWidget(_label(tr("rule.subtitle"), "muted"))
        rule.addWidget(
            _guide_rows(
                [
                    (tr("rule.guide.format.label"), tr("rule.guide.format.value")),
                    (tr("rule.guide.order.label"), tr("rule.guide.order.value")),
                    (tr("rule.guide.regex.label"), tr("rule.guide.regex.value")),
                    (tr("rule.guide.note.label"), tr("rule.guide.note.value")),
                ]
            )
        )
        self.rule_editor = QPlainTextEdit()
        self.rule_editor.setPlaceholderText(tr("rule.placeholder"))
        self.rule_editor.setMinimumHeight(180)
        self.rule_editor.setTabChangesFocus(True)
        rule.addWidget(self.rule_editor, 1)
        rule_footer = QHBoxLayout()
        rule_footer.setSpacing(10)
        rule_footer.addWidget(_label(tr("rule.footer"), "faint"), 0, Qt.AlignmentFlag.AlignVCenter)
        rule_footer.addStretch(1)
        rule_save = _button(tr("rule.save"), "primaryButton", "check", theme.COLORS["on_primary"])
        rule_save.clicked.connect(self._save_rules)
        rule_footer.addWidget(rule_save)
        rule.addLayout(rule_footer)
        layout.addWidget(rule_card, 1)
        scroll.setWidget(host)
        outer.addWidget(scroll, 1)
        return page

    def _save_hotwords(self) -> None:
        text = self.hot_editor.toPlainText()
        try:
            self.c.apply_hotwords(text)
        except Exception as exc:
            log.exception("保存热词失败")
            self._toast.show_message(tr("hotword.save_failed", error=exc), "error", 4200)
            return
        # Normalise what the corrector actually accepted (comments/duplicates are skipped).
        plain_lines = [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]
        self._toast.show_message(tr("hotword.saved", count=len(plain_lines)), "success")

    def _save_rules(self) -> None:
        text = self.rule_editor.toPlainText()
        try:
            self.c.apply_rules(text)
        except Exception as exc:
            log.exception("保存规则失败")
            self._toast.show_message(tr("rule.save_failed", error=exc), "error", 4200)
            return
        accepted = []
        for line in parse_rules(text):
            parts = line.split(" = ")
            if len(parts) == 2:
                accepted.append(line)
        self._toast.show_message(tr("rule.saved", count=len(accepted)), "success")

    # ======================================================================
    # Settings page (default first screen): slim voice bar at the very top
    # ======================================================================
    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 6, 4)
        layout.setSpacing(10)

        # --- slim horizontal voice bar replaces the former big orb ---
        self.voice_bar = VoiceBar()
        self.voice_bar.hold_started.connect(self.c.begin_recording)
        self.voice_bar.hold_ended.connect(self.c.end_recording)
        layout.addWidget(self.voice_bar)

        # --- language & appearance: one compact card between the voice bar and wake key ---
        appearance_card = QFrame()
        appearance_card.setObjectName("card")
        appearance = QVBoxLayout(appearance_card)
        appearance.setContentsMargins(18, 11, 18, 12)
        appearance.setSpacing(8)
        appearance.addWidget(_label(tr("settings.appearance.title"), "cardTitle"))
        appearance_grid = QGridLayout()
        appearance_grid.setContentsMargins(0, 0, 0, 0)
        appearance_grid.setHorizontalSpacing(14)
        appearance_grid.setVerticalSpacing(8)
        row_label_width = 132 if self._ui_language == "en" else 76

        lang_label = _label(tr("settings.appearance.language"), "triggerLabel")
        lang_label.setFixedWidth(row_label_width)
        lang_row = QHBoxLayout()
        lang_row.setContentsMargins(0, 0, 0, 0)
        lang_row.setSpacing(6)
        self._ui_language_group = QButtonGroup(self)
        self._ui_language_group.setExclusive(True)
        self._ui_language_buttons: dict[str, QPushButton] = {}
        for key in UI_LANGUAGES:
            btn = QPushButton(_LANGUAGE_NAMES[key])
            btn.setObjectName("chipButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("prefKey", key)
            btn.setToolTip(tr("settings.appearance.language_tip"))
            btn.clicked.connect(lambda checked=False, k=key: self._on_ui_language_clicked(k))
            self._ui_language_group.addButton(btn)
            self._ui_language_buttons[key] = btn
            lang_row.addWidget(btn)
        lang_row.addStretch(1)
        appearance_grid.addWidget(lang_label, 0, 0, Qt.AlignmentFlag.AlignVCenter)
        appearance_grid.addLayout(lang_row, 0, 1)

        bg_label = _label(tr("settings.appearance.background"), "triggerLabel")
        bg_label.setFixedWidth(row_label_width)
        bg_row = QHBoxLayout()
        bg_row.setContentsMargins(0, 0, 0, 0)
        bg_row.setSpacing(6)
        self._theme_group = QButtonGroup(self)
        self._theme_group.setExclusive(True)
        self._theme_palette_buttons: dict[str, QPushButton] = {}
        for key in THEMES:
            btn = QPushButton(tr(f"theme.{key}"))
            btn.setObjectName("chipButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("prefKey", key)
            btn.setToolTip(tr("settings.appearance.background_tip"))
            btn.clicked.connect(lambda checked=False, k=key: self._on_theme_clicked(k))
            self._theme_group.addButton(btn)
            self._theme_palette_buttons[key] = btn
            bg_row.addWidget(btn)
        bg_row.addStretch(1)
        appearance_grid.addWidget(bg_label, 1, 0, Qt.AlignmentFlag.AlignVCenter)
        appearance_grid.addLayout(bg_row, 1, 1)
        appearance_grid.setColumnStretch(1, 1)
        appearance.addLayout(appearance_grid)
        layout.addWidget(appearance_card)

        # --- input card ---
        input_card = QFrame()
        input_card.setObjectName("card")
        form = QVBoxLayout(input_card)
        form.setContentsMargins(18, 14, 18, 14)
        form.setSpacing(12)

        # Trigger chips: presets on the first row; saved custom keys + a square
        # add button on the second. Only the active key is black.
        trigger_block = QVBoxLayout()
        trigger_block.setSpacing(6)
        trigger_block.addWidget(_label(tr("settings.trigger.title"), "cardTitle"))
        self._preset_row_widget = QWidget()
        chip_row = QHBoxLayout(self._preset_row_widget)
        chip_row.setContentsMargins(0, 0, 0, 0)
        chip_row.setSpacing(6)
        self._trigger_group = QButtonGroup(self)
        self._trigger_group.setExclusive(True)
        self._trigger_buttons: dict[str, QPushButton] = {}
        for key in TRIGGER_PRESETS:
            label_text = trigger_label(key)
            btn = QPushButton(label_text)
            btn.setObjectName("chipButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("triggerKey", key)
            btn.clicked.connect(lambda checked=False, k=key: self._on_trigger_clicked(k))
            self._trigger_group.addButton(btn)
            self._trigger_buttons[key] = btn
            chip_row.addWidget(btn)
        chip_row.addStretch(1)
        trigger_block.addWidget(self._preset_row_widget)

        self._custom_row_widget = QWidget()
        custom_row = QHBoxLayout(self._custom_row_widget)
        custom_row.setContentsMargins(0, 0, 0, 0)
        custom_row.setSpacing(6)
        custom_label = _label(tr("settings.trigger.custom"), "triggerLabel")
        custom_row.addWidget(custom_label, 0, Qt.AlignmentFlag.AlignVCenter)
        self._custom_chip_layout = QHBoxLayout()
        self._custom_chip_layout.setContentsMargins(0, 0, 0, 0)
        self._custom_chip_layout.setSpacing(6)
        custom_row.addLayout(self._custom_chip_layout)
        self._custom_trigger_buttons: dict[str, TriggerChip] = {}
        self._add_trigger_button = QPushButton("+")
        self._add_trigger_button.setObjectName("addTriggerButton")
        self._add_trigger_button.setCheckable(True)
        self._add_trigger_button.setFixedSize(30, 30)
        self._add_trigger_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_trigger_button.setToolTip(tr("settings.trigger.add_tip"))
        self._add_trigger_button.setAccessibleName(tr("settings.trigger.add_tip"))
        self._add_trigger_button.clicked.connect(self._on_add_trigger_clicked)
        self._custom_chip_layout.addWidget(self._add_trigger_button)
        self._trigger_hint = _label(tr("settings.trigger.capture_hint"), "triggerHint")
        self._trigger_hint.setVisible(False)
        custom_row.addWidget(self._trigger_hint, 0, Qt.AlignmentFlag.AlignVCenter)
        custom_row.addStretch(1)
        trigger_block.addWidget(self._custom_row_widget)
        form.addLayout(trigger_block)
        form.addWidget(_hline())

        # language + output
        two_cols = QHBoxLayout()
        two_cols.setSpacing(28)
        lang_col = QVBoxLayout()
        lang_col.setSpacing(5)
        lang_col.addWidget(_label(tr("settings.recognition.title"), "cardTitle"))
        self._language_combo = QComboBox()
        for key in LANGUAGES:
            self._language_combo.addItem(recognition_label(key, self._ui_language), key)
        self._language_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self._language_combo.setToolTip(tr("settings.recognition.tip"))
        self._language_combo.currentIndexChanged.connect(self._on_language_changed)
        lang_col.addWidget(self._language_combo, 0, Qt.AlignmentFlag.AlignLeft)
        two_cols.addLayout(lang_col, 1)

        mode_col = QVBoxLayout()
        mode_col.setSpacing(5)
        mode_col.addWidget(_label(tr("settings.output.title"), "cardTitle"))
        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)
        self._mode_buttons: dict[str, QPushButton] = {}
        for key in OUTPUT_MODES:
            label_text = output_label(key, self._ui_language)
            btn = QPushButton(label_text)
            btn.setObjectName("chipButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(tr("settings.output.direct_tip") if key == "direct" else tr("settings.output.paste_tip"))
            btn.clicked.connect(lambda checked=False, k=key: self._on_mode_clicked(k))
            self._mode_group.addButton(btn)
            self._mode_buttons[key] = btn
            mode_row.addWidget(btn)
        mode_row.addStretch(1)
        mode_col.addLayout(mode_row)
        two_cols.addLayout(mode_col, 1)
        form.addLayout(two_cols)
        layout.addWidget(input_card)

        # --- behavior card ---
        behavior_card = QFrame()
        behavior_card.setObjectName("card")
        behavior = QVBoxLayout(behavior_card)
        behavior.setContentsMargins(18, 12, 18, 12)
        behavior.setSpacing(7)
        behavior.addWidget(_label(tr("behavior.title"), "cardTitle"))
        self._toggles: dict[str, ToggleSwitch] = {}
        toggle_specs = [
            ("strip_end_punctuation", tr("behavior.strip.title"), tr("behavior.strip.desc")),
            ("save_records", tr("behavior.records.title"), tr("behavior.records.desc")),
            ("save_audio", tr("behavior.audio.title"), tr("behavior.audio.desc")),
            ("show_hud", tr("behavior.hud.title"), tr("behavior.hud.desc")),
        ]
        for index, (key, title, desc) in enumerate(toggle_specs):
            if index > 0:
                behavior.addWidget(_hline())
            row = QHBoxLayout()
            row.setSpacing(12)
            text_col = QVBoxLayout()
            text_col.setSpacing(1)
            text_col.addWidget(_label(title, "cardTitle"))
            text_col.addWidget(_label(desc, "muted", wrap=True))
            row.addLayout(text_col, 1)
            if key == "save_audio":
                self._open_audio_button = _button(tr("behavior.open_audio"), "secondaryButton", "folder")
                self._open_audio_button.setToolTip(tr("behavior.open_audio_tip"))
                self._open_audio_button.clicked.connect(self._open_audio_dir)
                row.addWidget(self._open_audio_button, 0, Qt.AlignmentFlag.AlignVCenter)
            toggle = ToggleSwitch()
            toggle.setToolTip(tr("behavior.toggle_tip", title=title, desc=desc))
            toggle.toggled.connect(lambda checked, k=key: self._on_toggle_changed(k, checked))
            self._toggles[key] = toggle
            row.addWidget(toggle, 0, Qt.AlignmentFlag.AlignVCenter)
            behavior.addLayout(row)
        layout.addWidget(behavior_card)

        layout.addStretch(1)
        scroll.setWidget(host)
        outer.addWidget(scroll, 1)
        return page

    # ======================================================================
    # About page (one compact monochrome information page)
    # ======================================================================
    def _build_about_page(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget()
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 6, 4)
        layout.setSpacing(10)

        hero = QFrame()
        hero.setObjectName("card")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(20, 16, 20, 16)
        hero_layout.setSpacing(12)
        top = QHBoxLayout()
        top.setSpacing(14)
        mark = QLabel()
        mark.setPixmap(theme.logo_pixmap(64, 2.0))
        mark.setFixedSize(64, 64)
        top.addWidget(mark, 0, Qt.AlignmentFlag.AlignTop)
        titles = QVBoxLayout()
        titles.setSpacing(3)
        name_row = QHBoxLayout()
        name_row.setSpacing(8)
        name = _label(tr("about.name"), "aboutName")
        name_row.addWidget(name)
        version_chip = _label(f"v{__version__}", "chip")
        name_row.addWidget(version_chip, 0, Qt.AlignmentFlag.AlignVCenter)
        name_row.addStretch(1)
        titles.addLayout(name_row)
        titles.addWidget(_label(tr("about.tagline"), "aboutTagline"))
        intro = _label(tr("about.intro"), "muted", wrap=True)
        titles.addWidget(intro)
        top.addLayout(titles, 1)
        hero_layout.addLayout(top)
        hero_layout.addWidget(_hline())

        features = QHBoxLayout()
        features.setSpacing(20)
        for icon_name, title in [
            ("shield", tr("about.feature.local")),
            ("wave", tr("about.feature.process")),
            ("spark", tr("about.feature.words")),
        ]:
            item = QHBoxLayout()
            item.setSpacing(6)
            badge = QLabel()
            badge.setPixmap(theme.icon_pixmap(icon_name, theme.COLORS["secondary"], 17, 2.0))
            badge.setFixedSize(17, 17)
            item.addWidget(badge)
            item.addWidget(_label(title, "featureLabel"))
            item.addStretch(1)
            features.addLayout(item, 1)
        hero_layout.addLayout(features)
        layout.addWidget(hero)

        # data paths
        info_card = QFrame()
        info_card.setObjectName("card")
        info_layout = QVBoxLayout(info_card)
        info_layout.setContentsMargins(18, 12, 18, 12)
        info_layout.setSpacing(6)
        info_layout.addWidget(_label(tr("about.files"), "cardTitle"))
        data_row = self._path_row(tr("about.data"), self.paths.data_dir, self._open_data_dir)
        info_layout.addWidget(data_row)
        info_layout.addWidget(_hline())
        model_row = self._path_row(tr("about.model"), self.paths.models_dir, self._open_models_dir)
        info_layout.addWidget(model_row)
        layout.addWidget(info_card)

        # Credits: keep both projects explicit so it is clear what each one is.
        credit_card = QFrame()
        credit_card.setObjectName("card")
        credit_layout = QVBoxLayout(credit_card)
        credit_layout.setContentsMargins(18, 12, 18, 12)
        credit_layout.setSpacing(7)
        credit_head = QHBoxLayout()
        credit_head.addWidget(_label(tr("about.credits"), "cardTitle"))
        credit_head.addStretch(1)
        credit_layout.addLayout(credit_head)
        for name, desc in [
            (
                "CapsWriter-Offline",
                tr("about.credit.capswriter"),
            ),
            (
                "SenseVoice-Small",
                tr("about.credit.sensevoice"),
            ),
        ]:
            credit_layout.addWidget(_label(name, "creditName"))
            credit_layout.addWidget(_label(desc, "muted", wrap=True))
            if name == "CapsWriter-Offline":
                credit_layout.addWidget(_hline())
        credits = _label(
            tr("about.license"),
            "faint",
        )
        credit_layout.addWidget(credits)
        layout.addWidget(credit_card)
        layout.addStretch(1)
        scroll.setWidget(host)
        outer.addWidget(scroll, 1)
        return page

    def _path_row(self, title: str, path: Path, opener) -> QWidget:
        widget = QWidget()
        row = QHBoxLayout(widget)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(_label(title, "muted"))
        value = QLabel(str(path))
        value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        value.setStyleSheet(f"color:{theme.COLORS['body']}; font-size:12px;")
        col.addWidget(value)
        row.addLayout(col, 1)
        btn = _button(tr("about.open_folder"), "secondaryButton", "folder")
        btn.clicked.connect(opener)
        row.addWidget(btn)
        return widget

    # ======================================================================
    # Navigation / config sync
    # ======================================================================
    def _select_page(self, index: int) -> None:
        if index < 0 or index >= len(PAGE_KEYS):
            return
        target = int(index)
        previous = self._current_page
        if target != previous and previous == 1:
            self._stop_playback()
        self._current_page = target
        self.stack.setCurrentIndex(self._current_page)
        key = PAGE_KEYS[self._current_page]
        self.page_title.setText(tr(f"page.{key}.title"))
        self.page_subtitle.setText(tr(f"page.{key}.subtitle"))
        self._toast.hide()
        for i, btn in enumerate(self._nav_buttons):
            btn.setChecked(i == self._current_page)
        if target == 1 and previous != 1:
            self._rebuild_history()

    def _load_config_into_ui(self) -> None:
        self._syncing = True
        try:
            cfg = self.c.config
            self._refresh_trigger_buttons()
            for btn in self._ui_language_buttons.values():
                btn.setChecked(bool(btn.property("prefKey") == cfg.ui_language))
            for btn in self._theme_palette_buttons.values():
                btn.setChecked(bool(btn.property("prefKey") == cfg.theme))
            idx = self._language_combo.findData(cfg.language)
            if idx >= 0:
                self._language_combo.setCurrentIndex(idx)
            for key, btn in self._mode_buttons.items():
                btn.setChecked(key == cfg.output_mode)
            for key, toggle in self._toggles.items():
                toggle.setChecked(bool(getattr(cfg, key)))
            self.hot_editor.setPlainText(cfg.hotwords)
            self.rule_editor.setPlainText(cfg.rules)
        finally:
            self._syncing = False

    def _sync_custom_trigger_buttons(self) -> None:
        keys = tuple(self.c.config.custom_triggers)
        if keys == self._custom_rendered:
            return
        self._trigger_group.setExclusive(False)
        for btn in self._custom_trigger_buttons.values():
            self._trigger_group.removeButton(btn)
            self._custom_chip_layout.removeWidget(btn)
            btn.hide()
            btn.deleteLater()
        self._custom_trigger_buttons.clear()
        # Keep the preset buttons in _trigger_buttons, then append saved custom keys.
        self._trigger_buttons = {key: btn for key, btn in self._trigger_buttons.items() if key in TRIGGER_PRESETS}
        for index, key in enumerate(keys):
            btn = TriggerChip(trigger_label(key))
            btn.setObjectName("chipButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setProperty("triggerKey", key)
            btn.setToolTip(tr("settings.trigger.switch_tip"))
            btn.clicked.connect(lambda checked=False, k=key: self._on_trigger_clicked(k))
            btn.remove_requested.connect(lambda k=key: self._on_remove_trigger_requested(k))
            self._trigger_group.addButton(btn)
            self._custom_chip_layout.insertWidget(index, btn)
            self._trigger_buttons[key] = btn
            self._custom_trigger_buttons[key] = btn
        self._custom_rendered = keys
        self._trigger_group.setExclusive(True)

    def _refresh_trigger_buttons(self) -> None:
        self._sync_custom_trigger_buttons()
        selected = self.c.trigger.active
        self._trigger_group.setExclusive(False)
        for key, btn in self._trigger_buttons.items():
            btn.setChecked((not self._capturing_trigger) and key == selected)
        self._trigger_group.setExclusive(True)
        self._add_trigger_button.setChecked(self._capturing_trigger)
        self._trigger_hint.setVisible(self._capturing_trigger)
        for btn in self._custom_trigger_buttons.values():
            btn.set_remove_enabled(not self._capturing_trigger)

    def _on_add_trigger_clicked(self, checked: bool = False) -> None:
        if self._syncing:
            return
        if self._capturing_trigger:
            self._capturing_trigger = False
            self.c.trigger.cancel_capture()
            self._refresh_trigger_buttons()
            return
        if not self.c.trigger.begin_capture():
            self._refresh_trigger_buttons()
            self._toast.show_message(tr("settings.trigger.unavailable"), "error", 2200)
            return
        self._custom_before_capture = tuple(self.c.config.custom_triggers)
        self._capturing_trigger = True
        self._refresh_trigger_buttons()

    def _on_trigger_clicked(self, key: str) -> None:
        if self._syncing:
            return
        if self._capturing_trigger:
            self._capturing_trigger = False
            self.c.trigger.cancel_capture()
        self.c.set_trigger(key)
        self._refresh_trigger_buttons()
        self._render_state(self.c.current_state())
        self._toast.show_message(tr("settings.trigger.changed", label=trigger_label(key)), "success", 2200)

    def _on_trigger_captured(self, trigger: str) -> None:
        self._capturing_trigger = False
        self._refresh_trigger_buttons()
        self._render_state(self.c.current_state())
        label = trigger_label(trigger)
        if is_preset(trigger):
            message = tr("settings.trigger.selected_preset", label=label)
        elif trigger not in self._custom_before_capture:
            message = tr("settings.trigger.added_custom", label=label)
        else:
            message = tr("settings.trigger.switched_custom", label=label)
        self._toast.show_message(message, "success", 2400)

    def _on_trigger_capture_cancelled(self) -> None:
        if not self._capturing_trigger:
            return
        self._capturing_trigger = False
        self._refresh_trigger_buttons()

    def _on_remove_trigger_requested(self, key: str) -> None:
        """Remove one saved custom key; an active key falls back to a custom peer."""
        if self._syncing:
            return
        cfg = self.c.config
        if key not in cfg.custom_triggers:
            return
        was_active = key == cfg.trigger
        remaining = [k for k in cfg.custom_triggers if k != key]
        if was_active and not remaining:
            self._toast.show_message(tr("settings.trigger.remove_first"), "error", 2600)
            return
        if self._capturing_trigger:
            self._capturing_trigger = False
            self.c.trigger.cancel_capture()
        label = trigger_label(key)
        if not self.c.remove_custom_trigger(key):
            self._refresh_trigger_buttons()
            self._toast.show_message(tr("settings.trigger.remove_first"), "error", 2600)
            return
        self._refresh_trigger_buttons()
        self._render_state(self.c.current_state())
        if was_active:
            message = tr(
                "settings.trigger.removed_active",
                label=label,
                next=trigger_label(self.c.config.trigger),
            )
        else:
            message = tr("settings.trigger.removed_inactive", label=label)
        self._toast.show_message(message, "success", 2400)

    def _on_language_changed(self, index: int) -> None:
        if self._syncing or index < 0:
            return
        key = self._language_combo.itemData(index)
        if key:
            self.c.update_setting(language=key)
            self._toast.show_message(tr("settings.recognition.saved"), "success", 2000)

    def _on_mode_clicked(self, key: str) -> None:
        if self._syncing:
            return
        self.c.update_setting(output_mode=key)
        self._toast.show_message(tr("settings.output.changed", mode=output_label(key)), "success", 2200)

    def _on_toggle_changed(self, key: str, checked: bool) -> None:
        if self._syncing:
            return
        value = bool(checked)
        self.c.update_setting(**{key: value})
        self._toast.show_message(tr("settings.saved"), "success", 1800)

    def _on_ui_language_clicked(self, key: str) -> None:
        if self._syncing:
            return
        normalized = normalize_language(key)
        if normalized is None or normalized == self.c.config.ui_language:
            return
        self.c.update_setting(ui_language=normalized)

    def _on_theme_clicked(self, key: str) -> None:
        if self._syncing or key not in THEMES or key == self.c.config.theme:
            return
        self.c.update_setting(theme=key)

    def _schedule_preferences_apply(self) -> None:
        if self._prefs_scheduled:
            return
        self._prefs_scheduled = True
        QTimer.singleShot(0, self._apply_preferences_now)

    def _apply_preferences_now(self) -> None:
        """Rebuild the window in place when UI language or theme changes."""
        self._prefs_scheduled = False
        if self._quitting:
            return
        cfg = self.c.config
        new_language = normalize_language(cfg.ui_language) or "zh"
        new_theme = cfg.theme if cfg.theme in THEMES else "light"
        if new_language == self._ui_language and new_theme == self._ui_theme:
            return
        if self._capturing_trigger:
            self._capturing_trigger = False
            self.c.trigger.cancel_capture()
        self._stop_playback()
        self._hud.hide_hud()
        set_language(new_language)
        theme.set_theme(new_theme)
        self._ui_language = current_language()
        self._ui_theme = theme.current_theme()
        self._apply_app_style()
        self._rebuild_tray()
        self._build_interface()
        self._render_state(self.c.current_state())

    def _on_config_changed(self) -> None:
        # If config was changed elsewhere, keep controls in sync without firing handlers.
        cfg = self.c.config
        self._load_config_into_ui()
        self._hud.set_enabled(bool(cfg.show_hud))
        new_language = normalize_language(cfg.ui_language) or "zh"
        new_theme = cfg.theme if cfg.theme in THEMES else "light"
        if new_language != self._ui_language or new_theme != self._ui_theme:
            self._schedule_preferences_apply()
            return
        if hasattr(self, "voice_bar"):
            self._render_state(self.c.current_state())

    # ======================================================================
    # Controller signals
    # ======================================================================
    def _update_meter(self) -> None:
        self.voice_bar.set_level(float(getattr(self.c, "level", 0.0) or 0.0))

    def _render_state(self, state: str) -> None:
        state_key = state if state in STATE_KEYS else "unloaded"
        text_key = "ready" if state_key == "stopped" else state_key
        text = tr(f"status.{text_key}")
        dot_color = theme.COLORS.get(_STATE_DOTS.get(state_key, "faint"), theme.COLORS["faint"])
        pressed = state == "listening"
        for widget in (self._pill, self._pill_text):
            widget.setProperty("pressed", pressed)
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        self._pill.update()
        self._pill_text.setText(text)
        self._pill_dot.setStyleSheet(f"background:{dot_color}; border:none; border-radius:3px;")
        active_trigger = trigger_label(self.c.trigger.active)
        self.voice_bar.set_trigger_label(active_trigger)
        self.voice_bar.set_state(state)
        if state == "listening":
            if not self._meter_timer.isActive():
                self._meter_timer.start()
        else:
            self._meter_timer.stop()
            self.voice_bar.set_level(0.0)
        if self._tray_toggle is not None:
            self._tray_toggle.setText(tr("tray.pause") if self.c.enabled else tr("tray.resume"))
        if self._tray_recent is not None:
            self._tray_recent.setEnabled(bool(self.c.config.history))
        if self._tray is not None:
            self._tray.setToolTip(tr("tray.tooltip_state", status=text))

    def _on_state_changed(self, state: str) -> None:
        if state == "listening":
            self._stop_playback()
        self._render_state(state)
        self._hud.on_state_changed(state)

    def _on_error_changed(self, message: str) -> None:
        if message and self.c.engine.state == "error":
            self._error_body.setText(message)
            self._error_banner.show()
        else:
            self._error_banner.hide()

    def _retry_engine(self) -> None:
        self._error_banner.hide()
        self.c.restart_engine()
        self._toast.show_message(tr("toast.reloading"), "info", 2200)

    def _on_notice(self, message: str, kind: str) -> None:
        self._toast.show_message(message, kind)
        # Failures must be visible even when the main window is tucked away.
        if kind == "error" and not self.isVisible() and self._tray is not None and self._tray.isVisible():
            self._tray.showMessage(tr("tray.not_input_title"), message, theme.brand_icon(), 4200)

    def _on_result(self, payload: dict) -> None:
        self._hud.show_result(payload)
        self._render_state(self.c.current_state())
        if self._current_page == 1:
            self._rebuild_history()

    def _copy_text(self, text: str) -> None:
        if not text:
            return
        if self.c.copy_text(text):
            self._toast.show_message(tr("toast.copied"), "success", 1800)
        else:
            self._toast.show_message(tr("toast.copy_failed"), "error")

    def _redeliver(self, text: str) -> None:
        if not text:
            return
        self._stop_playback()
        self._toast.hide()
        self.hide()
        QTimer.singleShot(420, lambda: self._redeliver_after_hide(text))

    def _redeliver_after_hide(self, text: str) -> None:
        ok, reason = self.c.redeliver(text)
        if ok:
            if self._tray is not None and self._tray.isVisible():
                self._tray.showMessage(
                    tr("brand.name"),
                    tr("tray.retyped", count=len(text)),
                    theme.brand_icon(),
                    2200,
                )
            else:
                self._toast.show_message(tr("tray.retyped", count=len(text)), "success", 2200)
        else:
            self.show_main()
            if reason == "own_window":
                self._toast.show_message(tr("toast.click_to_type"), "info", 3200)
            else:
                self._toast.show_message(tr("toast.redeliver_failed"), "error", 3600)

    # ======================================================================
    # Tray
    # ======================================================================
    def _rebuild_tray(self) -> None:
        old_tray = self._tray
        old_menu = self._tray_menu
        self._tray = None
        self._tray_menu = None
        self._tray_toggle = None
        self._tray_recent = None
        if old_tray is not None:
            old_tray.hide()
            old_tray.setContextMenu(None)
            old_tray.deleteLater()
        if old_menu is not None:
            old_menu.deleteLater()
        self._build_tray()

    def _build_tray(self) -> None:
        self._tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(theme.brand_icon(), self)
        tray.setToolTip(tr("tray.tooltip"))
        menu = QMenu()
        open_action = QAction(tr("tray.open"), menu)
        open_action.triggered.connect(self.show_main)
        menu.addAction(open_action)
        self._tray_toggle = QAction(tr("tray.pause"), menu)
        self._tray_toggle.triggered.connect(self._toggle_enabled_from_tray)
        menu.addAction(self._tray_toggle)
        self._tray_recent = QAction(tr("tray.retype_latest"), menu)
        self._tray_recent.triggered.connect(self._redeliver_latest_from_tray)
        menu.addAction(self._tray_recent)
        menu.addSeparator()
        quit_action = QAction(tr("tray.quit"), menu)
        quit_action.triggered.connect(self.quit_app)
        menu.addAction(quit_action)
        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        self._tray_menu = menu
        self._tray = tray
        tray.show()

    def _toggle_enabled_from_tray(self) -> None:
        self.c.set_enabled(not self.c.enabled)
        if self._tray is not None:
            self._tray.showMessage(
                tr("brand.name"),
                tr("tray.paused") if not self.c.enabled else tr("tray.resumed"),
                theme.brand_icon(),
                1800,
            )

    def _redeliver_latest_from_tray(self) -> None:
        history = self.c.config.history
        if not history:
            return
        # Triggered from the tray so the target window keeps (or regains) focus.
        QTimer.singleShot(180, lambda: self._redeliver_after_hide(str(history[0].get("text", ""))))

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            if self.isVisible() and not self.isMinimized():
                self._stop_playback()
                self.hide()
            else:
                self.show_main()

    def show_main(self) -> None:
        # Capture the real app the user came from before YuLuo takes focus.
        self.c.output.remember_foreground()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_app(self) -> None:
        self._quitting = True
        self._stop_playback()
        self._hud.hide_hud()
        self.c.shutdown()
        if self._tray is not None:
            self._tray.hide()
        QApplication.quit()

    # ======================================================================
    # Window events
    # ======================================================================
    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_toast"):
            self._toast.reposition()

    def closeEvent(self, event) -> None:
        self._stop_playback()
        if self._quitting or self._tray is None:
            self._quitting = True
            self._hud.hide_hud()
            self.c.shutdown()
            event.accept()
            QApplication.quit()
            return
        event.ignore()
        self.hide()
        if not self._tray_hint_shown:
            self._tray_hint_shown = True
            self._tray.showMessage(
                tr("tray.background_title"),
                tr("tray.background_body"),
                theme.brand_icon(),
                4200,
            )

    def _open_data_dir(self) -> None:
        self.paths.data_dir.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.paths.data_dir)))

    def _open_audio_dir(self) -> None:
        self.paths.audio_dir.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.paths.audio_dir)))

    def _open_models_dir(self) -> None:
        self.paths.models_dir.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.paths.models_dir)))
