"""Global trigger routing, following pynput's real hook-suppression protocol.

No test installs an operating-system hook or injects mouse input.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from yuluo import trigger as trigger_mod
from yuluo.trigger import (
    TriggerBridge,
    TriggerManager,
    WM_KEYDOWN,
    WM_KEYUP,
    WM_LBUTTONDOWN,
    WM_LBUTTONUP,
    WM_MBUTTONDOWN,
    WM_MBUTTONUP,
    WM_RBUTTONDOWN,
    WM_RBUTTONUP,
    WM_SYSKEYDOWN,
    WM_XBUTTONDOWN,
    WM_XBUTTONUP,
)
from yuluo.trigger_spec import (
    canonical_trigger,
    captured_key_trigger,
    captured_mouse_trigger,
    is_preset,
    trigger_label,
    trigger_spec,
)


class HookSuppressed(Exception):
    """Stand-in for pynput's control-flow exception that blocks the OS event."""


class FakeListener:
    def __init__(self):
        self.suppressed = 0
        self.stopped = 0

    def suppress_event(self):
        self.suppressed += 1
        raise HookSuppressed()

    def stop(self):
        self.stopped += 1


def swallowed(call, *args):
    """A filtered event must escape the hook as an exception, not be caught."""
    with pytest.raises(HookSuppressed):
        call(*args)


def make_manager(active="mouse_x2"):
    bridge = TriggerBridge()
    events = []
    bridge.pressed.connect(lambda: events.append("pressed"))
    bridge.released.connect(lambda: events.append("released"))
    bridge.cancelled.connect(lambda: events.append("cancelled"))
    bridge.captured.connect(lambda value: events.append(("captured", value)))
    bridge.capture_cancelled.connect(lambda: events.append("capture_cancelled"))
    manager = TriggerManager(bridge, active)
    keyboard_listener, mouse_listener = FakeListener(), FakeListener()
    manager._listeners = [keyboard_listener, mouse_listener]
    return manager, events, keyboard_listener, mouse_listener


def key(vk):
    return SimpleNamespace(vkCode=vk)


def xbutton(button):
    return SimpleNamespace(mouseData=button << 16)


def forbidden_mouse(*args, **kwargs):
    raise AssertionError("唤醒键绝不能创建鼠标控制器或注入点击")


def test_trigger_spec_labels_and_validation():
    assert canonical_trigger("caps_lock") == "caps_lock"
    assert canonical_trigger("VK:7B") == "vk:7b"
    assert canonical_trigger("vk:1b") is None
    assert canonical_trigger("vk:07") is None
    assert canonical_trigger("vk:ff") is None
    assert canonical_trigger("mouse_left") is None
    assert canonical_trigger(None) is None
    assert trigger_spec("caps_lock") == {"kind": "keyboard", "vk": 0x14}
    assert trigger_spec("right_alt") == {"kind": "keyboard", "vk": 0xA5}
    assert trigger_spec("f2") == {"kind": "keyboard", "vk": 0x71}
    assert trigger_spec("vk:a0") == {"kind": "keyboard", "vk": 0xA0}
    assert trigger_spec("mouse_x2") == {"kind": "mouse", "button": "x2"}
    assert trigger_label("caps_lock") == "Caps Lock"
    assert trigger_label("right_alt") == "右 Alt"
    assert trigger_label("f2") == "F2"
    assert trigger_label("mouse_x2") == "鼠标 X2"
    assert trigger_label("mouse_x1") == "鼠标 X1"
    assert trigger_label("mouse_middle") == "鼠标中键"
    assert trigger_label("vk:41") == "A"
    assert trigger_label("vk:7b") == "F12"
    assert trigger_label("vk:20") == "空格"
    assert captured_key_trigger(0x7B) == "vk:7b"
    assert captured_key_trigger(0xA5) == "right_alt"
    assert captured_mouse_trigger("x2") == "mouse_x2"
    assert captured_mouse_trigger("right") == "mouse_right"
    assert captured_mouse_trigger("left") is None
    assert is_preset("caps_lock") is True
    assert is_preset("vk:41") is False
    assert is_preset("mouse_x2") is False


