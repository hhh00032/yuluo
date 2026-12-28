from __future__ import annotations

import pytest

from yuluo.config import ConfigStore
from yuluo.controller import AppController


@pytest.fixture
def quiet_controller(qapp, paths, monkeypatch):
    monkeypatch.setattr("yuluo.controller.TriggerManager.start", lambda self: None)
    monkeypatch.setattr("yuluo.controller.TriggerManager.stop", lambda self: None)
    ctrl = AppController(paths)
    yield ctrl
    ctrl.shutdown()


def test_hud_is_off_by_default_even_while_listening(qapp, quiet_controller):
    from yuluo.ui.hud import Hud

    hud = Hud(quiet_controller)
    hud.set_enabled(bool(quiet_controller.config.show_hud))
    assert quiet_controller.config.show_hud is False

    hud.on_state_changed("listening")
    hud.on_state_changed("recognizing")
    hud.show_result({"ok": True, "text": "不应该显示"})
    assert hud.isVisible() is False
    assert hud._mode == "hidden"


def test_optional_hud_can_be_enabled_and_switched_off_immediately(qapp, quiet_controller):
    from yuluo.ui.hud import Hud

    hud = Hud(quiet_controller)
    hud.set_enabled(True)
    hud.on_state_changed("listening")
    assert hud.isVisible() is True
    assert hud._mode == "listening"

    hud.show_result({"ok": True, "text": "示例"})
    assert hud.isVisible() is True
    assert hud._mode == "result"

    hud.set_enabled(False)
    assert hud.isVisible() is False
    assert hud._mode == "hidden"
    hud.on_state_changed("recognizing")
    assert hud.isVisible() is False


def test_optional_hud_keeps_warm_accent_for_listening_only(qapp, quiet_controller):
    from yuluo.ui import theme
    from yuluo.ui.hud import Hud

    def pixel_counts(widget):
        image = widget.grab().toImage()
        opaque = warm = 0
        for y in range(image.height()):
            for x in range(image.width()):
                color = image.pixelColor(x, y)
                if color.alpha() == 0:
                    continue
                opaque += 1
                red, green, blue = color.red(), color.green(), color.blue()
                # The dark palette's charcoal has a faint green tint. The HUD's
                # warm accent is the only colour that leans strongly towards red.
                if red > green > blue and red - blue >= 30:
                    warm += 1
        return opaque, warm

    hud = Hud(quiet_controller)
    hud.set_enabled(True)
    try:
        quiet_controller.level = 0.65
        hud._phase = 0.8
        for mode in ("light", "dark"):
            theme.set_theme(mode)
            hud.hide_hud()
            hud.on_state_changed("recognizing")
            qapp.processEvents()
            opaque, warm = pixel_counts(hud)
            assert opaque > 0
            assert warm == 0, f"{mode}: neutral HUD states must not show the warm accent"

            hud._started = 0.0
            hud.on_state_changed("listening")
            qapp.processEvents()
            assert hud.isVisible() is True
            opaque, warm = pixel_counts(hud)
            assert 200 < warm < opaque * 0.35, "amber is a modest accent, not a repaint"
    finally:
        hud.set_enabled(False)
        hud.deleteLater()


def test_settings_toggle_exists_defaults_off_and_persists(qapp, quiet_controller, paths):
    from yuluo.ui.main_window import MainWindow

    window = MainWindow(quiet_controller, paths)
    try:
        toggle = window._toggles["show_hud"]
        assert toggle.isChecked() is False
        assert window._hud._enabled is False
        assert "默认关闭" in toggle.toolTip() or quiet_controller.config.show_hud is False

        toggle.setChecked(True)
        assert quiet_controller.config.show_hud is True
        assert window._hud._enabled is True
        assert ConfigStore(paths.config_file).load().show_hud is True

        toggle.setChecked(False)
        assert quiet_controller.config.show_hud is False
        assert window._hud._enabled is False
        assert ConfigStore(paths.config_file).load().show_hud is False
    finally:
        window._quitting = True
        window._hud.hide_hud()
        window.deleteLater()
