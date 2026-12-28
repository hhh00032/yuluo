from __future__ import annotations

import pytest
from PySide6.QtTest import QTest

from yuluo.playback import (
    PlaybackError,
    SND_ASYNC,
    SND_FILENAME,
    SND_NODEFAULT,
    WavPlayer,
)


FLAGS = SND_FILENAME | SND_ASYNC | SND_NODEFAULT


def test_play_stop_and_single_track_behavior(qapp):
    calls = []
    player = WavPlayer(play_sound=lambda sound, flags: calls.append((sound, flags)))
    finished = []
    player.finished.connect(finished.append)

    player.play("first.wav", 0.2)
    assert calls == [("first.wav", FLAGS)]
    assert player.playing_path == "first.wav"

    player.play("second.wav", 0.2)
    assert calls == [("first.wav", FLAGS), (None, 0), ("second.wav", FLAGS)]
    assert player.playing_path == "second.wav"
    assert finished == ["first.wav"]

    player.stop()
    assert calls[-1] == (None, 0)
    assert player.playing_path is None
    assert finished == ["first.wav", "second.wav"]

    # Stopping twice must not emit again or call the sound API again.
    call_count = len(calls)
    player.stop()
    assert len(calls) == call_count
    assert finished == ["first.wav", "second.wav"]


def test_timer_finishes_playback_and_resets_state(qapp):
    calls = []
    player = WavPlayer(play_sound=lambda sound, flags: calls.append((sound, flags)))
    finished = []
    player.finished.connect(finished.append)

    player.play("short.wav", 0.05)
    assert player.playing_path == "short.wav"
    QTest.qWait(260)

    assert player.playing_path is None
    assert finished == ["short.wav"]
    assert calls == [("short.wav", FLAGS), (None, 0)]


def test_unavailable_backend_reports_playback_error(qapp):
    player = WavPlayer(play_sound=None)
    player._play_sound = None
    finished = []
    player.finished.connect(finished.append)

    with pytest.raises(PlaybackError, match="不支持 WAV 播放"):
        player.play("any.wav", 0.1)
    assert player.playing_path is None
    assert finished == []


def test_sound_api_failure_becomes_playback_error(qapp):
    def broken(sound, flags):
        if sound is not None:
            raise OSError("device busy")

    player = WavPlayer(play_sound=broken)
    finished = []
    player.finished.connect(finished.append)

    with pytest.raises(PlaybackError, match="无法播放录音"):
        player.play("bad.wav", 0.1)
    assert player.playing_path is None
    assert finished == []