def test_keyboard_preset_short_press_cancels_and_long_press_releases(monkeypatch):
    now = 10.0
    monkeypatch.setattr(trigger_mod.time, "monotonic", lambda: now)
    manager, events, keyboard, mouse = make_manager("caps_lock")
    swallowed(manager._keyboard_filter, WM_KEYDOWN, key(0x14))
    assert keyboard.suppressed == 1
    # Auto-repeat while held is swallowed but must not start a second dictation.
    swallowed(manager._keyboard_filter, WM_KEYDOWN, key(0x14))
    assert events == ["pressed"]
    swallowed(manager._keyboard_filter, WM_KEYUP, key(0x14))
    assert events == ["pressed", "cancelled"]
    assert mouse.suppressed == 0

    now = 20.0
    swallowed(manager._keyboard_filter, WM_SYSKEYDOWN, key(0x14))
    assert events == ["pressed", "cancelled", "pressed"]
    now = 20.4
    swallowed(manager._keyboard_filter, WM_KEYUP, key(0x14))
    assert events == ["pressed", "cancelled", "pressed", "released"]
    assert keyboard.suppressed == 5


def test_unrelated_keys_and_unarmed_triggers_pass_through(monkeypatch):
    now = 10.0
    monkeypatch.setattr(trigger_mod.time, "monotonic", lambda: now)
    manager, events, keyboard, _ = make_manager("f2")
    assert manager._keyboard_filter(WM_KEYDOWN, key(0x72)) is True
    assert keyboard.suppressed == 0
    manager.set_armed(False)
    assert manager._keyboard_filter(WM_KEYDOWN, key(0x71)) is True
    assert manager._keyboard_filter(WM_KEYUP, key(0x71)) is True
    assert events == []
    # Releasing a press that started while armed is still consumed.
    manager.set_armed(True)
    swallowed(manager._keyboard_filter, WM_KEYDOWN, key(0x71))
    manager.set_armed(False)
    swallowed(manager._keyboard_filter, WM_KEYUP, key(0x71))
    assert events == ["pressed", "cancelled"]
    assert keyboard.suppressed == 2


@pytest.mark.parametrize(
    ("active", "button", "down_message", "up_message", "data"),
    [
        ("mouse_x2", "x2", WM_XBUTTONDOWN, WM_XBUTTONUP, xbutton(2)),
        ("mouse_x1", "x1", WM_XBUTTONDOWN, WM_XBUTTONUP, xbutton(1)),
        ("mouse_right", "right", WM_RBUTTONDOWN, WM_RBUTTONUP, SimpleNamespace(mouseData=0)),
        ("mouse_middle", "middle", WM_MBUTTONDOWN, WM_MBUTTONUP, SimpleNamespace(mouseData=0)),
    ],
)
def test_active_mouse_button_is_swallowed_without_short_press_click(
    monkeypatch, active, button, down_message, up_message, data
):
    monkeypatch.setattr(trigger_mod.mouse, "Controller", forbidden_mouse)
    manager, events, keyboard, mouse = make_manager(active)

    swallowed(manager._mouse_filter, down_message, data)
    assert events == ["pressed"]
    assert mouse.suppressed == 1
    # Auto-repeat / double-click while held is also consumed silently.
    swallowed(manager._mouse_filter, down_message, data)
    assert events == ["pressed"]
    assert mouse.suppressed == 2
    # A tap shorter than 0.28 s cancels the dictation and injects nothing.
    swallowed(manager._mouse_filter, up_message, data)
    assert events == ["pressed", "cancelled"]
    assert mouse.suppressed == 3
    assert keyboard.suppressed == 0


def test_mouse_long_press_releases_and_never_creates_a_controller(monkeypatch):
    now = 10.0
    monkeypatch.setattr(trigger_mod.time, "monotonic", lambda: now)
    monkeypatch.setattr(trigger_mod.mouse, "Controller", forbidden_mouse)
    manager, events, keyboard, mouse = make_manager("mouse_x2")

    swallowed(manager._mouse_filter, WM_XBUTTONDOWN, xbutton(2))
    now = 10.5
    swallowed(manager._mouse_filter, WM_XBUTTONUP, xbutton(2))
    assert events == ["pressed", "released"]
    assert mouse.suppressed == 2
    assert keyboard.suppressed == 0


