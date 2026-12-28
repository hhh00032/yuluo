from __future__ import annotations

from datetime import datetime
import wave

import pytest

from yuluo.recordings import build_history_rows, format_duration, scan_recordings


def _write_wav(path, seconds=0.12, rate=16000):
    frames = int(rate * seconds)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"\x00\x00" * frames)
    return path


def _recording(path, created, duration):
    from yuluo.recordings import Recording

    return Recording(path=path, name=path.name, created=created, duration=duration)


def test_format_duration_is_short_and_readable():
    assert format_duration(0) == "<0.1 秒"
    assert format_duration(0.049) == "<0.1 秒"
    assert format_duration(0.12) == "0.1 秒"
    assert format_duration(12.34) == "12.3 秒"


def test_scan_recordings_reads_wavs_newest_first_and_skips_broken(tmp_path):
    audio = tmp_path / "audio"
    audio.mkdir()
    older = _write_wav(audio / "20261227-235109-000000.wav", 0.20)
    newer = _write_wav(audio / "20261228-154012-123456.wav", 0.12)
    _write_wav(audio / "20261228-160000-000000.WAV", 0.08)
    (audio / "20261228-170000-000000.wav").write_bytes(b"not a wav")
    (audio / "notes.txt").write_text("ignore me", encoding="utf-8")
    (audio / "subdir").mkdir()

    found = scan_recordings(audio)

    assert [item.name.upper() for item in found] == [
        "20261228-160000-000000.WAV",
        newer.name.upper(),
        older.name.upper(),
    ]
    assert found[0].duration == pytest.approx(0.08, abs=0.001)
    assert found[1].duration == pytest.approx(0.12, abs=0.001)
    assert found[1].path == newer
    assert found[1].created == datetime(2026, 12, 28, 15, 40, 12, 123456)
    assert scan_recordings(tmp_path / "missing") == []


def test_history_and_recordings_are_independent_and_sorted_as_one_timeline(tmp_path):
    audio = tmp_path / "audio"
    audio.mkdir()
    linked = _write_wav(audio / "20261228-154012-000000.wav", 0.12)
    orphan = _write_wav(audio / "20261227-235109-000000.wav", 0.20)
    history = [
        {
            "text": "带录音的听写",
            "time": "2026-12-28T15:40:12",
            "clock": "15:40:12",
            "date": "2026-12-28",
            "duration": 0.12,
            "elapsed": 0.08,
            "delivered": True,
            # The folder may have moved; the WAV filename is the link.
            "audio_file": r"C:\OldMachine\data\audio\20261228-154012-000000.wav",
        },
        {
            "text": "纯文字也可以保留",
            "time": "2026-12-28T14:00:00",
            "clock": "14:00:00",
            "date": "2026-12-28",
            "delivered": False,
            "audio_file": r"C:\Gone\missing.wav",
        },
        {
            "text": "无录音路径",
            "time": "2026-12-28T13:00:00",
            "clock": "13:00:00",
            "date": "2026-12-28",
        },
    ]

    rows = build_history_rows(history, scan_recordings(audio))

    assert len(rows) == 4
    assert [row.entry.get("text") for row in rows] == [
        "带录音的听写",
        "纯文字也可以保留",
        "无录音路径",
        "",
    ]
    assert rows[0].recording is not None and rows[0].recording.path == linked
    assert rows[0].recording.duration == pytest.approx(0.12, abs=0.001)
    assert rows[0].audio_only is False and rows[0].latest is True
    assert rows[1].recording is None and rows[1].audio_only is False
    assert rows[1].entry["delivered"] is False
    assert rows[2].recording is None
    assert rows[3].audio_only is True and rows[3].latest is False
    assert rows[3].entry["_audio_only"] is True
    assert rows[3].entry["text"] == ""
    assert rows[3].entry["clock"] == "23:51:09"
    assert rows[3].entry["date"] == "2026-12-27"
    assert rows[3].entry["duration"] == pytest.approx(0.20, abs=0.01)
    assert rows[3].recording is not None and rows[3].recording.path == orphan


def test_recordings_are_still_listed_without_any_text_history(tmp_path):
    audio = tmp_path / "audio"
    audio.mkdir()
    _write_wav(audio / "20261228-090000-000000.wav", 0.20)
    _write_wav(audio / "20261228-100000-000000.wav", 0.30)

    rows = build_history_rows([], scan_recordings(audio))

    assert len(rows) == 2
    assert all(row.audio_only and row.recording is not None for row in rows)
    assert [row.latest for row in rows] == [True, False]
    assert [row.entry["clock"] for row in rows] == ["10:00:00", "09:00:00"]
    assert rows[0].entry["duration"] == pytest.approx(0.30, abs=0.01)


def test_unreferenced_newer_recording_can_be_the_latest_row(tmp_path):
    audio = tmp_path / "audio"
    audio.mkdir()
    older_audio = _recording(audio / "old.wav", datetime(2026, 12, 28, 9, 0, 0), 0.2)
    newer_audio = _recording(audio / "new.wav", datetime(2026, 12, 28, 11, 0, 0), 0.3)
    history = [
        {"text": "较早的文字", "time": "2026-12-28T10:00:00", "audio_file": "old.wav"},
    ]

    rows = build_history_rows(history, [newer_audio, older_audio])

    assert [row.entry["time"] for row in rows] == [
        "2026-12-28T11:00:00",
        "2026-12-28T10:00:00",
    ]
    assert rows[0].audio_only is True and rows[0].latest is True
    assert rows[1].audio_only is False and rows[1].latest is False
    assert rows[1].recording is older_audio
