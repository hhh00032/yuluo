from __future__ import annotations

import json

import pytest

from yuluo.config import ConfigStore
from yuluo.controller import AppController


@pytest.fixture
def controller(qapp, paths, monkeypatch):
    # Never install real global mouse/keyboard hooks inside the test process.
    monkeypatch.setattr("yuluo.controller.TriggerManager.start", lambda self: None)
    monkeypatch.setattr("yuluo.controller.TriggerManager.stop", lambda self: None)
    ctrl = AppController(paths)
    yield ctrl
    ctrl.shutdown()


def _result(ctrl, raw, *, error="", elapsed=0.12):
    received = []
    ctrl.result_ready.connect(received.append)
    ctrl._on_result("req-1", raw, 2.5, elapsed, error)
    return received[-1]


def test_successful_result_is_polished_saved_and_recorded(controller, paths):
    controller.output.send_text = lambda text, mode: (True, "ok")
    controller.engine.update_hotwords = lambda words: None
    controller.apply_hotwords("语落\n# 这是注释\n阿尼亚|阿尼亚")
    controller.pending_count = 1

    payload = _result(controller, "我们打开雨落软件。", elapsed=0.12)

    assert payload["ok"] is True
    assert payload["text"] == "我们打开语落软件"
    assert payload["delivered"] is True
    assert payload["duration"] == 2.5
    assert payload["elapsed"] == 0.12
    # History is persisted immediately.
    raw_saved = json.loads(paths.config_file.read_text(encoding="utf-8"))
    assert raw_saved["history"][0]["text"] == "我们打开语落软件"
    assert raw_saved["history"][0]["delivered"] is True
    # Daily markdown record is written under the D-drive runtime root.
    records = list(paths.records_dir.glob("*.md"))
    assert len(records) == 1
    assert "我们打开语落软件" in records[0].read_text(encoding="utf-8")
    assert controller.pending_count == 0


def test_result_when_typing_is_not_delivered_is_still_kept(controller):
    controller.output.send_text = lambda text, mode: (False, "own_window")
    controller.pending_count = 1
    notices = []
    controller.notice.connect(lambda message, kind: notices.append((message, kind)))
    payload = _result(controller, "你好，世界。")
    assert payload["ok"] is True
    assert payload["text"] == "你好，世界"
    assert payload["delivered"] is False
    assert payload["delivery_error"] == "own_window"
    assert controller.config.history[0]["delivered"] is False
    # A failed delivery must be reported honestly as an error, never as success.
    assert any(kind == "error" and "不可用" in message for message, kind in notices)


def test_error_result_does_not_create_history(controller):
    controller.pending_count = 1
    payload = _result(controller, "", error="模型加载失败")
    assert payload["ok"] is False
    assert payload["error"] == "模型加载失败"
    assert controller.config.history == []
    assert controller.pending_count == 0


def test_empty_recognition_does_not_create_history(controller):
    controller.pending_count = 1
    payload = _result(controller, "   ")
    assert payload["ok"] is False
    assert payload["error"] == ""
    assert controller.config.history == []


def test_settings_roundtrip_through_controller(controller, paths, qapp):
    controller.engine.update_hotwords = lambda words: None
    controller.apply_hotwords("语落\n阿尼亚")
    controller.apply_rules("# 注释\n赫兹 = Hz\n零安时 = mAh")
    controller.update_setting(trigger="caps_lock", language="zh", output_mode="paste", save_audio=True, show_hud=True)

    loaded = ConfigStore(paths.config_file).load()
    assert loaded.trigger == "caps_lock"
    assert loaded.language == "zh"
    assert loaded.output_mode == "paste"
    assert loaded.save_audio is True
    assert loaded.show_hud is True
    assert loaded.hotwords == "语落\n阿尼亚"
    assert loaded.rules == "# 注释\n赫兹 = Hz\n零安时 = mAh"


def test_shutdown_is_idempotent(controller):
    controller.shutdown()
    controller.shutdown()


def test_audio_history_is_independent_of_markdown_and_survives_turning_audio_off(controller, paths):
    import wave

    import numpy as np

    controller.output.send_text = lambda text, mode: (True, "ok")
    controller.update_setting(save_records=False, save_audio=True)
    controller.pending_count = 1
    controller._pending_audio["req-1"] = np.zeros(1600, dtype=np.float32)

    payload = _result(controller, "只录音和留文字历史。")

    assert payload["ok"] is True
    wavs = list(paths.audio_dir.glob("*.wav"))
    assert len(wavs) == 1
    with wave.open(str(wavs[0]), "rb") as wav:
        assert wav.getframerate() == 16000 and wav.getnchannels() == 1
        assert wav.getnframes() / wav.getframerate() == pytest.approx(0.1, abs=0.002)
    assert list(paths.records_dir.glob("*.md")) == []
    assert len(controller.config.history) == 1
    assert controller.config.history[0]["audio_file"] == str(wavs[0])
    loaded = ConfigStore(paths.config_file).load()
    assert loaded.history[0]["audio_file"] == str(wavs[0])
    assert loaded.history[0]["date"] and loaded.history[0]["time"]
    assert loaded.save_records is False and loaded.save_audio is True

    # Turning recording off stops new WAVs; existing ones are never deleted.
    controller.update_setting(save_audio=False)
    controller.pending_count = 1
    controller._pending_audio["req-1"] = np.zeros(1600, dtype=np.float32)
    payload = _result(controller, "这一句不再另存录音。")
    assert payload["ok"] is True
    assert list(paths.audio_dir.glob("*.wav")) == wavs
    assert len(controller.config.history) == 2
    assert controller.config.history[0]["audio_file"] == ""
    assert controller.config.history[1]["audio_file"] == str(wavs[0])
