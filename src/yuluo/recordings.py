"""Read saved WAV recordings and merge them with text history."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path, PureWindowsPath
import wave

from .i18n import current_language

_NAME_FORMAT = "%Y%m%d-%H%M%S-%f"


def format_duration(seconds: float) -> str:
    value = max(0.0, float(seconds or 0.0))
    if current_language() == "en":
        return "<0.1 s" if value < 0.1 else f"{value:.1f} s"
    if value < 0.1:
        return "<0.1 秒"
    return f"{value:.1f} 秒"


@dataclass(frozen=True)
class Recording:
    path: Path
    name: str
    created: datetime
    duration: float


@dataclass(frozen=True)
class HistoryRow:
    entry: dict
    recording: Recording | None = None
    audio_only: bool = False
    latest: bool = False


def _wav_duration(path: Path) -> float | None:
    try:
        with wave.open(str(path), "rb") as wav:
            channels = wav.getnchannels()
            width = wav.getsampwidth()
            rate = wav.getframerate()
            frames = wav.getnframes()
    except (OSError, EOFError, wave.Error, ValueError):
        return None
    if channels <= 0 or width <= 0 or rate <= 0 or frames <= 0:
        return None
    return frames / float(rate)


def _created_at(path: Path, mtime: float) -> datetime:
    try:
        return datetime.strptime(path.stem, _NAME_FORMAT)
    except ValueError:
        return datetime.fromtimestamp(mtime)


def scan_recordings(audio_dir: Path | str) -> list[Recording]:
    """Return playable recordings, newest first. Broken files are ignored."""
    root = Path(audio_dir)
    if not root.is_dir():
        return []
    recordings: list[Recording] = []
    for path in root.iterdir():
        if not path.is_file() or path.suffix.lower() != ".wav":
            continue
        try:
            stat = path.stat()
        except OSError:
            continue
        duration = _wav_duration(path)
        if duration is None:
            continue
        recordings.append(
            Recording(
                path=path,
                name=path.name,
                created=_created_at(path, stat.st_mtime),
                duration=duration,
            )
        )
    recordings.sort(key=lambda recording: (recording.created, recording.name), reverse=True)
    return recordings


def _entry_timestamp(entry: dict) -> float:
    raw = str(entry.get("time", "") or "")
    if not raw:
        return 0.0
    try:
        value = datetime.fromisoformat(raw)
    except ValueError:
        return 0.0
    if value.tzinfo is not None:
        value = value.astimezone().replace(tzinfo=None)
    return value.timestamp()


def build_history_rows(
    history: list[dict],
    recordings: list[Recording],
) -> list[HistoryRow]:
    """One timeline: text rows (with optional audio) plus audio-only rows."""
    by_name = {recording.name.casefold(): recording for recording in recordings}
    used: set[str] = set()
    items: list[tuple[float, int, int, HistoryRow]] = []

    for index, entry in enumerate(history):
        if not isinstance(entry, dict):
            continue
        raw_audio = entry.get("audio_file", "")
        name = PureWindowsPath(str(raw_audio or "")).name.casefold()
        recording = by_name.get(name) if name else None
        if recording is not None:
            used.add(name)
        row = HistoryRow(entry=entry, recording=recording)
        items.append((_entry_timestamp(entry), 1, -index, row))

    for index, recording in enumerate(recordings):
        key = recording.name.casefold()
        if key in used:
            continue
        created = recording.created
        entry = {
            "text": "",
            "clock": created.strftime("%H:%M:%S"),
            "date": created.strftime("%Y-%m-%d"),
            "time": created.isoformat(timespec="seconds"),
            "duration": round(recording.duration, 2),
            "elapsed": 0.0,
            "delivered": True,
            "audio_file": str(recording.path),
            "_audio_only": True,
        }
        row = HistoryRow(entry=entry, recording=recording, audio_only=True)
        items.append((created.timestamp(), 0, -(len(history) + index), row))

    items.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
    return [replace(item[3], latest=(index == 0)) for index, item in enumerate(items)]
