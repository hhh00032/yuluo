from __future__ import annotations

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from yuluo.config import ConfigStore
from yuluo.controller import AppController
from yuluo.i18n import current_language
from yuluo.ui import theme


@pytest.fixture
def quiet_controller(qapp, paths, monkeypatch):
    monkeypatch.setattr("yuluo.controller.TriggerManager.start", lambda self: None)
    monkeypatch.setattr("yuluo.controller.TriggerManager.stop", lambda self: None)
    ctrl = AppController(paths)
    yield ctrl
    ctrl.shutdown()


def _settle():
    QTest.qWait(40)


def test_translation_tables_cover_the_same_keys_and_language_is_validated():
    from yuluo import i18n

    assert set(i18n._ZH) == set(i18n._EN)
    assert i18n.normalize_language("zh") == "zh"
    assert i18n.normalize_language("en") == "en"
    for invalid in ("", "EN", "fr", None, 42):
        assert i18n.normalize_language(invalid) is None
    assert i18n.tr("nav.settings", language="zh") == "语音设置"
    assert i18n.tr("nav.settings", language="en") == "Voice settings"


def test_language_and_background_share_one_card_between_voice_bar_and_wake_key(
    qapp, quiet_controller, paths
):
    from yuluo.ui.main_window import MainWindow

    window = MainWindow(quiet_controller, paths)
    try:
        assert window._current_page == 0
        assert window.page_title.text() == "语音设置"
        languages = window._ui_language_buttons
        backgrounds = window._theme_palette_buttons
        assert list(languages) == ["zh", "en"]
        assert list(backgrounds) == ["light", "dark"]
        assert [b.text() for b in languages.values()] == ["简体中文", "English"]
        assert [b.text() for b in backgrounds.values()] == ["白色", "黑色"]
        assert languages["zh"].isChecked() and not languages["en"].isChecked()
        assert backgrounds["light"].isChecked() and not backgrounds["dark"].isChecked()

        # Both choices live in the same card, directly below the slim voice bar.
        appearance_card = languages["zh"].parentWidget()
        assert appearance_card is not None
        assert appearance_card is backgrounds["light"].parentWidget()
        assert appearance_card is backgrounds["dark"].parentWidget()
        host = window.voice_bar.parentWidget()
        layout = host.layout()
        assert layout.indexOf(appearance_card) == 1
        wake_card = layout.itemAt(2).widget()
        assert wake_card is not appearance_card
        assert wake_card.isAncestorOf(window._trigger_buttons["caps_lock"])
        assert wake_card.isAncestorOf(window._language_combo)
    finally:
        window._quitting = True
        window._hud.hide_hud()
        window.deleteLater()
        qapp.processEvents()


def test_language_switch_rebuilds_immediately_persists_and_keeps_user_state(
    qapp, quiet_controller, paths
):
    from yuluo.ui.main_window import MainWindow

    window = MainWindow(quiet_controller, paths)
    try:
        # Change a real listening preference; it must survive the visual rebuild.
        window._toggles["save_audio"].click()
        assert quiet_controller.config.save_audio is True

        window._ui_language_buttons["en"].click()
        _settle()
        assert current_language() == "en"
        assert quiet_controller.config.ui_language == "en"
        assert ConfigStore(paths.config_file).load().ui_language == "en"
        assert window.page_title.text() == "Voice settings"
        assert window.page_subtitle.text() == "Wake key, recognition & output"
        assert window._ui_language_buttons["en"].isChecked()
        assert window._theme_palette_buttons["light"].isChecked()
        assert [b.text() for b in window._theme_palette_buttons.values()] == ["White", "Black"]
        assert window._toggles["save_audio"].isChecked() is True
        assert quiet_controller.config.theme == "light"
        assert theme.current_theme() == "light"
        assert window.voice_bar.accessibleName() == "Engine not started"
        assert window.voice_bar.toolTip() == "Please wait"
        assert window.hot_editor.toPlainText() == quiet_controller.config.hotwords

        window._ui_language_buttons["zh"].click()
        _settle()
        assert current_language() == "zh"
        assert ConfigStore(paths.config_file).load().ui_language == "zh"
        assert window.page_title.text() == "语音设置"
        assert window._ui_language_buttons["zh"].isChecked()
        assert window._toggles["save_audio"].isChecked() is True
    finally:
        window._quitting = True
        window._hud.hide_hud()
        window.deleteLater()
        qapp.processEvents()


def test_dark_background_applies_in_place_and_both_preferences_survive_restart(
    qapp, quiet_controller, paths
):
    from yuluo.i18n import set_language
    from yuluo.ui.main_window import MainWindow

    window = MainWindow(quiet_controller, paths)
    try:
        window._select_page(2)
        assert window.page_title.text() == "热词与规则"
        window._theme_palette_buttons["dark"].click()
        _settle()
        assert theme.current_theme() == "dark"
        assert theme.COLORS["bg"] == "#0F1110"
        assert quiet_controller.config.theme == "dark"
        assert ConfigStore(paths.config_file).load().theme == "dark"
        assert QApplication.instance().styleSheet() == theme.stylesheet()
        assert window._ui_theme == "dark"
        # The current page and its content are preserved through the theme change.
        assert window._current_page == 2
        assert window.stack.currentIndex() == 2
        assert window.page_title.text() == "热词与规则"
        assert window._theme_palette_buttons["dark"].isChecked()
        assert window._ui_language_buttons["zh"].isChecked()
        assert window.hot_editor.toPlainText() == quiet_controller.config.hotwords

        # A language switch in dark mode must not reset the chosen background.
        window._ui_language_buttons["en"].click()
        _settle()
        assert current_language() == "en"
        assert theme.current_theme() == "dark"
        assert window._current_page == 2
        assert window.page_title.text() == "Words & rules"
        assert window._ui_language_buttons["en"].isChecked()
        assert window._theme_palette_buttons["dark"].isChecked()
        assert [b.text() for b in window._theme_palette_buttons.values()] == ["White", "Black"]

        saved = ConfigStore(paths.config_file).load()
        assert (saved.ui_language, saved.theme) == ("en", "dark")
        # Simulate a fresh process applying the saved values before building the UI.
        set_language("zh")
        theme.set_theme("light")
        set_language(saved.ui_language)
        theme.set_theme(saved.theme)
        assert (current_language(), theme.current_theme()) == ("en", "dark")
    finally:
        window._quitting = True
        window._hud.hide_hud()
        window.deleteLater()
        qapp.processEvents()
