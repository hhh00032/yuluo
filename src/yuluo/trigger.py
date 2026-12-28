"""Global push-to-talk hooks and custom trigger capture."""

from __future__ import annotations

import ctypes
import logging
import threading
import time
from ctypes import wintypes
from typing import Any

from PySide6.QtCore import QObject, Signal
from pynput import keyboard, mouse

from .trigger_spec import (
    DEFAULT_TRIGGER,
    canonical_trigger,
    captured_key_trigger,
    captured_mouse_trigger,
    trigger_label,
    trigger_spec,
)

log = logging.getLogger(__name__)
_user32 = ctypes.windll.user32

WM_KEYDOWN, WM_KEYUP = 0x0100, 0x0101
WM_SYSKEYDOWN, WM_SYSKEYUP = 0x0104, 0x0105
WM_DISABLE_MODIFIED = (WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP)

WM_LBUTTONDOWN, WM_LBUTTONUP, WM_LBUTTONDBLCLK = 0x0201, 0x0202, 0x0203
WM_RBUTTONDOWN, WM_RBUTTONUP, WM_RBUTTONDBLCLK = 0x0204, 0x0205, 0x0206
WM_MBUTTONDOWN, WM_MBUTTONUP, WM_MBUTTONDBLCLK = 0x0207, 0x0208, 0x0209
WM_XBUTTONDOWN, WM_XBUTTONUP, WM_XBUTTONDBLCLK = 0x020B, 0x020C, 0x020D
VK_ESCAPE = 0x1B

_MOUSE_MESSAGES = {
    WM_LBUTTONDOWN: ("left", True),
    WM_LBUTTONUP: ("left", False),
    WM_LBUTTONDBLCLK: ("left", True),
    WM_RBUTTONDOWN: ("right", True),
    WM_RBUTTONUP: ("right", False),
    WM_RBUTTONDBLCLK: ("right", True),
    WM_MBUTTONDOWN: ("middle", True),
    WM_MBUTTONUP: ("middle", False),
    WM_MBUTTONDBLCLK: ("middle", True),
}
_X_MESSAGES = {
    WM_XBUTTONDOWN: True,
    WM_XBUTTONUP: False,
    WM_XBUTTONDBLCLK: True,
}


def xbutton_from_mouse_data(mouse_data: Any) -> str | None:
    return {1: "x1", 2: "x2"}.get((int(mouse_data or 0) >> 16) & 0xFFFF)


class TriggerBridge(QObject):
    pressed = Signal()
    released = Signal()
    cancelled = Signal()
    captured = Signal(str)
    capture_cancelled = Signal()


