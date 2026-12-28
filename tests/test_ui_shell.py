"""Regression tests for the compact monochrome shell (settings-first, four pages)."""

from __future__ import annotations

import pytest


@pytest.fixture
def quiet_controller(qapp, paths, monkeypatch):
    monkeypatch.setattr("yuluo.controller.TriggerManager.start", lambda self: None)
    monkeypatch.setattr("yuluo.controller.TriggerManager.stop", lambda self: None)
    from yuluo.controller import AppController

    ctrl = AppController(paths)
    yield ctrl
    ctrl.shutdown()


@pytest.fixture
def window(qapp, quiet_controller, paths):
    from yuluo.ui.main_window import MainWindow

    win = MainWindow(quiet_controller, paths)
    yield win
    win._quitting = True
    win._hud.hide_hud()
    if win._tray is not None:
        win._tray.hide()
    win.deleteLater()


def _entry(text, clock="12:00:00", date="2026-12-28", delivered=True):
    return {"text": text, "clock": clock, "date": date, "delivered": delivered}


def test_four_pages_settings_first_and_no_home_dashboard(qapp, window):
    assert [b.text() for b in window._nav_buttons] == ["语音设置", "听写历史", "热词与规则", "关于语落"]
    assert window.stack.count() == 4
    assert window._current_page == 0
    assert window.stack.currentIndex() == 0
    assert window.page_title.text() == "语音设置"
    assert window._nav_buttons[0].isChecked() is True
    # The voice entry is now a slim horizontal bar inside settings, not a home orb.
    assert window.stack.widget(0).isAncestorOf(window.voice_bar)
    assert window.voice_bar.height() == window.voice_bar.HEIGHT == 38
    assert not hasattr(window, "_recent_box")
    assert window._toggles["show_hud"].isChecked() is False

    window._select_page(2)
    assert window.page_title.text() == "热词与规则"
    assert window._current_page == 2
    window._select_page(0)
    assert window.page_title.text() == "语音设置"


def test_history_subtitle_states_the_200_entry_retention_limit(qapp, window):
    from yuluo.config import MAX_HISTORY

    window._select_page(1)
    subtitle = window.page_subtitle.text()
    assert MAX_HISTORY == 200
    assert "本机记录，可复制、重新输入" in subtitle
    assert "文字保留最近 200 条" in subtitle
    assert "录音单独留存" in subtitle
    window._select_page(0)
    assert "200" not in window.page_subtitle.text()


def test_about_credits_explain_both_third_party_projects(qapp, window):
    from PySide6.QtWidgets import QLabel

    about = window.stack.widget(3)
    names = [lab.text() for lab in about.findChildren(QLabel, "creditName")]
    assert names == ["CapsWriter-Offline", "SenseVoice-Small"]
    copy = "\n".join(lab.text() for lab in about.findChildren(QLabel, "muted")) + "\n" + "\n".join(
        lab.text() for lab in about.findChildren(QLabel, "faint")
    )
    assert "Haujet Zhao" in copy and "MIT 许可" in copy
    assert "识别引擎接口" in copy and "热词纠错" in copy
    assert "FunAudioLLM" in copy and "ONNX" in copy and "语音识别模型" in copy
    assert "THIRD_PARTY_NOTICES.md" in copy


def test_only_listening_state_presses_the_voice_key_and_status_pill(window):
    bar = window.voice_bar
    for state in ("ready", "recognizing", "loading", "error", "paused", "unloaded", "stopped"):
        window._render_state(state)
        assert bar.state == state
        assert bar.pressed_active() is False
        assert window._pill.property("pressed") is False
        assert window._pill_text.property("pressed") is False

    window._render_state("listening")
    assert bar.pressed_active() is True
    assert window._pill.property("pressed") is True
    assert window._pill_text.property("pressed") is True
    assert bar.state == "listening"
    assert window._pill_text.text() == "正在聆听"
    assert window._meter_timer.isActive() is True
    window._render_state("ready")
    assert bar.pressed_active() is False
    assert window._pill.property("pressed") is False
    assert window._pill_text.property("pressed") is False
    assert window._meter_timer.isActive() is False


