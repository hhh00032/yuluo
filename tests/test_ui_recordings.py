from __future__ import annotations

from pathlib import Path
import wave

import pytest


def _write_wav(path, seconds=0.12, rate=16000):
    frames = int(rate * seconds)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"\x00\x00" * frames)
    return path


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
    win._stop_playback()
    win._hud.hide_hud()
    if win._tray is not None:
        win._tray.hide()
    win.deleteLater()


def _seed_history(quiet_controller, paths):
    linked = _write_wav(paths.audio_dir / "20261228-154012-000000.wav", 0.12)
    orphan = _write_wav(paths.audio_dir / "20261228-150000-000000.wav", 0.20)
    older_audio = _write_wav(paths.audio_dir / "20261227-235109-000000.wav", 0.08)
    quiet_controller.config.history = [
        {
            "text": "带录音的一条",
            "time": "2026-12-28T15:40:12",
            "clock": "15:40:12",
            "date": "2026-12-28",
            "duration": 0.12,
            "elapsed": 0.08,
            "delivered": True,
            "audio_file": r"C:\OldMachine\data\audio\20261228-154012-000000.wav",
        },
        {
            "text": "只有文字的一条",
            "time": "2026-12-28T14:00:00",
            "clock": "14:00:00",
            "date": "2026-12-28",
            "delivered": True,
            "audio_file": "",
        },
    ]
    return linked, orphan, older_audio


def test_history_timeline_has_three_row_kinds_and_only_audio_rows_can_just_play(qapp, window, quiet_controller, paths):
    from PySide6.QtWidgets import QLabel

    _seed_history(quiet_controller, paths)
    window._select_page(1)
    rows = window.history_rows

    assert len(rows) == 4  # linked text+audio, orphan audio, plain text, older orphan audio
    linked, text_only, older_audio = rows[0], rows[2], rows[3]
    orphan = rows[1]
    assert linked.property("latest") == "true"
    assert linked._play_btn is not None and linked._text_label.text() == "带录音的一条"
    assert text_only._play_btn is None and text_only._text_label.text() == "只有文字的一条"
    assert orphan.audio_path is not None and orphan._text_label is None
    assert older_audio.audio_path is not None and older_audio._text_label is None
    audio_caption = orphan.findChild(QLabel, "audioOnlyText")
    assert audio_caption is not None and audio_caption.text() == "仅录音 · 0.2 秒"
    # Audio-only rows expose playback only. Text actions stay on text rows.
    assert [button for button in orphan.findChildren(type(orphan._play_btn))] == [orphan._play_btn]
    assert orphan._play_btn.text() == "播放"
    assert older_audio._play_btn.text() == "播放"


def test_playback_is_single_track_and_buttons_follow_state(qapp, window, quiet_controller, paths):
    from yuluo.playback import SND_ASYNC, SND_FILENAME, SND_NODEFAULT

    linked, orphan, _ = _seed_history(quiet_controller, paths)
    calls = []
    window._player._play_sound = lambda sound, flags: calls.append((sound, flags))
    window._select_page(1)
    linked_row, orphan_row = window.history_rows[0], window.history_rows[1]
    flags = SND_FILENAME | SND_ASYNC | SND_NODEFAULT

    linked_row._play_btn.click()
    assert window._playing_path == str(linked)
    assert linked_row._play_btn.text() == "停止"
    assert linked_row._play_btn.property("playing") == "true"
    assert orphan_row._play_btn.text() == "播放"
    assert calls == [(str(linked), flags)]

    # Starting another recording stops the previous one first.
    orphan_row._play_btn.click()
    assert window._playing_path == str(orphan)
    assert linked_row._play_btn.text() == "播放"
    assert orphan_row._play_btn.text() == "停止"
    assert orphan_row._play_btn.property("playing") == "true"
    assert calls == [(str(linked), flags), (None, 0), (str(orphan), flags)]

    # Clicking the active row again stops it.
    orphan_row._play_btn.click()
    assert window._playing_path is None
    assert orphan_row._play_btn.text() == "播放"
    assert orphan_row._play_btn.property("playing") == "false"
    assert calls[-1] == (None, 0)


