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

from .. import __app_name__, __tagline__, __version__
from ..config import LANGUAGES, OUTPUT_MODES
from ..controller import AppController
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
PAGE_META = [
    ("语音设置", "唤醒键、识别与输出"),
    ("听写历史", "本机记录，可复制、重新输入；文字保留最近 200 条，录音单独留存"),
    ("热词与规则", "热词纠错与固定写法"),
    ("关于语落", "版本与本机文件"),
]

# All neutral.  While listening the status pill and voice key invert to near-black.
STATE_META = {
    "ready": ("准备就绪", "#1A1A1A"),
    "listening": ("正在聆听", "#FFFFFF"),
    "recognizing": ("正在识别", "#4A4A4A"),
    "loading": ("模型加载中", "#8A8A8A"),
    "error": ("引擎未就绪", "#1A1A1A"),
    "paused": ("已暂停听写", "#9A9A9A"),
    "unloaded": ("引擎未启动", "#9A9A9A"),
    "stopped": ("引擎未启动", "#9A9A9A"),
}


def _hline() -> QFrame:
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet("background:#E4E4E4; border:none;")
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
        marker.setFixedWidth(32)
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
        color = icon_color or theme.COLORS["primary"]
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
        self._quitting = False
        self._tray_hint_shown = False
        self._syncing = False
        self._capturing_trigger = False
        self._custom_rendered: tuple[str, ...] | None = None
        self._custom_before_capture: tuple[str, ...] = ()
        self._current_page = 0
        self._playing_path: str | None = None
        self._open_audio_button: QPushButton | None = None
        self.history_rows: list[HistoryItem] = []

        self.setWindowTitle(f"{__app_name__} · {__tagline__}")
        self.setWindowIcon(theme.brand_icon())
        self.resize(1140, 770)
        self.setMinimumSize(1000, 680)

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
        self._hud = Hud(controller)
        self._hud.set_enabled(bool(controller.config.show_hud))
        self._meter_timer = QTimer(self)
        self._meter_timer.setInterval(40)
        self._meter_timer.timeout.connect(self._update_meter)
        self._player = WavPlayer(self)
        self._player.finished.connect(self._on_playback_finished)
        self._build_tray()

        controller.state_changed.connect(self._on_state_changed)
        controller.error_changed.connect(self._on_error_changed)
        controller.notice.connect(self._on_notice)
        controller.result_ready.connect(self._on_result)
        controller.history_changed.connect(self._rebuild_history)
        controller.config_changed.connect(self._on_config_changed)
        controller.bridge.captured.connect(self._on_trigger_captured)
        controller.bridge.capture_cancelled.connect(self._on_trigger_capture_cancelled)

        self._load_config_into_ui()
        self._rebuild_history()
        self._select_page(0)
        self._render_state(controller.current_state())

    # ======================================================================
    # Sidebar
    # ======================================================================
    def _build_sidebar(self) -> QFrame:
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(184)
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
        names.addWidget(_label("语落", "brandTitle"))
        names.addWidget(_label("YULUO · 本地听写", "brandSub"))
        brand.addLayout(names, 1)
        layout.addLayout(brand)
        layout.addSpacing(26)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self._nav_buttons: list[NavButton] = []
        nav_specs = [
            ("语音设置", "sliders"),
            ("听写历史", "history"),
            ("热词与规则", "hotword"),
            ("关于语落", "info"),
        ]
        for index, (text, icon_name) in enumerate(nav_specs):
            btn = NavButton(text, icon_name)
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
        layout.addWidget(_label("本地运行 · 单进程", "sideFooterStrong"))
        layout.addWidget(_label("SenseVoice · 离线可用", "sideFooter"))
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
        self.page_title = _label("语音设置", "pageTitle")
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
        self._pill_text = _label("准备就绪", "statusPillText")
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
        icon.setPixmap(theme.icon_pixmap("info", "#444444", 19, 2.0))
        icon.setFixedSize(19, 19)
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addWidget(_label("识别引擎没能启动", "errorTitle"))
        self._error_body = _label("", "errorBody", wrap=True)
        self._error_body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        texts.addWidget(self._error_body)
        layout.addLayout(texts, 1)
        retry = _button("重试加载", "secondaryButton", "refresh")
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
            empty = _label("还没有听写记录。按住唤醒键说一句，文字会留在这里。", "emptyState")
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
            self._toast.show_message("这条录音暂时无法播放，文件可能已被移动或损坏。", "error", 3200)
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
        hot.addWidget(_label("热词库", "cardHeading"))
        hot.addWidget(_label("让人名、品牌和术语更容易听对", "muted"))
        hot.addWidget(
            _guide_rows(
                [
                    ("写法", "每行一个词"),
                    ("变体", "不同写法或读音用 | 分隔"),
                    ("注释", "# 开头，不参与识别"),
                    ("说明", "只提高准确率，不保证命中"),
                ]
            )
        )
        self.hot_editor = QPlainTextEdit()
        self.hot_editor.setPlaceholderText("语落\n# 注释\nCapsWriter\n阿尼亚 | 阿尼娅")
        self.hot_editor.setMinimumHeight(180)
        self.hot_editor.setTabChangesFocus(True)
        hot.addWidget(self.hot_editor, 1)
        hot_footer = QHBoxLayout()
        hot_footer.setSpacing(10)
        hot_footer.addWidget(_label("保存后，下一句话生效", "faint"), 0, Qt.AlignmentFlag.AlignVCenter)
        hot_footer.addStretch(1)
        hot_save = _button("保存热词", "primaryButton", "check", "#FFFFFF")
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
        rule.addWidget(_label("替换规则", "cardHeading"))
        rule.addWidget(_label("把识别结果改成指定写法", "muted"))
        rule.addWidget(
            _guide_rows(
                [
                    ("写法", "查找 = 替换，等号两边各留一个空格"),
                    ("顺序", "从上到下，匹配即替换"),
                    ("正则", "查找内容可用正则表达式"),
                    ("注释", "# 开头，不参与识别"),
                ]
            )
        )
        self.rule_editor = QPlainTextEdit()
        self.rule_editor.setPlaceholderText("毫安时 = mAh\n# 注释\n赫兹 = Hz\n语落\\s*语音 = 语落语音")
        self.rule_editor.setMinimumHeight(180)
        self.rule_editor.setTabChangesFocus(True)
        rule.addWidget(self.rule_editor, 1)
        rule_footer = QHBoxLayout()
        rule_footer.setSpacing(10)
        rule_footer.addWidget(_label("保存后，下一句话生效", "faint"), 0, Qt.AlignmentFlag.AlignVCenter)
        rule_footer.addStretch(1)
        rule_save = _button("保存规则", "primaryButton", "check", "#FFFFFF")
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
            self._toast.show_message(f"热词保存失败：{exc}", "error", 4200)
            return
        # Normalise what the corrector actually accepted (comments/duplicates are skipped).
        plain_lines = [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]
        self._toast.show_message(f"已保存 {len(plain_lines)} 行热词，下一句话生效。", "success")

    def _save_rules(self) -> None:
        text = self.rule_editor.toPlainText()
        try:
            self.c.apply_rules(text)
        except Exception as exc:
            log.exception("保存规则失败")
            self._toast.show_message(f"规则保存失败：{exc}", "error", 4200)
            return
        accepted = []
        for line in parse_rules(text):
            parts = line.split(" = ")
            if len(parts) == 2:
                accepted.append(line)
        self._toast.show_message(f"已保存 {len(accepted)} 条替换规则，下一句话生效。", "success")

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
        trigger_block.addWidget(_label("唤醒方式", "cardTitle"))
        self._preset_row_widget = QWidget()
        chip_row = QHBoxLayout(self._preset_row_widget)
        chip_row.setContentsMargins(0, 0, 0, 0)
        chip_row.setSpacing(6)
        self._trigger_group = QButtonGroup(self)
        self._trigger_group.setExclusive(True)
        self._trigger_buttons: dict[str, QPushButton] = {}
        for key, label_text in TRIGGER_PRESETS.items():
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
        custom_label = _label("自定义：", "triggerLabel")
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
        self._add_trigger_button.setToolTip("添加自定义唤醒键")
        self._add_trigger_button.setAccessibleName("添加自定义唤醒键")
        self._add_trigger_button.clicked.connect(self._on_add_trigger_clicked)
        self._custom_chip_layout.addWidget(self._add_trigger_button)
        self._trigger_hint = _label("请按下新键，Esc 取消", "triggerHint")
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
        lang_col.addWidget(_label("识别语言", "cardTitle"))
        self._language_combo = QComboBox()
        for key, label_text in LANGUAGES.items():
            self._language_combo.addItem(label_text, key)
        self._language_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self._language_combo.setToolTip("不确定时保持自动识别")
        self._language_combo.currentIndexChanged.connect(self._on_language_changed)
        lang_col.addWidget(self._language_combo, 0, Qt.AlignmentFlag.AlignLeft)
        two_cols.addLayout(lang_col, 1)

        mode_col = QVBoxLayout()
        mode_col.setSpacing(5)
        mode_col.addWidget(_label("输出方式", "cardTitle"))
        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)
        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)
        self._mode_buttons: dict[str, QPushButton] = {}
        for key, label_text in OUTPUT_MODES.items():
            btn = QPushButton(label_text)
            btn.setObjectName("chipButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip("直接输入到当前光标位置" if key == "direct" else "写入剪贴板后粘贴")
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
        behavior.addWidget(_label("听写习惯", "cardTitle"))
        self._toggles: dict[str, ToggleSwitch] = {}
        toggle_specs = [
            ("strip_end_punctuation", "收起句末标点", "去掉句末多余的逗号和句号"),
            ("save_records", "保存听写记录", "只写每日 Markdown，不影响听写历史"),
            ("save_audio", "同时保存录音", "新听写另存 WAV，不随文字移除"),
            ("show_hud", "录音时显示悬浮提示", "在屏幕下方显示聆听和识别状态"),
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
                self._open_audio_button = _button("打开录音文件夹", "secondaryButton", "folder")
                self._open_audio_button.setToolTip("打开 data\\audio 录音文件夹")
                self._open_audio_button.clicked.connect(self._open_audio_dir)
                row.addWidget(self._open_audio_button, 0, Qt.AlignmentFlag.AlignVCenter)
            toggle = ToggleSwitch()
            toggle.setToolTip(f"{title}：{desc}")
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
        name = _label(f"{__app_name__}  YuLuo", "aboutName")
        name_row.addWidget(name)
        version_chip = _label(f"v{__version__}", "chip")
        name_row.addWidget(version_chip, 0, Qt.AlignmentFlag.AlignVCenter)
        name_row.addStretch(1)
        titles.addLayout(name_row)
        titles.addWidget(_label("按住说，松手成字。", "aboutTagline"))
        intro = _label("本地听写工具，语音识别与记录都在本机完成。", "muted", wrap=True)
        titles.addWidget(intro)
        top.addLayout(titles, 1)
        hero_layout.addLayout(top)
        hero_layout.addWidget(_hline())

        features = QHBoxLayout()
        features.setSpacing(20)
        for icon_name, title in [
            ("shield", "完全本地，不上传"),
            ("wave", "单进程，无后台服务"),
            ("spark", "热词与规则可调"),
        ]:
            item = QHBoxLayout()
            item.setSpacing(6)
            badge = QLabel()
            badge.setPixmap(theme.icon_pixmap(icon_name, "#2A2A2A", 17, 2.0))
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
        info_layout.addWidget(_label("本机文件", "cardTitle"))
        data_row = self._path_row("数据与配置", self.paths.data_dir, self._open_data_dir)
        info_layout.addWidget(data_row)
        info_layout.addWidget(_hline())
        model_row = self._path_row("语音模型", self.paths.models_dir, self._open_models_dir)
        info_layout.addWidget(model_row)
        layout.addWidget(info_card)

        # Credits: keep both projects explicit so it is clear what each one is.
        credit_card = QFrame()
        credit_card.setObjectName("card")
        credit_layout = QVBoxLayout(credit_card)
        credit_layout.setContentsMargins(18, 12, 18, 12)
        credit_layout.setSpacing(7)
        credit_head = QHBoxLayout()
        credit_head.addWidget(_label("致谢", "cardTitle"))
        credit_head.addStretch(1)
        credit_layout.addLayout(credit_head)
        for name, desc in [
            (
                "CapsWriter-Offline",
                "Haujet Zhao 以 MIT 许可发布的离线语音听写开源项目；语落复用其识别引擎接口、热词纠错与规则替换思路。",
            ),
            (
                "SenseVoice-Small",
                "FunAudioLLM 的语音识别模型；语落在本机运行其 ONNX 版本，完成语音转文字。",
            ),
        ]:
            credit_layout.addWidget(_label(name, "creditName"))
            credit_layout.addWidget(_label(desc, "muted", wrap=True))
            if name == "CapsWriter-Offline":
                credit_layout.addWidget(_hline())
        credits = _label(
            "各组件版权与许可见 THIRD_PARTY_NOTICES.md",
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
        value.setStyleSheet("color:#222222; font-size:12px;")
        col.addWidget(value)
        row.addLayout(col, 1)
        btn = _button("打开文件夹", "secondaryButton", "folder")
        btn.clicked.connect(opener)
        row.addWidget(btn)
        return widget

    # ======================================================================
    # Navigation / config sync
    # ======================================================================
    def _select_page(self, index: int) -> None:
        if index < 0 or index >= len(PAGE_META):
            return
        target = int(index)
        previous = self._current_page
        if target != previous and previous == 1:
            self._stop_playback()
        self._current_page = target
        self.stack.setCurrentIndex(self._current_page)
        title, subtitle = PAGE_META[self._current_page]
        self.page_title.setText(title)
        self.page_subtitle.setText(subtitle)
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
            btn.setToolTip("点击切换为当前唤醒键")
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
            self._toast.show_message("唤醒键暂时不可用，请稍后再试。", "error", 2200)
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
        self._toast.show_message(f"唤醒方式已改为「{trigger_label(key)}」。", "success", 2200)

    def _on_trigger_captured(self, trigger: str) -> None:
        self._capturing_trigger = False
        self._refresh_trigger_buttons()
        self._render_state(self.c.current_state())
        label = trigger_label(trigger)
        if is_preset(trigger):
            message = f"已选择预设键「{label}」。"
        elif trigger not in self._custom_before_capture:
            message = f"已添加自定义键「{label}」，当前已启用。"
        else:
            message = f"已切换到自定义键「{label}」。"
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
            self._toast.show_message("先切换到其他唤醒键，再删除它。", "error", 2600)
            return
        if self._capturing_trigger:
            self._capturing_trigger = False
            self.c.trigger.cancel_capture()
        label = trigger_label(key)
        if not self.c.remove_custom_trigger(key):
            self._refresh_trigger_buttons()
            self._toast.show_message("先切换到其他唤醒键，再删除它。", "error", 2600)
            return
        self._refresh_trigger_buttons()
        self._render_state(self.c.current_state())
        if was_active:
            message = f"已删除「{label}」，唤醒键改为「{trigger_label(self.c.config.trigger)}」。"
        else:
            message = f"已删除自定义键「{label}」。"
        self._toast.show_message(message, "success", 2400)

    def _on_language_changed(self, index: int) -> None:
        if self._syncing or index < 0:
            return
        key = self._language_combo.itemData(index)
        if key:
            self.c.update_setting(language=key)
            self._toast.show_message("识别语言已保存，下一句话生效。", "success", 2000)

    def _on_mode_clicked(self, key: str) -> None:
        if self._syncing:
            return
        self.c.update_setting(output_mode=key)
        self._toast.show_message(f"输出方式已改为「{OUTPUT_MODES.get(key, key)}」。", "success", 2200)

    def _on_toggle_changed(self, key: str, checked: bool) -> None:
        if self._syncing:
            return
        value = bool(checked)
        self.c.update_setting(**{key: value})
        self._toast.show_message("设置已保存。", "success", 1800)

    def _on_config_changed(self) -> None:
        # If config was changed elsewhere, keep controls in sync without firing handlers.
        self._syncing = True
        try:
            cfg = self.c.config
            self._refresh_trigger_buttons()
            for key, btn in self._mode_buttons.items():
                btn.setChecked(key == cfg.output_mode)
            for key, toggle in self._toggles.items():
                toggle.setChecked(bool(getattr(cfg, key)))
        finally:
            self._syncing = False
        self._hud.set_enabled(bool(cfg.show_hud))
        if hasattr(self, "voice_bar"):
            self._render_state(self.c.current_state())

    # ======================================================================
    # Controller signals
    # ======================================================================
    def _update_meter(self) -> None:
        self.voice_bar.set_level(float(getattr(self.c, "level", 0.0) or 0.0))

    def _render_state(self, state: str) -> None:
        text, dot_color = STATE_META.get(state, STATE_META["unloaded"])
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
        if hasattr(self, "_tray_toggle"):
            self._tray_toggle.setText("暂停听写" if self.c.enabled else "继续听写")
        if hasattr(self, "_tray_recent"):
            self._tray_recent.setEnabled(bool(self.c.config.history))
        if self._tray is not None:
            self._tray.setToolTip(f"语落 · {text}")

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
        self._toast.show_message("正在重新加载语音模型…", "info", 2200)

    def _on_notice(self, message: str, kind: str) -> None:
        self._toast.show_message(message, kind)
        # Failures must be visible even when the main window is tucked away.
        if kind == "error" and not self.isVisible() and self._tray is not None and self._tray.isVisible():
            self._tray.showMessage("语落 · 文字没能输入", message, theme.brand_icon(), 4200)

    def _on_result(self, payload: dict) -> None:
        self._hud.show_result(payload)
        self._render_state(self.c.current_state())
        if self._current_page == 1:
            self._rebuild_history()

    def _copy_text(self, text: str) -> None:
        if not text:
            return
        if self.c.copy_text(text):
            self._toast.show_message("已复制到剪贴板。", "success", 1800)
        else:
            self._toast.show_message("复制失败，请检查剪贴板是否被占用。", "error")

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
                self._tray.showMessage("语落", f"已重新输入 {len(text)} 字。", theme.brand_icon(), 2200)
        else:
            self.show_main()
            if reason == "own_window":
                self._toast.show_message("请先点一下要输入文字的地方，再重新输入。", "info", 3200)
            else:
                self._toast.show_message("没能自动输入到当前窗口，文字还在最上面一条听写记录里，可以复制后粘贴。", "error", 3600)

    # ======================================================================
    # Tray
    # ======================================================================
    def _build_tray(self) -> None:
        self._tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(theme.brand_icon(), self)
        tray.setToolTip("语落 · 按住说，松手成字")
        menu = QMenu()
        open_action = QAction("打开语落", menu)
        open_action.triggered.connect(self.show_main)
        menu.addAction(open_action)
        self._tray_toggle = QAction("暂停听写", menu)
        self._tray_toggle.triggered.connect(self._toggle_enabled_from_tray)
        menu.addAction(self._tray_toggle)
        self._tray_recent = QAction("重新输入最近一条", menu)
        self._tray_recent.triggered.connect(self._redeliver_latest_from_tray)
        menu.addAction(self._tray_recent)
        menu.addSeparator()
        quit_action = QAction("退出语落", menu)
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
                "语落",
                "听写已暂停。唤醒键已恢复正常用途。" if not self.c.enabled else "听写已恢复，按住唤醒键就能说话。",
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
                "语落还在后台",
                "按住唤醒键就能继续听写。右键托盘图标可以选择暂停或退出。",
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