def test_voice_key_is_grey_at_rest_and_near_black_only_while_listening(qapp, window):
    """Paint the real widget, not just its state flag: no warm pixels in any state."""
    from yuluo.ui import theme

    bar = window.voice_bar
    bar.resize(640, bar.HEIGHT)

    def interior_hex():
        image = bar.grab().toImage()
        # A gap between the label and the waveform, away from rounded borders.
        return image.pixelColor(160, 8).name().upper()

    for state in ("ready", "recognizing", "loading", "error", "paused", "unloaded", "stopped"):
        bar.set_state(state)
        assert interior_hex() == theme.COLORS["voice_idle"].upper()
    bar.set_state("listening")
    assert interior_hex() == theme.COLORS["voice_pressed"].upper()
    bar.set_state("ready")
    assert interior_hex() == theme.COLORS["voice_idle"].upper()


def test_hotword_and_rule_cards_explain_syntax_compactly(window):
    from PySide6.QtWidgets import QLabel

    hot_card = window.hot_editor.parentWidget()
    rule_card = window.rule_editor.parentWidget()
    assert [lab.text() for lab in hot_card.findChildren(QLabel, "guideLabel")] == ["写法", "变体", "注释", "说明"]
    assert [lab.text() for lab in rule_card.findChildren(QLabel, "guideLabel")] == ["写法", "顺序", "正则", "注释"]
    hot_help = "\n".join(lab.text() for lab in hot_card.findChildren(QLabel, "guideText"))
    rule_help = "\n".join(lab.text() for lab in rule_card.findChildren(QLabel, "guideText"))

    # Short, aligned rows keep the syntax and its limits visible without an essay.
    for phrase in ("每行一个词", "用 | 分隔", "# 开头，不参与识别", "只提高准确率，不保证命中"):
        assert phrase in hot_help
    for phrase in ("查找 = 替换，等号两边各留一个空格", "从上到下，匹配即替换", "可用正则表达式", "# 开头，不参与识别"):
        assert phrase in rule_help
    assert [lab.text() for lab in hot_card.findChildren(QLabel, "faint")] == ["保存后，下一句话生效"]
    assert [lab.text() for lab in rule_card.findChildren(QLabel, "faint")] == ["保存后，下一句话生效"]
    # Empty editors show a few ready-to-use examples plus one short comment line.
    assert window.hot_editor.placeholderText().splitlines() == ["语落", "# 注释", "CapsWriter", "阿尼亚 | 阿尼娅"]
    assert window.rule_editor.placeholderText().splitlines() == [
        "毫安时 = mAh",
        "# 注释",
        "赫兹 = Hz",
        "语落\\s*语音 = 语落语音",
    ]


def test_trigger_choice_updates_config_and_voice_bar(qapp, window, quiet_controller):
    window._trigger_buttons["right_alt"].click()
    assert quiet_controller.config.trigger == "right_alt"
    assert quiet_controller.trigger.active == "right_alt"
    assert window.voice_bar._trigger_label == "右 Alt"
    assert window._trigger_buttons["right_alt"].isChecked() is True
    # Custom keys live on their own row and stay available but unselected.
    custom = window._custom_trigger_buttons
    assert list(custom) == ["mouse_x2"]
    assert custom["mouse_x2"].text() == "鼠标 X2"
    assert custom["mouse_x2"].isChecked() is False
    assert window._add_trigger_button.text() == "+"
    assert window._add_trigger_button.isChecked() is False
    assert window._custom_row_widget.isAncestorOf(window._add_trigger_button)
    assert not window._preset_row_widget.isAncestorOf(window._add_trigger_button)
    checked = [b for b in window._trigger_buttons.values() if b.isChecked()]
    assert checked == [window._trigger_buttons["right_alt"]]


def test_side_button_is_selected_as_a_custom_key_by_default(qapp, window, quiet_controller):
    buttons = window._trigger_buttons
    assert quiet_controller.config.trigger == "mouse_x2"
    assert "custom" not in buttons
    assert quiet_controller.config.custom_triggers == ["mouse_x2"]
    custom = window._custom_trigger_buttons
    assert list(custom) == ["mouse_x2"]
    assert custom["mouse_x2"].isChecked() is True
    assert all(button.isChecked() is False for button in (buttons["caps_lock"], buttons["right_alt"], buttons["f2"]))


