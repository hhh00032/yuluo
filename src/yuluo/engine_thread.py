"""In-process speech recognition on a single dedicated worker thread.

The SenseVoice ONNX model lives in this process. There is no server, no socket,
no child process: start() spawns one Python thread, finish() joins it.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Signal

from .i18n import tr
from .paths import AppPaths

log = logging.getLogger(__name__)

_STOP = ("__stop__",)


@dataclass
class _Job:
    kind: str
    request_id: str = ""
    audio: np.ndarray | None = None
    language: str = "auto"
    hotwords: list[str] = field(default_factory=list)


class EngineService(QObject):
    """Owns the model and its one worker thread. All signals are queued to the GUI thread."""

    state_changed = Signal(str)  # loading | ready | error | stopped | unloaded
    error_changed = Signal(str)
    result_ready = Signal(str, str, float, float, str)  # request_id, text, audio_sec, elapsed_sec, error

    def __init__(self, paths: AppPaths) -> None:
        super().__init__()
        self.paths = paths
        self._queue: "queue.Queue[tuple]" = queue.Queue()
        self._thread: threading.Thread | None = None
        self._state = "unloaded"
        self._generation = 0
        self._cancel_ids: set[str] = set()
        self._cancel_lock = threading.Lock()
        self._ready_event = threading.Event()

    @property
    def state(self) -> str:
        return self._state

    @property
    def is_ready(self) -> bool:
        return self._state == "ready"

    def _set_state(self, state: str, error: str = "") -> None:
        self._state = state
        if state == "ready":
            self._ready_event.set()
        else:
            self._ready_event.clear()
        self.state_changed.emit(state)
        if error or state in ("ready", "loading", "unloaded", "stopped"):
            self.error_changed.emit(error)

    def model_files(self) -> tuple[Path, Path, Path]:
        folder = self.paths.models_dir / "SenseVoice-Small"
        return (
            folder / "SenseVoice-Encoder.fp16.onnx",
            folder / "SenseVoice-CTC.fp16.onnx",
            folder / "tokenizer.bpe.model",
        )

    def start(self) -> None:
        with self._cancel_lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._generation += 1
            generation = self._generation
        # Fresh queue per generation so stale jobs never leak into a reload.
        self._queue = queue.Queue()
        self._thread = threading.Thread(
            target=self._run, args=(generation, self._queue), name="YuLuoASR", daemon=True
        )
        self._set_state("loading")
        self._thread.start()

    def stop(self, timeout: float = 2.0) -> None:
        self._cancel_pending()
        self._queue.put(_STOP)
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=timeout)

    def unload(self) -> None:
        self.stop(timeout=1.0)

    def _cancel_pending(self) -> None:
        while True:
            try:
                item = self._queue.get_nowait()
            except queue.Empty:
                break
            if isinstance(item, _Job) and item.request_id:
                with self._cancel_lock:
                    self._cancel_ids.add(item.request_id)

    def cancel(self, request_id: str) -> None:
        with self._cancel_lock:
            self._cancel_ids.add(request_id)

    def recognize(self, request_id: str, audio: np.ndarray, language: str, hotwords: list[str]) -> bool:
        if self._state != "ready":
            return False
        self._queue.put(_Job("recognize", request_id=request_id, audio=audio, language=language, hotwords=hotwords))
        return True

    def update_hotwords(self, hotwords: list[str]) -> None:
        self._queue.put(_Job("hotwords", hotwords=list(hotwords)))

    def _run(self, generation: int, jobs: "queue.Queue[tuple]") -> None:
        try:
            encoder, decoder, tokenizer = self.model_files()
            missing = [p.name for p in (encoder, decoder, tokenizer) if not p.is_file()]
            if missing:
                raise FileNotFoundError(tr("engine.missing_models", missing=", ".join(missing), folder=encoder.parent))
            from .inference.engine import SenseVoiceInference
            from .inference.schema import ASREngineConfig

            t0 = time.perf_counter()
            engine = SenseVoiceInference(
                ASREngineConfig(
                    encoder_path=str(encoder),
                    decoder_path=str(decoder),
                    tokenizer_path=str(tokenizer),
                    onnx_provider="cpu",
                )
            )
            log.info("SenseVoice 模型加载完成，用时 %.2fs", time.perf_counter() - t0)
            if generation != self._generation:
                return
            self._set_state("ready")
        except Exception as exc:
            log.exception("ASR 引擎加载失败")
            if generation == self._generation:
                self._set_state("error", _humanize_error(exc))
            return

        while True:
            try:
                item = jobs.get()
            except Exception:
                break
            if item is _STOP or item == _STOP:
                break
            job: _Job = item
            if job.kind == "hotwords":
                try:
                    engine.update_hotwords(list(job.hotwords))
                except Exception:
                    log.exception("更新模型热词失败")
                continue
            if job.kind != "recognize" or job.audio is None:
                continue
            with self._cancel_lock:
                if job.request_id in self._cancel_ids:
                    self._cancel_ids.discard(job.request_id)
                    continue
            duration = float(len(job.audio)) / 16000.0
            t0 = time.perf_counter()
            try:
                result = engine.recognize(job.audio, lid=job.language or "auto", itn=True)
                elapsed = time.perf_counter() - t0
                text = str(getattr(result, "text", "") or "").strip()
                with self._cancel_lock:
                    cancelled = job.request_id in self._cancel_ids
                    self._cancel_ids.discard(job.request_id)
                if cancelled:
                    continue
                log.info("识别完成 %.2fs 音频 → %.2fs，%d 字", duration, elapsed, len(text))
                self.result_ready.emit(job.request_id, text, duration, elapsed, "")
            except Exception as exc:
                log.exception("识别失败")
                self.result_ready.emit(job.request_id, "", duration, time.perf_counter() - t0, _humanize_error(exc))
        if generation == self._generation:
            self._set_state("stopped")


def _humanize_error(exc: Exception) -> str:
    name = type(exc).__name__
    message = str(exc).strip() or name
    if isinstance(exc, FileNotFoundError):
        return message
    if "onnxruntime" in message.lower() or "protobuf" in message.lower() or isinstance(exc, ImportError):
        return tr("engine.component_failed", name=name, message=message)
    return tr("engine.generic", name=name, message=message)
