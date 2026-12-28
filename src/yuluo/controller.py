"""Application controller: trigger → record → in-process recognition → polish → type."""

from __future__ import annotations

import logging
import time
import uuid
import wave
from datetime import datetime
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QTimer, Signal

from .audio import AudioRecorder
from .config import AppConfig, ConfigStore, MAX_HISTORY
from .engine_thread import EngineService
from .i18n import tr
from .output import OutputManager
from .paths import AppPaths
from .postprocess import parse_hotwords, parse_rules, strip_trailing_punctuation
from .trigger import TriggerBridge, TriggerManager
from .trigger_spec import canonical_trigger, is_preset

log = logging.getLogger(__name__)

MIN_RECORD_SECONDS = 0.25
MIN_LEVEL = 0.01


def _extract_model_hotwords(text: str) -> list[str]:
    """Lines for the ASR hotword radar: only the target word, no variants/blacklists."""
    words: list[str] = []
    seen: set[str] = set()
    for line in (text or "").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        target = stripped.split("~~~", 1)[0].split("|", 1)[0].strip()
        if target and target not in seen:
            seen.add(target)
            words.append(target)
    return words


class AppController(QObject):
    state_changed = Signal(str)
    error_changed = Signal(str)
    notice = Signal(str, str)  # message, kind: info | success | error
    result_ready = Signal(dict)
    history_changed = Signal()
    config_changed = Signal()

    def __init__(self, paths: AppPaths, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.paths = paths
        self.store = ConfigStore(paths.config_file)
        self.config: AppConfig = self.store.load()
        self.output = OutputManager()
        self.recorder = AudioRecorder()
        self.engine = EngineService(paths)
        self.bridge = TriggerBridge()
        self.trigger = TriggerManager(self.bridge, self.config.trigger)
        self.enabled = True
        self.pending_count = 0
        self.error_text = ""
        self._phoneme = None
        self._rules = None
        self._loading_notified = False
        self._pending_audio: dict[str, np.ndarray] = {}
        self._shutdown_done = False

        self.bridge.pressed.connect(self._on_pressed)
        self.bridge.released.connect(self._on_released)
        self.bridge.cancelled.connect(self._on_cancelled)
        self.bridge.captured.connect(self._on_trigger_captured)
        self.engine.state_changed.connect(self._on_engine_state)
        self.engine.error_changed.connect(self._on_engine_error)
        self.engine.result_ready.connect(self._on_result)
        self._level_timer = QTimer(self)
        self._level_timer.setInterval(80)
        self._level_timer.timeout.connect(self._mirror_level)
        self._level_timer.start()
        # Keep track of the last real app in front of YuLuo so results can be
        # delivered there even when dictation started from our own orb button.
        self._foreground_timer = QTimer(self)
        self._foreground_timer.setInterval(120)
        self._foreground_timer.timeout.connect(self.output.remember_foreground)
        self._foreground_timer.start()
        self.level = 0.0
        self.trigger.start()

    # ---------- lifecycle ----------
    def start_engine(self) -> None:
        self.engine.start()

    def restart_engine(self) -> None:
        self.error_text = ""
        self.engine.start()

    def shutdown(self) -> None:
        if self._shutdown_done:
            return
        self._shutdown_done = True
        self._foreground_timer.stop()
        self.trigger.cancel_capture()
        self.trigger.stop()
        self.trigger.set_armed(False)
        if self.recorder.recording:
            self.recorder.cancel()
        self.engine.stop(timeout=2.0)
        try:
            self.store.save(self.config)
        except Exception:
            log.exception("退出时保存配置失败")

    def _mirror_level(self) -> None:
        if self.recorder.recording:
            self.level = float(self.recorder.level)
        else:
            self.level = max(0.0, self.level * 0.55 - 0.005)

    def current_state(self) -> str:
        if not self.enabled:
            return "paused"
        engine_state = self.engine.state
        if engine_state == "loading":
            return "loading"
        if engine_state == "error":
            return "error"
        if self.recorder.recording:
            return "listening"
        if self.pending_count > 0:
            return "recognizing"
        if engine_state == "ready":
            return "ready"
        return engine_state if engine_state else "unloaded"

    def _emit_state(self) -> None:
        self.state_changed.emit(self.current_state())

    def _set_error(self, message: str) -> None:
        self.error_text = message
        self.error_changed.emit(message)

    # ---------- engine ----------
    def _on_engine_state(self, _state: str) -> None:
        self.trigger.set_armed(self.enabled and self.engine.is_ready)
        if self.engine.is_ready:
            self.engine.update_hotwords(_extract_model_hotwords(self.config.hotwords))
        self._emit_state()

    def _on_engine_error(self, message: str) -> None:
        self._set_error(message)
        if message and self.engine.state == "error":
            self._emit_state()

    # ---------- trigger / recording ----------
    def _on_pressed(self) -> None:
        if not self.enabled or self.engine.state != "ready":
            return
        if self.recorder.recording:
            return
        try:
            self.recorder.start()
            log.info("开始录音")
            self._emit_state()
        except Exception as exc:
            log.exception("无法启动录音")
            self.notice.emit(tr("notice.mic_failed", error=exc), "error")

    # Public wrappers used by the on-screen hold-to-talk orb.
    def begin_recording(self) -> None:
        self._on_pressed()

    def end_recording(self) -> None:
        self._on_released()

    def _on_released(self) -> None:
        if not self.recorder.recording:
            return
        peak = self.recorder.peak
        audio = self.recorder.stop()
        self._emit_state()
        if audio.size < self.recorder.SAMPLE_RATE * MIN_RECORD_SECONDS:
            self.notice.emit(tr("notice.too_short"), "info")
            return
        if peak < MIN_LEVEL:
            self.notice.emit(tr("notice.no_sound"), "info")
            return
        request_id = uuid.uuid4().hex
        if not self.engine.recognize(request_id, audio, self.config.language, _extract_model_hotwords(self.config.hotwords)):
            self.notice.emit(tr("notice.engine_not_ready"), "error")
            return
        if self.config.save_audio:
            self._pending_audio[request_id] = audio
        self.pending_count += 1
        self._emit_state()

    def _on_cancelled(self) -> None:
        if self.recorder.recording:
            self.recorder.cancel()
            log.info("短按唤醒键，已忽略录音")
            self._emit_state()

    # ---------- results ----------
    def _polish(self, raw: str) -> str:
        text = raw.strip()
        if not text:
            return ""
        try:
            if self._phoneme is not None and self._phoneme.hotwords:
                text = self._phoneme.correct(text).text
            if self._rules is not None:
                text = self._rules.substitute(text)
        except Exception:
            log.exception("热词/规则后处理失败，使用原始识别结果")
        if self.config.strip_end_punctuation:
            text = strip_trailing_punctuation(text)
        return text.strip()

    def _on_result(self, request_id: str, raw: str, duration: float, elapsed: float, error: str) -> None:
        self.pending_count = max(0, self.pending_count - 1)
        audio = self._pending_audio.pop(request_id, None)
        if error:
            self._emit_state()
            self.notice.emit(tr("notice.recognize_failed", error=error), "error")
            payload = {
                "ok": False,
                "text": "",
                "error": error,
                "duration": duration,
                "elapsed": elapsed,
                "clock": datetime.now().strftime("%H:%M:%S"),
            }
            self.result_ready.emit(payload)
            return
        text = self._polish(raw)
        if not text:
            self._emit_state()
            self.notice.emit(tr("notice.no_text"), "info")
            self.result_ready.emit({"ok": False, "text": "", "error": "", "duration": duration, "elapsed": elapsed, "clock": datetime.now().strftime("%H:%M:%S")})
            return
        now = datetime.now()
        delivered, reason = self.output.send_text(text, self.config.output_mode)
        if not delivered:
            if reason in ("own_window", "target_unavailable", "no_target"):
                self.notice.emit(tr("notice.target_lost"), "error")
            else:
                self.notice.emit(tr("notice.delivery_failed"), "error")
        audio_file = self._save_audio(audio) if (self.config.save_audio and audio is not None) else ""
        entry = {
            "text": text,
            "time": now.isoformat(timespec="seconds"),
            "clock": now.strftime("%H:%M:%S"),
            "date": now.strftime("%Y-%m-%d"),
            "duration": round(duration, 2),
            "elapsed": round(elapsed, 2),
            "delivered": bool(delivered),
            "audio_file": audio_file,
        }
        self.config.history.insert(0, entry)
        self.config.history = self.config.history[:MAX_HISTORY]
        try:
            self.store.save(self.config)
        except Exception:
            log.exception("保存历史失败")
        if self.config.save_records:
            self._append_record(entry)
        self.history_changed.emit()
        self._emit_state()
        payload = dict(entry)
        payload.update({"ok": True, "error": "", "delivery_error": "" if delivered else reason})
        self.result_ready.emit(payload)

    def _append_record(self, entry: dict) -> None:
        try:
            self.paths.records_dir.mkdir(parents=True, exist_ok=True)
            now = datetime.now()
            path = self.paths.records_dir / f"{now:%Y-%m-%d}.md"
            is_new = not path.exists()
            lines = []
            if is_new:
                lines.append(f"# {now:%Y-%m-%d} 语落听写记录\n")
            lines.append(
                f"- {entry['clock']}（{entry['duration']:.1f}s 音频）：{entry['text']}\n"
            )
            with path.open("a", encoding="utf-8") as handle:
                handle.writelines(lines)
        except Exception:
            log.exception("写入听写记录失败")

    def _save_audio(self, audio: np.ndarray) -> str:
        try:
            self.paths.audio_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            path = self.paths.audio_dir / f"{stamp}.wav"
            pcm = (np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2")
            with wave.open(str(path), "wb") as handle:
                handle.setnchannels(1)
                handle.setsampwidth(2)
                handle.setframerate(self.recorder.SAMPLE_RATE)
                handle.writeframes(pcm.tobytes())
            return str(path)
        except Exception:
            log.exception("保存录音失败")
            return ""

    # ---------- settings ----------
    def set_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if self.enabled == enabled:
            return
        self.enabled = enabled
        if not enabled and self.recorder.recording:
            self.recorder.cancel()
        self.trigger.set_armed(self.enabled and self.engine.is_ready)
        self._emit_state()

    def _on_trigger_captured(self, trigger: str) -> None:
        self.register_custom_trigger(trigger)

    def register_custom_trigger(self, trigger: str) -> bool:
        """Add a captured custom key to the inventory and make it the active one.

        Preset keys are never duplicated into the custom list; capturing one
        simply selects that preset.
        """
        value = canonical_trigger(trigger)
        if value is None:
            return False
        if is_preset(value):
            return self.set_trigger(value)
        changed = False
        if value not in self.config.custom_triggers:
            self.config.custom_triggers.append(value)
            changed = True
        if value != self.trigger.active or value != self.config.trigger:
            changed = True
        self.trigger.set_active(value)
        self.config.trigger = value
        if changed:
            self._save_config()
        return True

    def set_trigger(self, trigger: str) -> bool:
        value = canonical_trigger(trigger)
        if value is None:
            return False
        changed = value != self.trigger.active or value != self.config.trigger
        self.trigger.set_active(value)
        if changed:
            self.config.trigger = value
            self._save_config()
        return True

    def remove_custom_trigger(self, trigger: str) -> bool:
        """Forget a saved custom key without ever choosing an unintended preset.

        An inactive custom key can always be removed.  Removing the active one
        hands wake-up duty to the first remaining custom key; if it is the only
        custom key left, the removal is refused so activation always stays on a
        key the user explicitly chose.
        """
        value = canonical_trigger(trigger)
        if value is None or is_preset(value):
            return False
        custom = list(self.config.custom_triggers)
        if value not in custom:
            return False
        was_active = value == self.trigger.active or value == self.config.trigger
        remaining = [key for key in custom if key != value]
        if was_active and not remaining:
            return False
        self.config.custom_triggers = remaining
        if was_active:
            self.config.trigger = remaining[0]
            self.trigger.set_active(remaining[0])
        self._save_config()
        return True

    def update_setting(self, **changes) -> None:
        for key, value in changes.items():
            if hasattr(self.config, key):
                setattr(self.config, key, value)
        self._save_config()

    def _save_config(self) -> None:
        try:
            self.store.save(self.config)
        except Exception:
            self.notice.emit(tr("notice.save_config_failed"), "error")
        self.config_changed.emit()

    def _ensure_phoneme(self):
        if self._phoneme is None:
            from .hotword.hot_phoneme import PhonemeCorrector

            self._phoneme = PhonemeCorrector(threshold=0.8, similar_threshold=0.6)
        return self._phoneme

    def _ensure_rules(self):
        if self._rules is None:
            from .hotword.hot_rule import RuleCorrector

            self._rules = RuleCorrector()
        return self._rules

    def apply_hotwords(self, text: str) -> None:
        parsed = parse_hotwords(text)
        model_words = _extract_model_hotwords(text)
        if self._phoneme is not None or parsed:
            self._ensure_phoneme().update_hotwords(text)
        self.engine.update_hotwords(model_words)
        self.config.hotwords = text
        self._save_config()

    def apply_rules(self, text: str) -> None:
        rules_text = "\n".join(parse_rules(text))
        self._ensure_rules().update_rules(rules_text)
        self.config.rules = text
        self._save_config()

    def reapply_postprocess(self) -> None:
        """Called when loading stored config into the editors."""
        if self.config.hotwords.strip():
            self.apply_hotwords(self.config.hotwords)
        if self.config.rules.strip():
            self.apply_rules(self.config.rules)

    def copy_text(self, text: str) -> bool:
        from PySide6.QtGui import QGuiApplication

        clipboard = QGuiApplication.clipboard()
        if clipboard is None:
            return False
        clipboard.setText(text)
        return True

    def redeliver(self, text: str, mode: str | None = None) -> tuple[bool, str]:
        return self.output.send_text(text, mode or self.config.output_mode)