def test_playback_natural_finish_restores_button_and_silences(qapp, window, quiet_controller, paths):
    _seed_history(quiet_controller, paths)
    calls = []
    window._player._play_sound = lambda sound, flags: calls.append((sound, flags))
    window._select_page(1)
    row = window.history_rows[1]
    row._play_btn.click()
    assert window._playing_path is not None

    window._player._finish()  # the real timer path is covered in test_playback.py

    assert window._playing_path is None
    assert row._play_btn.text() == "播放"
    assert calls[-1] == (None, 0)


def test_playback_stops_on_navigation_new_dictation_and_rebuild(qapp, window, quiet_controller, paths):
    _seed_history(quiet_controller, paths)
    calls = []
    window._player._play_sound = lambda sound, flags: calls.append((sound, flags))
    window._select_page(1)
    row = window.history_rows[0]

    row._play_btn.click()
    assert window._playing_path is not None
    window._select_page(2)
    assert window._playing_path is None
    assert row._play_btn.text() == "播放"
    assert calls[-1] == (None, 0)

    window._select_page(1)
    row = window.history_rows[1]
    row._play_btn.click()
    window._on_state_changed("listening")
    assert window._playing_path is None
    assert row._play_btn.text() == "播放"
    assert calls[-1] == (None, 0)
    window._on_state_changed("ready")

    row = window.history_rows[0]
    row._play_btn.click()
    call_count = len(calls)
    window._rebuild_history()
    assert window._playing_path is None
    assert len(calls) == call_count + 1 and calls[-1] == (None, 0)


def test_playback_failure_is_reported_without_stuck_button(qapp, window, quiet_controller, paths):
    _seed_history(quiet_controller, paths)
    window._select_page(1)

    def broken(sound, flags):
        if sound is not None:
            raise OSError("device busy")

    window._player._play_sound = broken
    window.history_rows[0]._play_btn.click()

    assert window._playing_path is None
    assert all(row._play_btn is None or row._play_btn.text() == "播放" for row in window.history_rows)
    assert "无法播放" in window._toast.text()


def test_settings_allow_opening_audio_folder_and_text_controls_are_independent(
    qapp, window, quiet_controller, paths, monkeypatch
):
    import yuluo.ui.main_window as main_window

    calls = []

    class FakeDesktop:
        @staticmethod
        def openUrl(url):
            calls.append(url.toLocalFile())
            return True

    monkeypatch.setattr(main_window, "QDesktopServices", FakeDesktop)
    button = window._open_audio_button
    assert button is not None and button.text() == "打开录音文件夹"
    button.click()
    assert len(calls) == 1 and Path(calls[0]) == paths.audio_dir

    assert "Markdown" in window._toggles["save_records"].toolTip()
    assert "不影响听写历史" in window._toggles["save_records"].toolTip()
    assert "新听写" in window._toggles["save_audio"].toolTip()
    assert "不随文字移除" in window._toggles["save_audio"].toolTip()

    # Turning both persistence toggles off must not hide files already on disk.
    _seed_history(quiet_controller, paths)
    quiet_controller.config.save_records = False
    quiet_controller.config.save_audio = False
    window._select_page(1)
    assert len(window.history_rows) == 4
    assert sum(row._play_btn is not None for row in window.history_rows) == 3


def test_new_result_refreshes_history_while_the_page_is_open(qapp, window, quiet_controller, paths):
    window._select_page(1)
    assert window.history_rows == []
    wav = _write_wav(paths.audio_dir / "20261228-160500-000000.wav", 0.16)
    quiet_controller.config.history = [
        {
            "text": "刚刚说完的一句话",
            "time": "2026-12-28T16:05:00",
            "clock": "16:05:00",
            "date": "2026-12-28",
            "duration": 0.16,
            "elapsed": 0.08,
            "delivered": True,
            "audio_file": str(wav),
        }
    ]

    window._on_result(
        {
            "ok": True,
            "text": "刚刚说完的一句话",
            "delivered": True,
            "error": "",
            "duration": 0.16,
            "elapsed": 0.08,
        }
    )

    assert len(window.history_rows) == 1
    row = window.history_rows[0]
    assert row._text_label.text() == "刚刚说完的一句话"
    assert row._play_btn is not None and row.audio_path == str(wav)
