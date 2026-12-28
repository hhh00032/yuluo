"""Deliver text to the foreground application: direct Unicode typing or clipboard paste.

YuLuo itself is never a valid input target. If dictation finishes while focus is
still inside YuLuo (for example after holding the on-screen orb), delivery goes
back to the last real external window instead of typing into our own widgets.
"""

from __future__ import annotations

import ctypes
import logging
import os
import time
from ctypes import wintypes

log = logging.getLogger(__name__)

_user32 = ctypes.WinDLL("user32", use_last_error=True)

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
ULONG_PTR = ctypes.c_size_t


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


_user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
_user32.SendInput.restype = wintypes.UINT
_user32.GetForegroundWindow.restype = wintypes.HWND
_user32.IsWindow.argtypes = (wintypes.HWND,)
_user32.IsWindow.restype = wintypes.BOOL
_user32.IsWindowVisible.argtypes = (wintypes.HWND,)
_user32.IsWindowVisible.restype = wintypes.BOOL
_user32.IsIconic.argtypes = (wintypes.HWND,)
_user32.IsIconic.restype = wintypes.BOOL
_user32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
_user32.ShowWindow.restype = wintypes.BOOL
_user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
_user32.SetForegroundWindow.restype = wintypes.BOOL
_user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
_user32.GetWindowThreadProcessId.restype = wintypes.DWORD
_user32.GetClassNameW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
_user32.GetClassNameW.restype = ctypes.c_int

SW_RESTORE = 9
_SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}


def _key_event(vk: int = 0, scan: int = 0, flags: int = 0) -> INPUT:
    event = INPUT()
    event.type = INPUT_KEYBOARD
    event.u.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=0)
    return event


def _send(events: list[INPUT]) -> bool:
    if not events:
        return True
    array = (INPUT * len(events))(*events)
    sent = _user32.SendInput(len(events), array, ctypes.sizeof(INPUT))
    if sent != len(events):
        log.warning("SendInput 只发送了 %s/%s 个事件，错误码 %s", sent, len(events), ctypes.get_last_error())
        return False
    return True


class OutputManager:
    """Runs on the GUI thread. Never injects into YuLuo's own windows.

    ``remember_foreground`` should be polled by the controller. It keeps the
    last external foreground window so an on-screen-orb dictation can be sent
    back to the app the user was actually working in.
    """

    def __init__(self) -> None:
        self.skip_hwnds: set[int] = set()
        self._last_external_hwnd = 0
        self.remember_foreground()

    def add_own_window(self, hwnd: int) -> None:
        try:
            self.skip_hwnds.add(int(hwnd))
        except Exception:
            pass

    def foreground_hwnd(self) -> int:
        try:
            return int(_user32.GetForegroundWindow() or 0)
        except Exception:
            return 0

    def is_own_window(self, hwnd: int) -> bool:
        """True for any top-level window owned by this YuLuo process."""
        try:
            handle = int(hwnd or 0)
        except Exception:
            return False
        if not handle:
            return False
        if handle in self.skip_hwnds:
            return True
        try:
            pid = wintypes.DWORD(0)
            _user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
            return bool(pid.value) and int(pid.value) == os.getpid()
        except Exception:
            return False

    def is_own_foreground(self) -> bool:
        return self.is_own_window(self.foreground_hwnd())

    def _window_class(self, hwnd: int) -> str:
        try:
            buffer = ctypes.create_unicode_buffer(256)
            if not _user32.GetClassNameW(hwnd, buffer, len(buffer)):
                return ""
            return str(buffer.value)
        except Exception:
            return ""

    def _is_external_target(self, hwnd: int) -> bool:
        try:
            handle = int(hwnd or 0)
            if not handle or self.is_own_window(handle):
                return False
            if not _user32.IsWindow(handle) or not _user32.IsWindowVisible(handle):
                return False
            return self._window_class(handle) not in _SHELL_CLASSES
        except Exception:
            return False

    def remember_foreground(self) -> int:
        """Remember the foreground window only when it belongs to another app."""
        hwnd = self.foreground_hwnd()
        if self._is_external_target(hwnd):
            self._last_external_hwnd = hwnd
        return self._last_external_hwnd

    def last_external_hwnd(self) -> int:
        hwnd = self._last_external_hwnd
        if hwnd and self._is_external_target(hwnd):
            return hwnd
        return 0

    def _activate_target(self, hwnd: int) -> bool:
        """Bring a still-valid external window back to the foreground."""
        try:
            if not self._is_external_target(hwnd):
                return False
            if _user32.IsIconic(hwnd):
                _user32.ShowWindow(hwnd, SW_RESTORE)
            _user32.SetForegroundWindow(hwnd)
            for _ in range(16):
                if self.foreground_hwnd() == int(hwnd) and not self.is_own_foreground():
                    return True
                time.sleep(0.02)
            return False
        except Exception:
            log.exception("切回上一个输入窗口失败")
            return False

    def _type_raw(self, text: str) -> tuple[bool, str]:
        events: list[INPUT] = []
        for char in text:
            if char == "\n":
                events.append(_key_event(0x0D, 0, 0))
                events.append(_key_event(0x0D, 0, KEYEVENTF_KEYUP))
                continue
            data = char.encode("utf-16-le")
            for index in range(0, len(data), 2):
                unit = int.from_bytes(data[index : index + 2], "little")
                events.append(_key_event(0, unit, KEYEVENTF_UNICODE))
                events.append(_key_event(0, unit, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP))
        if len(events) > 200:
            # Very long text: feed in slices so the target queue isn't flooded.
            for start in range(0, len(events), 200):
                if not _send(events[start : start + 200]):
                    return False, "send_input_failed"
                time.sleep(0.008)
            return True, ""
        ok = _send(events)
        return ok, "" if ok else "send_input_failed"

    def _paste_raw(self, text: str) -> tuple[bool, str]:
        from PySide6.QtGui import QGuiApplication

        clipboard = QGuiApplication.clipboard()
        if clipboard is None:
            return False, "no_clipboard"
        clipboard.setText(text)
        time.sleep(0.08)
        ctrl_down = _key_event(0x11, 0, 0)
        v_down = _key_event(0x56, 0, 0)
        v_up = _key_event(0x56, 0, KEYEVENTF_KEYUP)
        ctrl_up = _key_event(0x11, 0, KEYEVENTF_KEYUP)
        ok = _send([ctrl_down, v_down, v_up, ctrl_up])
        return ok, "" if ok else "send_input_failed"

    def type_text(self, text: str) -> tuple[bool, str]:
        return self.send_text(text, "direct")

    def paste_text(self, text: str) -> tuple[bool, str]:
        return self.send_text(text, "paste")

    def send_text(self, text: str, mode: str = "direct") -> tuple[bool, str]:
        try:
            if not text:
                return False, "empty"
            foreground = self.foreground_hwnd()
            if self.is_own_window(foreground):
                # The user finished dictating while YuLuo still had focus.
                # Return to the last external foreground window and type there.
                target = self.last_external_hwnd()
                if not target:
                    return False, "own_window"
                if not self._activate_target(target):
                    return False, "target_unavailable"
            else:
                if not self._is_external_target(foreground):
                    return False, "no_target"
                self._last_external_hwnd = foreground
            if self.is_own_foreground():
                return False, "own_window"
            if mode == "paste":
                return self._paste_raw(text)
            return self._type_raw(text)
        except Exception as exc:
            log.exception("输出文字失败")
            return False, str(exc)