def test_other_mouse_buttons_and_left_click_pass_through(monkeypatch):
    monkeypatch.setattr(trigger_mod.mouse, "Controller", forbidden_mouse)
    manager, events, keyboard, mouse = make_manager("mouse_x2")
    neutral = SimpleNamespace(mouseData=0)
    for message in (WM_LBUTTONDOWN, WM_LBUTTONUP, WM_RBUTTONDOWN, WM_RBUTTONUP, WM_MBUTTONDOWN, WM_MBUTTONUP):
        assert manager._mouse_filter(message, neutral) is True
    assert manager._mouse_filter(WM_XBUTTONDOWN, xbutton(1)) is True
    assert manager._mouse_filter(WM_XBUTTONUP, xbutton(1)) is True
    assert events == []
    assert mouse.suppressed == 0
    assert keyboard.suppressed == 0


def test_pause_passes_new_clicks_but_still_swallows_a_held_release(monkeypatch):
    now = 10.0
    monkeypatch.setattr(trigger_mod.time, "monotonic", lambda: now)
    manager, events, _, mouse = make_manager("mouse_x2")
    manager.set_armed(False)
    assert manager._mouse_filter(WM_XBUTTONDOWN, xbutton(2)) is True
    assert manager._mouse_filter(WM_XBUTTONUP, xbutton(2)) is True
    assert events == []
    assert mouse.suppressed == 0

    manager.set_armed(True)
    swallowed(manager._mouse_filter, WM_XBUTTONDOWN, xbutton(2))
    manager.set_armed(False)
    swallowed(manager._mouse_filter, WM_XBUTTONUP, xbutton(2))
    assert events == ["pressed", "cancelled"]
    assert mouse.suppressed == 2
    # Once idle and paused, the side button is an ordinary button again.
    assert manager._mouse_filter(WM_XBUTTONDOWN, xbutton(2)) is True
    assert manager._mouse_filter(WM_XBUTTONUP, xbutton(2)) is True
    assert mouse.suppressed == 2


def test_switching_to_keyboard_restores_mouse_and_stop_unregisters_hooks():
    manager, events, keyboard, mouse = make_manager("mouse_x2")
    manager.set_active("f2")
    assert manager._mouse_filter(WM_XBUTTONDOWN, xbutton(2)) is True
    assert manager._mouse_filter(WM_XBUTTONUP, xbutton(2)) is True
    assert events == []
    assert mouse.suppressed == 0

    swallowed(manager._keyboard_filter, WM_KEYDOWN, key(0x71))
    swallowed(manager._keyboard_filter, WM_KEYUP, key(0x71))
    assert events == ["pressed", "cancelled"]
    assert keyboard.suppressed == 2

    events.clear()
    manager.set_active("mouse_x2")
    swallowed(manager._mouse_filter, WM_XBUTTONDOWN, xbutton(2))
    assert events == ["pressed"]
    manager.stop()
    assert manager._listeners == []
    assert keyboard.stopped == 1
    assert mouse.stopped == 1


def test_capture_requires_listeners_and_cancel_restores_normal_hooks():
    manager, events, _, mouse = make_manager("mouse_x2")
    manager._listeners = []
    assert manager.begin_capture() is False
    manager._listeners = [FakeListener(), mouse]
    assert manager.begin_capture() is True
    assert manager.capturing is True
    manager.cancel_capture()
    assert manager.capturing is False
    # The old side-button trigger still works after abandoning a capture.
    swallowed(manager._mouse_filter, WM_XBUTTONDOWN, xbutton(2))
    assert events == ["pressed"]


