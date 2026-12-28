"""Tiny JSON settings store. No registry, no AppData — only data/config.json."""

from __future__ import annotations

import copy
import json
import logging
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .i18n import detect_ui_language, normalize_language, recognition_label, output_label
from .trigger_spec import DEFAULT_TRIGGER, canonical_trigger, is_preset

log = logging.getLogger(__name__)

LANGUAGES: dict[str, str] = {
    "auto": "自动识别",
    "zh": "中文",
    "en": "English",
    "ja": "日本語",
    "ko": "한국어",
    "yue": "粤语",
}
OUTPUT_MODES: dict[str, str] = {
    "direct": "直接输入",
    "paste": "剪贴板粘贴",
}
THEMES = ("light", "dark")
MAX_HISTORY = 200


def language_label(key: str, ui_language: str = "zh") -> str:
    return recognition_label(key, ui_language)


def output_mode_label(key: str, ui_language: str = "zh") -> str:
    return output_label(key, ui_language)


@dataclass
class AppConfig:
    trigger: str = DEFAULT_TRIGGER
    custom_triggers: list[str] = field(default_factory=lambda: [DEFAULT_TRIGGER])
    ui_language: str = field(default_factory=detect_ui_language)
    theme: str = "light"
    language: str = "auto"
    output_mode: str = "direct"
    strip_end_punctuation: bool = True
    save_records: bool = True
    save_audio: bool = False
    show_hud: bool = False
    hotwords: str = ""
    rules: str = ""
    history: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _clean_history(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    cleaned: list[dict[str, Any]] = []
    for item in value[:MAX_HISTORY]:
        if not isinstance(item, dict):
            continue
        text = item.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        stamp = str(item.get("time", ""))
        date = item.get("date")
        if not isinstance(date, str) or not date:
            # Older histories stored an ISO timestamp but no separate date.
            date = stamp[:10] if len(stamp) >= 10 and stamp[4:5] == "-" and stamp[7:8] == "-" else ""
        entry: dict[str, Any] = {
            "text": text,
            "time": stamp,
            "clock": str(item.get("clock", "")),
            "date": date,
            "duration": round(float(item.get("duration", 0.0) or 0.0), 2),
            "elapsed": round(float(item.get("elapsed", 0.0) or 0.0), 2),
            "delivered": bool(item.get("delivered", True)),
        }
        audio_file = item.get("audio_file")
        if isinstance(audio_file, str) and audio_file:
            entry["audio_file"] = audio_file
        cleaned.append(entry)
    return cleaned


def normalize_config(raw: Any) -> AppConfig:
    cfg = AppConfig()
    if not isinstance(raw, dict):
        return cfg
    trigger = canonical_trigger(raw.get("trigger"))
    if trigger is not None:
        cfg.trigger = trigger
    # Custom keys are an inventory; config.trigger remains the single active key.
    raw_custom = raw.get("custom_triggers")
    custom: list[str] = []
    if isinstance(raw_custom, list):
        for item in raw_custom:
            value = canonical_trigger(item)
            if value is None or is_preset(value) or value in custom:
                continue
            custom.append(value)
    else:
        # Configs written before custom_triggers existed keep the default side button.
        custom.append(DEFAULT_TRIGGER)
    if not is_preset(cfg.trigger) and cfg.trigger not in custom:
        custom.append(cfg.trigger)
    cfg.custom_triggers = custom
    ui_language = normalize_language(raw.get("ui_language"))
    cfg.ui_language = ui_language or detect_ui_language()
    if raw.get("theme") in THEMES:
        cfg.theme = raw["theme"]
    language = raw.get("language")
    if language in LANGUAGES:
        cfg.language = language
    mode = raw.get("output_mode")
    if mode in OUTPUT_MODES:
        cfg.output_mode = mode
    for key in ("strip_end_punctuation", "save_records", "save_audio", "show_hud"):
        value = raw.get(key)
        if isinstance(value, bool):
            setattr(cfg, key, value)
    for key in ("hotwords", "rules"):
        value = raw.get(key)
        if isinstance(value, str):
            setattr(cfg, key, value)
    cfg.history = _clean_history(raw.get("history"))
    return cfg


class ConfigStore:
    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> AppConfig:
        if not self.path.exists():
            return AppConfig()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return normalize_config(raw)
        except Exception as exc:  # corrupted or unreadable: start clean, keep old file
            log.warning("读取配置失败，将使用默认配置：%s", exc)
            return AppConfig()

    def save(self, config: AppConfig) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(config.as_dict(), ensure_ascii=False, indent=2)
        tmp_name = None
        try:
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=self.path.parent, prefix=".config-", suffix=".tmp", delete=False
            ) as handle:
                tmp_name = handle.name
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, self.path)
        except Exception:
            log.exception("保存配置失败")
            if tmp_name and os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
            raise

    def snapshot(self, config: AppConfig) -> AppConfig:
        return copy.deepcopy(config)