class TriggerManager:
    """Listen for the active trigger and capture a new one when asked."""

    def __init__(self, bridge: TriggerBridge | None = None, active: str = DEFAULT_TRIGGER):
        self.bridge = bridge or TriggerBridge()
        self.active: str = canonical_trigger(active) or DEFAULT_TRIGGER
        self.armed: bool = True
        self._capturing: bool = False
        self._captured_key: int | None = None
        self._captured_mouse: str | None = None
        self._down: bool = False
        self._mouse_down: bool = False
        self._t0: float = 0.0
        self._listeners: list[Any] = []
        self._lock = threading.Lock()

    @property
    def capturing(self) -> bool:
        with self._lock:
            return self._capturing

    def set_active(self, trigger: str) -> None:
        value = canonical_trigger(trigger)
        if value is None:
            return
        with self._lock:
            self.active = value
            self._capturing = False
            self._down = False
            self._mouse_down = False

    def set_armed(self, armed: bool) -> None:
        with self._lock:
            self.armed = bool(armed)

    def begin_capture(self) -> bool:
        with self._lock:
            if not self._listeners:
                return False
            self._capturing = True
        return True

    def cancel_capture(self) -> None:
        with self._lock:
            self._capturing = False

    def start(self) -> None:
        if self._listeners:
            return
        listener = keyboard.Listener(win32_event_filter=self._keyboard_filter)
        listener.start()
        mouse_listener = mouse.Listener(win32_event_filter=self._mouse_filter)
        mouse_listener.start()
        self._listeners = [listener, mouse_listener]
        log.info("全局唤醒键已就绪：%s", trigger_label(self.active))

    def stop(self) -> None:
        listeners, self._listeners = self._listeners, []
        for listener in listeners:
            listener.stop()
        with self._lock:
            self._capturing = False
            self._captured_key = None
            self._captured_mouse = None
            self._down = False
            self._mouse_down = False

    def _suppress(self, listener: Any) -> None:
        if listener is None:
            return
        # pynput stops the event only by letting this raise out of the hook.
        # Emit our signals first, then let the exception block the OS event.
        listener.suppress_event()

    def _keyboard_filter(self, msg: int, data: Any) -> bool:
        if msg not in WM_DISABLE_MODIFIED:
            return True
        vk = int(getattr(data, "vkCode", -1)) & 0xFF
        is_down = msg in (WM_KEYDOWN, WM_SYSKEYDOWN)
        listener = self._listeners[0] if self._listeners else None
        event: tuple[Any, tuple[Any, ...]] | None = None
        suppress = False
        with self._lock:
            if self._capturing:
                if not is_down:
                    return True
                suppress = True
                self._capturing = False
                if vk == VK_ESCAPE:
                    event = (self.bridge.capture_cancelled, ())
                else:
                    self._captured_key = vk
                    event = (self.bridge.captured, (captured_key_trigger(vk),))
            elif self._captured_key is not None and vk == self._captured_key:
                suppress = True
                if not is_down:
                    self._captured_key = None
            else:
                spec = trigger_spec(self.active)
                if not spec or spec.get("kind") != "keyboard" or vk != spec.get("vk"):
                    return True
                if not self.armed and not self._down:
                    return True
                suppress = True
                if is_down:
                    if not self._down:
                        self._down = True
                        self._t0 = time.monotonic()
                        event = (self.bridge.pressed, ())
                elif self._down:
                    self._down = False
                    event = (self.bridge.released if time.monotonic() - self._t0 >= 0.28 else self.bridge.cancelled, ())
        if event is not None:
            event[0].emit(*event[1])
        if suppress:
            self._suppress(listener)
        return False if suppress else True

    def _mouse_filter(self, msg: int, data: Any) -> bool:
        if msg in _X_MESSAGES:
            button = xbutton_from_mouse_data(getattr(data, "mouseData", 0))
            if button is None:
                return True
            is_down = _X_MESSAGES[msg]
        elif msg in _MOUSE_MESSAGES:
            button, is_down = _MOUSE_MESSAGES[msg]
        else:
            return True
        listener = self._listeners[1] if len(self._listeners) > 1 else None
        event: tuple[Any, tuple[Any, ...]] | None = None
        suppress = False
        with self._lock:
            if self._capturing:
                if not is_down:
                    return True
                suppress = True
                self._capturing = False
                if button == "left":
                    event = (self.bridge.capture_cancelled, ())
                else:
                    self._captured_mouse = button
                    captured = captured_mouse_trigger(button)
                    event = (self.bridge.captured, (captured,)) if captured else (self.bridge.capture_cancelled, ())
            elif self._captured_mouse == button:
                suppress = True
                if not is_down:
                    self._captured_mouse = None
            else:
                spec = trigger_spec(self.active)
                if not spec or spec.get("kind") != "mouse" or spec.get("button") != button:
                    return True
                if not self.armed and not self._down:
                    return True
                suppress = True
                if is_down:
                    if not self._down:
                        self._down = True
                        self._mouse_down = button
                        self._t0 = time.monotonic()
                        event = (self.bridge.pressed, ())
                elif self._down:
                    self._down = False
                    self._mouse_down = False
                    if time.monotonic() - self._t0 >= 0.28:
                        event = (self.bridge.released, ())
                    else:
                        event = (self.bridge.cancelled, ())
        if event is not None:
            event[0].emit(*event[1])
        if suppress:
            self._suppress(listener)
        return False if suppress else True