def test_add_button_collects_multiple_custom_keys_but_activates_only_one(qapp, window, quiet_controller, paths):
    from yuluo.config import ConfigStore

    quiet_controller.trigger._listeners = [object(), object()]
    add = window._add_trigger_button
    add.click()
    assert quiet_controller.trigger.capturing is True
    assert add.isChecked() is True
    assert window._trigger_hint.isHidden() is False
    assert all(btn.isChecked() is False for btn in window._trigger_buttons.values())
    assert quiet_controller.config.trigger == "mouse_x2"

    # The bridge is what the low-level hook emits once the user presses Space.
    quiet_controller.bridge.captured.emit("vk:20")
    assert quiet_controller.trigger.capturing is False
    assert quiet_controller.config.trigger == "vk:20"
    assert quiet_controller.trigger.active == "vk:20"
    assert quiet_controller.config.custom_triggers == ["mouse_x2", "vk:20"]
    assert window.voice_bar._trigger_label == "空格"
    custom = window._custom_trigger_buttons
    assert [btn.text() for btn in custom.values()] == ["鼠标 X2", "空格"]
    assert custom["vk:20"].isChecked() is True
    assert custom["mouse_x2"].isChecked() is False
    assert add.isChecked() is False
    assert add.isHidden() is False
    assert window._trigger_hint.isHidden() is True
    saved = ConfigStore(paths.config_file).load()
    assert saved.trigger == "vk:20"
    assert saved.custom_triggers == ["mouse_x2", "vk:20"]

    # The square + stays next to the collected keys and can add a third one.
    add.click()
    assert add.isChecked() is True
    assert all(btn.isChecked() is False for btn in window._trigger_buttons.values())
    quiet_controller.bridge.captured.emit("vk:7b")
    custom = window._custom_trigger_buttons
    assert quiet_controller.config.custom_triggers == ["mouse_x2", "vk:20", "vk:7b"]
    assert [btn.text() for btn in custom.values()] == ["鼠标 X2", "空格", "F12"]
    assert [key for key, btn in custom.items() if btn.isChecked()] == ["vk:7b"]
    assert add.isChecked() is False
    assert ConfigStore(paths.config_file).load().custom_triggers == ["mouse_x2", "vk:20", "vk:7b"]

    # Capturing an already collected key re-selects it without duplicating it.
    add.click()
    quiet_controller.bridge.captured.emit("vk:20")
    custom = window._custom_trigger_buttons
    assert quiet_controller.config.custom_triggers == ["mouse_x2", "vk:20", "vk:7b"]
    assert list(custom) == ["mouse_x2", "vk:20", "vk:7b"]
    assert custom["vk:20"].isChecked() is True
    assert quiet_controller.config.trigger == "vk:20"


def test_custom_trigger_cancel_presets_and_switching(qapp, window, quiet_controller):
    quiet_controller.trigger._listeners = [object(), object()]
    presets = window._trigger_buttons
    add = window._add_trigger_button
    add.click()
    quiet_controller.trigger.cancel_capture()
    quiet_controller.bridge.capture_cancelled.emit()
    assert quiet_controller.trigger.capturing is False
    assert quiet_controller.config.trigger == "mouse_x2"
    assert quiet_controller.config.custom_triggers == ["mouse_x2"]
    assert window._custom_trigger_buttons["mouse_x2"].isChecked() is True
    assert add.isChecked() is False
    assert window._trigger_hint.isHidden() is True

    presets["caps_lock"].click()
    assert quiet_controller.config.trigger == "caps_lock"
    assert window.voice_bar._trigger_label == "Caps Lock"
    assert presets["caps_lock"].isChecked() is True
    assert window._custom_trigger_buttons["mouse_x2"].isChecked() is False
    assert window._custom_trigger_buttons["mouse_x2"].isHidden() is False

    # Capturing a preset only switches to it; it is not duplicated as custom.
    add.click()
    quiet_controller.bridge.captured.emit("caps_lock")
    assert quiet_controller.config.trigger == "caps_lock"
    assert quiet_controller.config.custom_triggers == ["mouse_x2"]
    assert presets["caps_lock"].isChecked() is True
    assert list(window._custom_trigger_buttons) == ["mouse_x2"]

    # Saved custom keys can be selected again with one click.
    window._custom_trigger_buttons["mouse_x2"].click()
    assert quiet_controller.config.trigger == "mouse_x2"
    assert window._custom_trigger_buttons["mouse_x2"].isChecked() is True
    assert presets["caps_lock"].isChecked() is False

    add.click()
    quiet_controller.bridge.captured.emit("vk:7b")
    assert quiet_controller.config.trigger == "vk:7b"
    assert window.voice_bar._trigger_label == "F12"
    assert quiet_controller.config.custom_triggers == ["mouse_x2", "vk:7b"]
    assert window._custom_trigger_buttons["vk:7b"].isChecked() is True
    assert presets["caps_lock"].isChecked() is False

    presets["caps_lock"].click()
    assert quiet_controller.config.trigger == "caps_lock"
    assert all(btn.isChecked() is False for btn in window._custom_trigger_buttons.values())
    assert presets["caps_lock"].isChecked() is True


