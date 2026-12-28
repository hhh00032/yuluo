"""Small single-track WAV player backed by the Windows sound API."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QTimer, Signal

SND_ASYNC = 0x0001
SND_NODEFAULT = 0x0002
SND_FILENAME = 0x20000


class PlaybackError(RuntimeError):
    pass


def _system_play_sound() -> Callable | None:
    try:
        import winsound
    except ImportError:
        return None
    return winsound.PlaySound


class WavPlayer(QObject):
    """Play one WAV at a time; ``finished`` fires on natural end or stop."""

    finished = Signal(str)

    def __init__(self, parent: QObject | None = None, play_sound: Callable | None = None) -> None:
        super().__init__(parent)
        self._play_sound = _system_play_sound() if play_sound is None else play_sound
        self._path: str | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._finish)

    @property
    def playing_path(self) -> str | None:
        return self._path

    def play(self, path: str, duration: float) -> None:
        if self._path is not None:
            self.stop()
        if self._play_sound is None:
            raise PlaybackError("当前环境不支持 WAV 播放。")
        try:
            self._play_sound(path, SND_FILENAME | SND_ASYNC | SND_NODEFAULT)
        except Exception as exc:
            raise PlaybackError(f"无法播放录音：{exc}") from exc
        self._path = path
        self._timer.start(max(80, int(round(max(0.0, duration) * 1000)) + 120))

    def stop(self) -> None:
        finished_path = self._path
        self._silence()
        if finished_path is not None:
            self.finished.emit(finished_path)

    def _finish(self) -> None:
        finished_path = self._path
        self._silence()
        if finished_path is not None:
            self.finished.emit(finished_path)

    def _silence(self) -> None:
        was_playing = self._path is not None
        self._timer.stop()
        self._path = None
        if was_playing and self._play_sound is not None:
            try:
                self._play_sound(None, 0)
            except Exception:
                pass