def test_capture_key_emits_once_and_swallows_hold_until_release():
    manager, events, keyboard, mouse = make_manager("mouse_x2")
    assert manager.begin_capture() is True
    swallowed(manager._keyboard_filter, WM_KEYDOWN, key(0x41))
    assert events == [("captured", "vk:41")]
    assert manager.capturing is False
    # Repeat while held is swallowed but must not emit another capture.
    swallowed(manager._keyboard_filter, WM_KEYDOWN, key(0x41))
    assert events == [("captured", "vk:41")]
    swallowed(manager._keyboard_filter, WM_KEYUP, key(0x41))
    assert manager._captured_key is None
    # Once released, the new trigger is just an ordinary key in other apps.
    assert manager._keyboard_filter(WM_KEYDOWN, key(0x41)) is True
    assert keyboard.suppressed == 3
    assert mouse.suppressed == 0


def test_capture_preset_key_and_escape_cancels():
    manager, events, keyboard, _ = make_manager("mouse_x2")
    manager.begin_capture()
    swallowed(manager._keyboard_filter, WM_KEYDOWN, key(0x14))
    assert events == [("captured", "caps_lock")]
    swallowed(manager._keyboard_filter, WM_KEYUP, key(0x14))

    events.clear()
    manager.begin_capture()
    swallowed(manager._keyboard_filter, WM_KEYDOWN, key(0x1B))
    assert events == ["capture_cancelled"]
    assert manager._captured_key is None
    assert manager._keyboard_filter(WM_KEYUP, key(0x1B)) is True
    assert keyboard.suppressed == 3


@pytest.mark.parametrize(
    ("button", "down_message", "up_message", "data", "expected"),
    [
        ("right", WM_RBUTTONDOWN, WM_RBUTTONUP, SimpleNamespace(mouseData=0), "mouse_right"),
        ("middle", WM_MBUTTONDOWN, WM_MBUTTONUP, SimpleNamespace(mouseData=0), "mouse_middle"),
        ("x1", WM_XBUTTONDOWN, WM_XBUTTONUP, xbutton(1), "mouse_x1"),
        ("x2", WM_XBUTTONDOWN, WM_XBUTTONUP, xbutton(2), "mouse_x2"),
    ],
)
def test_capture_other_mouse_buttons(button, down_message, up_message, data, expected):
    manager, events, keyboard, mouse = make_manager("mouse_x2")
    manager.begin_capture()
    swallowed(manager._mouse_filter, down_message, data)
    assert events == [("captured", expected)]
    assert manager._captured_mouse == button
    # The matching release belongs to the capture gesture and is swallowed.
    swallowed(manager._mouse_filter, up_message, data)
    assert manager._captured_mouse is None
    assert keyboard.suppressed == 0
    assert mouse.suppressed == 2


def test_left_click_cancels_capture_and_is_not_selected():
    manager, events, _, mouse = make_manager("mouse_x2")
    manager.begin_capture()
    swallowed(manager._mouse_filter, WM_LBUTTONDOWN, SimpleNamespace(mouseData=0))
    assert events == ["capture_cancelled"]
    assert manager._captured_mouse is None
    assert manager.capturing is False
    # After capture ends, a normal left click passes straight through.
    assert manager._mouse_filter(WM_LBUTTONDOWN, SimpleNamespace(mouseData=0)) is True
    assert manager._mouse_filter(WM_LBUTTONUP, SimpleNamespace(mouseData=0)) is True
    assert mouse.suppressed == 1


def test_first_press_wins_and_the_other_device_resumes_normally():
    manager, events, keyboard, mouse = make_manager("mouse_x2")
    manager.begin_capture()
    swallowed(manager._mouse_filter, WM_XBUTTONDOWN, xbutton(2))
    assert events == [("captured", "mouse_x2")]
    assert manager.capturing is False
    # After the mouse finishes capture, its release is still swallowed.
    swallowed(manager._mouse_filter, WM_XBUTTONUP, xbutton(2))
    # Other input is ordinary again.
    assert manager._keyboard_filter(WM_KEYDOWN, key(0x41)) is True
    assert keyboard.suppressed == 0
    events.clear()
    manager.begin_capture()
    swallowed(manager._keyboard_filter, WM_KEYDOWN, key(0x41))
    assert events == [("captured", "vk:41")]
    assert manager.capturing is False
    # Mouse events are ordinary again while the captured key is held.
    assert manager._mouse_filter(WM_RBUTTONDOWN, SimpleNamespace(mouseData=0)) is True
    assert mouse.suppressed == 2
