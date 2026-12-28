from __future__ import annotations

import ctypes
from ctypes import wintypes

import pytest

from yuluo import output
from yuluo.output import OutputManager


class FakeUser32:
    """Small Win32 stand-in: enough to exercise focus tracking and validation."""

    def __init__(self, foreground: int, windows: dict[int, dict]) -> None:
        self.foreground = foreground
        self.windows = windows
        self.activations: list[int] = []
        self.restores: list[int] = []

    def GetForegroundWindow(self):
        return self.foreground

    def GetWindowThreadProcessId(self, hwnd, pid_ptr):
        info = self.windows.get(int(hwnd or 0))
        if info is None:
            return 0
        ctypes.cast(pid_ptr, ctypes.POINTER(wintypes.DWORD)).contents.value = info["pid"]
        return 1

    def IsWindow(self, hwnd):
        return 1 if int(hwnd or 0) in self.windows else 0

    def IsWindowVisible(self, hwnd):
        return 1 if self.windows.get(int(hwnd or 0), {}).get("visible") else 0

    def IsIconic(self, hwnd):
        return 1 if self.windows.get(int(hwnd or 0), {}).get("iconic") else 0

    def GetClassNameW(self, hwnd, buffer, _length):
        cls = self.windows.get(int(hwnd or 0), {}).get("cls", "")
        buffer.value = cls
        return len(cls)

    def ShowWindow(self, hwnd, _command):
        self.restores.append(int(hwnd))
        self.windows[int(hwnd)]["iconic"] = False
        return 1

    def SetForegroundWindow(self, hwnd):
        hwnd = int(hwnd)
        self.activations.append(hwnd)
        if hwnd in self.windows:
            self.foreground = hwnd
            return 1
        return 0


@pytest.fixture
def env(monkeypatch):
    me = 1000
    other = 2000
    windows = {
        200: {"pid": me, "cls": "Chrome_WidgetWin_1", "visible": True},  # YuLuo itself
        500: {"pid": other, "cls": "Chrome_WidgetWin_1", "visible": True},  # chat window
        600: {"pid": 3000, "cls": "Progman", "visible": True},  # desktop shell
    }
    fake = FakeUser32(500, windows)
    monkeypatch.setattr(output, "_user32", fake)
    monkeypatch.setattr(output.os, "getpid", lambda: me)
    monkeypatch.setattr(output.time, "sleep", lambda _seconds: None)
    return fake


def test_own_window_is_detected_by_process_and_never_injects(env, monkeypatch):
    env.foreground = 200
    manager = OutputManager()
    assert manager._last_external_hwnd == 0
    assert manager.is_own_window(200) is True
    calls: list[tuple] = []
    monkeypatch.setattr(manager, "_type_raw", lambda text: calls.append((text,)) or (True, ""))
    monkeypatch.setattr(manager, "_paste_raw", lambda text: calls.append((text,)) or (True, ""))

    assert manager.send_text("你好", "direct") == (False, "own_window")
    assert manager.send_text("你好", "paste") == (False, "own_window")
    assert calls == []
    assert manager.is_own_foreground() is True


def test_polls_external_window_then_returns_focus_after_orb_dictation(env, monkeypatch):
    manager = OutputManager()
    assert manager._last_external_hwnd == 500

    env.foreground = 200  # user clicked/holds YuLuo's orb; focus is now ours
    assert manager.remember_foreground() == 500
    assert manager.is_own_foreground() is True

    typed: list[str] = []
    monkeypatch.setattr(manager, "_type_raw", lambda text: typed.append(text) or (True, ""))
    ok, reason = manager.send_text("把这句话送回聊天框", "direct")

    assert (ok, reason) == (True, "")
    assert env.activations == [500]
    assert env.foreground == 500
    assert typed == ["把这句话送回聊天框"]


def test_minimized_last_window_is_restored_before_typing(env, monkeypatch):
    manager = OutputManager()
    env.windows[500]["iconic"] = True
    env.foreground = 200
    monkeypatch.setattr(manager, "_type_raw", lambda text: (True, ""))
    assert manager.send_text("恢复后输入", "direct") == (True, "")
    assert env.restores == [500]
    assert env.activations == [500]
    assert env.windows[500]["iconic"] is False


def test_focus_switch_failure_is_reported_and_never_types_into_ourselves(env, monkeypatch):
    manager = OutputManager()
    env.foreground = 200

    def refuse(_hwnd):
        env.activations.append(500)
        return 0

    monkeypatch.setattr(env, "SetForegroundWindow", refuse)
    monkeypatch.setattr(manager, "_type_raw", lambda text: pytest.fail("must not inject into YuLuo"))
    assert manager.send_text("不能输入到自己", "direct") == (False, "target_unavailable")
    assert env.foreground == 200


def test_desktop_shell_is_not_treated_as_an_input_window(env, monkeypatch):
    manager = OutputManager()
    env.foreground = 600
    monkeypatch.setattr(manager, "_type_raw", lambda text: pytest.fail("must not type into desktop"))
    assert manager.remember_foreground() == 500
    assert manager.send_text("你好", "direct") == (False, "no_target")


def test_dead_previous_window_is_not_typed_into(env, monkeypatch):
    manager = OutputManager()
    env.foreground = 200
    env.windows.pop(500)
    monkeypatch.setattr(manager, "_type_raw", lambda text: pytest.fail("must not inject into YuLuo"))
    assert manager.send_text("你好", "direct") == (False, "own_window")


def test_real_raw_sender_reports_sendinput_failure(env, monkeypatch):
    manager = OutputManager()
    monkeypatch.setattr(output, "_send", lambda events: False)
    assert manager.send_text("abc", "direct") == (False, "send_input_failed")


def test_real_raw_sender_encodes_text_and_reports_success(env, monkeypatch):
    manager = OutputManager()
    batches: list[int] = []
    monkeypatch.setattr(output, "_send", lambda events: batches.append(len(events)) or True)
    assert manager.send_text("语落\nok", "direct") == (True, "")
    # 2 CJK chars + newline (2 events) + 2 ASCII chars = 4 + 2 + 4 events.
    assert sum(batches) == 10
