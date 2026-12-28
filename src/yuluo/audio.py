"""Microphone capture at 16 kHz mono float32, with a smoothed level for the UI."""

from __future__ import annotations

import logging
import threading

import numpy as np

log = logging.getLogger(__name__)


class AudioRecorder:
    SAMPLE_RATE = 16000

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._chunks: list[np.ndarray] = []
        self._stream = None
        self._recording = False
        self.level = 0.0
        self.peak = 0.0
        self.frames = 0

    @property
    def recording(self) -> bool:
        return self._recording

    @property
    def duration(self) -> float:
        return self.frames / float(self.SAMPLE_RATE)

    def start(self) -> None:
        # Imported lazily so unit tests that never touch a microphone stay light.
        import sounddevice as sd

        if self._recording:
            return
        with self._lock:
            self._chunks = []
            self.frames = 0
            self.peak = 0.0
            self.level = 0.0
            self._recording = True
        stream = None
        try:
            stream = sd.InputStream(
                samplerate=self.SAMPLE_RATE,
                channels=1,
                dtype="float32",
                callback=self._callback,
                blocksize=1600,  # 100 ms
            )
            with self._lock:
                self._stream = stream
            stream.start()
        except Exception:
            with self._lock:
                self._recording = False
                self._stream = None
            if stream is not None:
                try:
                    stream.close()
                except Exception:
                    pass
            raise

    def _callback(self, indata, frames, time_info, status) -> None:  # PortAudio thread
        if not self._recording:
            return
        try:
            # indata is (frames, channels) float32
            mono = np.array(indata[:, 0], dtype=np.float32, copy=True)
            if mono.size == 0:
                return
            rms = float(np.sqrt(np.mean(np.square(mono, dtype=np.float32))))
            boosted = min(1.0, rms * 16.0)
            with self._lock:
                if not self._recording:
                    return
                self._chunks.append(mono)
                self.frames += int(mono.size)
                self.peak = max(self.peak, boosted)
                self.level = 0.55 * self.level + 0.45 * boosted
        except Exception:
            log.exception("音频回调出错")

    def _detach_stream(self):
        with self._lock:
            stream = self._stream
            self._stream = None
            return stream

    def _close(self, stream) -> None:
        if stream is None:
            return
        try:
            stream.stop()
        except Exception:
            pass
        try:
            stream.close()
        except Exception:
            pass

    def stop(self) -> np.ndarray:
        with self._lock:
            self._recording = False
            chunks = self._chunks
            self._chunks = []
        stream = self._detach_stream()
        self._close(stream)
        self.level = 0.0
        if not chunks:
            return np.empty(0, dtype=np.float32)
        return np.concatenate(chunks).astype(np.float32, copy=False)

    def cancel(self) -> None:
        with self._lock:
            self._recording = False
            self._chunks = []
        stream = self._detach_stream()
        self._close(stream)
        self.level = 0.0
        self.peak = 0.0
        self.frames = 0