def test_custom_key_hover_reveals_remove_badge_then_click_removes_it(qapp, window, quiet_controller, paths):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    from yuluo.config import ConfigStore
    from yuluo.ui.widgets import TriggerChip

    quiet_controller.trigger._listeners = [object(), object()]
    add = window._add_trigger_button
    add.click()
    quiet_controller.bridge.captured.emit("vk:20")
    window.resize(1140, 770)
    window.show()
    QTest.qWait(100)
    chip = window._custom_trigger_buttons["vk:20"]
    assert isinstance(chip, TriggerChip)
    assert chip.isChecked() is True
    assert chip.remove_visible() is False

    # A brief pass over the chip does not flash the badge; leaving cancels it.
    QTest.mouseMove(chip, QPoint(chip.width() // 2, chip.height() // 2))
    QTest.qWait(140)
    assert chip.remove_visible() is False
    QTest.mouseMove(window.page_title, QPoint(4, 4))
    QTest.qWait(TriggerChip.HOVER_DELAY_MS + 80)
    assert chip.remove_visible() is False

    # Resting on it reveals a small badge inside the bottom-right corner.
    QTest.mouseMove(chip, QPoint(chip.width() // 2, chip.height() // 2))
    QTest.qWait(TriggerChip.HOVER_DELAY_MS + 100)
    assert chip.remove_visible() is True
    grab = chip.grab()
    assert grab.width() == chip.width() and grab.height() == chip.height()

    # Clicking that badge removes the active custom key instead of selecting it
    # again. The remaining saved custom key takes over; no preset is auto-picked.
    badge = QPoint(chip.width() - 8, chip.height() - 8)
    QTest.mouseClick(chip, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, badge)
    QTest.qWait(50)
    assert quiet_controller.config.custom_triggers == ["mouse_x2"]
    assert quiet_controller.config.trigger == "mouse_x2"
    assert quiet_controller.trigger.active == "mouse_x2"
    assert list(window._custom_trigger_buttons) == ["mouse_x2"]
    assert window._custom_trigger_buttons["mouse_x2"].isChecked() is True
    assert window.voice_bar._trigger_label == "鼠标 X2"
    assert "空格" in window._toast.text() and "鼠标 X2" in window._toast.text()
    saved = ConfigStore(paths.config_file).load()
    assert saved.custom_triggers == ["mouse_x2"] and saved.trigger == "mouse_x2"
    window.hide()


def test_removing_custom_keys_guards_the_last_active_one_and_persists(qapp, window, quiet_controller, paths):
    from yuluo.config import ConfigStore

    quiet_controller.trigger._listeners = [object(), object()]
    add = window._add_trigger_button
    add.click()
    quiet_controller.bridge.captured.emit("vk:20")
    add.click()
    quiet_controller.bridge.captured.emit("vk:7b")
    assert quiet_controller.config.custom_triggers == ["mouse_x2", "vk:20", "vk:7b"]
    assert quiet_controller.config.trigger == "vk:7b"

    # An inactive custom key disappears without disturbing the active F12.
    window._custom_trigger_buttons["mouse_x2"].remove_requested.emit()
    assert quiet_controller.config.custom_triggers == ["vk:20", "vk:7b"]
    assert quiet_controller.config.trigger == "vk:7b"
    assert [btn.text() for btn in window._custom_trigger_buttons.values()] == ["空格", "F12"]
    assert window._custom_trigger_buttons["vk:7b"].isChecked() is True
    assert add.isHidden() is False

    # Deleting the active F12 with another custom key present hands over to it.
    window._custom_trigger_buttons["vk:7b"].remove_requested.emit()
    assert quiet_controller.config.custom_triggers == ["vk:20"]
    assert quiet_controller.config.trigger == "vk:20"
    assert quiet_controller.trigger.active == "vk:20"
    assert window._custom_trigger_buttons["vk:20"].isChecked() is True
    assert window.voice_bar._trigger_label == "空格"
    assert "F12" in window._toast.text()

    # The only active custom key cannot be removed: that would silently arm a preset.
    window._custom_trigger_buttons["vk:20"].remove_requested.emit()
    assert quiet_controller.config.custom_triggers == ["vk:20"]
    assert quiet_controller.config.trigger == "vk:20"
    assert list(window._custom_trigger_buttons) == ["vk:20"]
    assert window._custom_trigger_buttons["vk:20"].isChecked() is True
    assert "先切换" in window._toast.text()

    # Once a preset is active, the last inactive custom key can be removed cleanly.
    window._trigger_buttons["caps_lock"].click()
    window._custom_trigger_buttons["vk:20"].remove_requested.emit()
    assert quiet_controller.config.custom_triggers == []
    assert quiet_controller.config.trigger == "caps_lock"
    assert quiet_controller.trigger.active == "caps_lock"
    assert window._custom_trigger_buttons == {}
    assert add.isHidden() is False and add.isChecked() is False
    assert window._trigger_buttons["caps_lock"].isChecked() is True
    saved = ConfigStore(paths.config_file).load()
    assert saved.custom_triggers == [] and saved.trigger == "caps_lock"


def test_custom_remove_badge_is_disabled_while_capturing_a_new_key(qapp, window, quiet_controller):
    quiet_controller.trigger._listeners = [object(), object()]
    chip = window._custom_trigger_buttons["mouse_x2"]
    assert chip._remove_enabled is True
    window._add_trigger_button.click()
    assert quiet_controller.trigger.capturing is True
    assert chip._remove_enabled is False
    assert chip.remove_visible() is False
    window._add_trigger_button.click()
    assert chip._remove_enabled is True


def test_history_is_one_compact_list_with_latest_first(qapp, window, quiet_controller):
    from PySide6.QtWidgets import QLabel, QPushButton

    quiet_controller.config.history = [
        _entry("最新的一条", clock="15:40:12"),
        _entry("没送达的一条", clock="15:38:04", delivered=False),
        _entry("普通记录", clock="09:05:33"),
    ]
    window._rebuild_history()
    rows = window.history_rows
    assert len(rows) == 3

    # The newest entry sits at the top of the same list, with a small text badge.
    assert rows[0].property("latest") == "true"
    assert rows[1].property("latest") == "false"
    assert rows[0]._text == "最新的一条"
    assert [r.findChild(QLabel, "historyTime").text() for r in rows] == ["15:40:12", "15:38:04", "09:05:33"]
    assert rows[0].findChild(QLabel, "latestChip") is not None
    assert rows[1].findChild(QLabel, "latestChip") is None
    # Un-delivered items are marked in the same row, no separate area.
    assert "未自动输入" in rows[1].findChild(QLabel, "notDelivered").text()
    assert rows[0].findChild(QLabel, "notDelivered") is None
    # Short text is not expandable.
    assert rows[0]._expand_btn is None

    copied, again = [], []
    rows[0].copy_requested.connect(copied.append)
    rows[0].redeliver_requested.connect(again.append)
    buttons = {b.text(): b for b in rows[0].findChildren(QPushButton)}
    buttons["复制"].click()
    buttons["重新输入"].click()
    assert copied == ["最新的一条"]
    assert again == ["最新的一条"]


def test_long_history_text_expands_and_collapses_in_place(qapp, window, quiet_controller):
    long_text = "第一行内容，带一个换行。\n" + "这是一段很长的听写内容。" * 12
    quiet_controller.config.history = [_entry(long_text), _entry("短文本")]
    window._rebuild_history()
    long_row = window.history_rows[0]
    assert long_row._expand_btn is not None
    assert long_row._expand_btn.text() == "展开全文"
    assert long_row.is_expanded() is False
    assert long_row._text_label.wordWrap() is False

    long_row._expand_btn.click()
    assert long_row.is_expanded() is True
    assert long_row._expand_btn.text() == "收起"
    assert long_row._text_label.wordWrap() is True
    assert long_row._text_label.text() == long_text

    # Clicking the text itself toggles back as well.
    long_row._toggle_expanded()
    assert long_row.is_expanded() is False
    assert long_row._expand_btn.text() == "展开全文"
    assert window.history_rows[1]._expand_btn is None


def test_empty_history_is_a_single_quiet_hint(qapp, window):
    from PySide6.QtWidgets import QLabel

    window._rebuild_history()
    assert window.history_rows == []
    hints = [lab for lab in window.stack.widget(1).findChildren(QLabel, "emptyState") if "还没有听写记录" in lab.text()]
    assert len(hints) == 1


def test_light_and_dark_palettes_have_readable_contrast():
    import re

    from yuluo.ui import theme

    def luminance(hex_color):
        channels = [int(hex_color[i : i + 2], 16) / 255.0 for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    def contrast(a, b):
        high, low = sorted((luminance(a), luminance(b)), reverse=True)
        return (high + 0.05) / (low + 0.05)

    warm_keys = {
        "voice_listening_bg",
        "voice_listening_border",
        "voice_listening_hover_border",
        "voice_listening_subtle",
        "voice_listening_wave",
        "voice_pressed",
        "voice_pressed_border",
        "hud_accent",
    }
    light, dark = theme.palette("light"), theme.palette("dark")
    assert set(light) == set(dark), "both palettes must expose the same tokens"
    assert theme.current_theme() == "light"
    assert theme.set_theme("dark") == "dark" and theme.current_theme() == "dark"
    assert "#0F1110" in theme.stylesheet()
    assert theme.palette("dark")["bg"] == "#0F1110"
    assert theme.set_theme("light") == "light" and theme.current_theme() == "light"

    for mode in ("light", "dark"):
        colors = theme.palette(mode)
        for legacy_green in ("#0D9488", "#0F766E", "#14B8A6", "#D9F99D"):
            assert legacy_green not in colors.values()
        for name, value in colors.items():
            if not isinstance(value, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                continue
            red, green, blue = (int(value[i : i + 2], 16) for i in (1, 3, 5))
            spread = max(red, green, blue) - min(red, green, blue)
            if name in warm_keys:
                # Warm amber exists only for the listening indicator and HUD accent.
                # Soft tints (for example #FFF4EA) are allowed alongside the stronger accent.
                assert red > green > blue, (mode, name, value)
            elif mode == "light":
                assert spread == 0, f"light palette token {name} should stay neutral: {value}"
            else:
                # The black theme uses subtly green-tinted charcoal, never a saturated hue.
                assert spread <= 20, f"dark palette token {name} leaks a strong hue: {value}"

        # Generous contrast for primary, secondary and tertiary copy on every surface.
        for fg, bg in (
            ("on_primary", "primary"),
            ("ink", "surface"),
            ("body", "surface"),
            ("copy", "surface"),
            ("muted", "surface"),
            ("faint", "surface"),
            ("body", "surface_soft"),
            ("guide_text", "guide_bg"),
            ("guide_label", "guide_bg"),
            ("sidebar_text", "sidebar_bg"),
            ("sidebar_muted", "sidebar_bg"),
            ("toast_fg", "toast_bg"),
            ("toast_error_fg", "toast_error_bg"),
            ("tooltip_fg", "tooltip_bg"),
        ):
            assert contrast(colors[fg], colors[bg]) >= 4.5, (mode, fg, bg)

        # Neutral resting voice bar, warm listening bar: both readable in either theme.
        for fg in ("voice_idle_ink", "voice_idle_hint", "voice_idle_muted"):
            assert contrast(colors[fg], colors["voice_idle"]) >= 4.5, (mode, fg)
        for fg in ("voice_listening_ink", "voice_listening_subtle"):
            assert contrast(colors[fg], colors["voice_listening_bg"]) >= 4.5, (mode, fg)
        for fg in ("hud_fg", "hud_muted", "hud_dim"):
            assert contrast(colors[fg], colors["hud_bg"]) >= 4.5, (mode, fg)
