from __future__ import annotations

import json

import pytest

from yuluo.config import AppConfig, ConfigStore, MAX_HISTORY, normalize_config


def test_defaults_match_product_spec():
    cfg = AppConfig()
    assert cfg.trigger == "mouse_x2"
    assert cfg.custom_triggers == ["mouse_x2"]
    assert cfg.language == "auto"
    assert cfg.output_mode == "direct"
    assert cfg.strip_end_punctuation is True
    assert cfg.save_records is True
    assert cfg.save_audio is False
    assert cfg.show_hud is False
    assert cfg.history == []


def test_normalize_rejects_unknown_values():
    cfg = normalize_config(
        {
            "trigger": "bogus",
            "language": "fr",
            "output_mode": "magic",
            "strip_end_punctuation": "yes",
            "save_records": 0,
            "hotwords": 123,
        }
    )
    assert cfg.trigger == "mouse_x2"
    assert cfg.language == "auto"
    assert cfg.output_mode == "direct"
    assert cfg.strip_end_punctuation is True
    assert cfg.save_records is True
    assert cfg.hotwords == ""
    assert cfg.show_hud is False


def test_normalize_accepts_valid_values_and_cleans_history():
    cfg = normalize_config(
        {
            "trigger": "mouse_x1",
            "language": "zh",
            "output_mode": "paste",
            "strip_end_punctuation": False,
            "save_audio": True,
            "show_hud": True,
            "hotwords": "语落\nCapsWriter",
            "rules": "赫兹 = Hz",
            "history": [
                {
                    "text": " 你好 ",
                    "time": "2026-12-28T10:00:00",
                    "clock": "10:00:00",
                    "date": "2026-12-28",
                    "duration": "2.345",
                    "elapsed": 0.2,
                    "delivered": False,
                    "audio_file": "x.wav",
                },
                {"text": "  ", "clock": "10:01:00"},
                "junk",
                {"text": "重发成功", "delivered": "yes"},
                {"text": "旧记录", "time": "2026-12-27T23:51:09", "clock": "23:51:09"},
            ],
        }
    )
    assert cfg.trigger == "mouse_x1"
    assert cfg.language == "zh"
    assert cfg.output_mode == "paste"
    assert cfg.strip_end_punctuation is False
    assert cfg.save_audio is True
    assert cfg.show_hud is True
    assert cfg.hotwords == "语落\nCapsWriter"
    assert len(cfg.history) == 3
    assert cfg.history[0]["text"] == " 你好 "
    assert cfg.history[0]["duration"] == 2.35
    assert cfg.history[0]["delivered"] is False
    assert cfg.history[0]["audio_file"] == "x.wav"
    assert cfg.history[0]["date"] == "2026-12-28"
    assert cfg.history[0]["time"] == "2026-12-28T10:00:00"
    assert "audio_file" not in cfg.history[1]
    assert cfg.history[1]["delivered"] is True
    assert cfg.history[1]["date"] == ""
    assert cfg.history[2]["date"] == "2026-12-27"


def test_history_is_capped():
    raw = {"history": [{"text": f"第{i}条"} for i in range(MAX_HISTORY + 50)]}
    cfg = normalize_config(raw)
    assert len(cfg.history) == MAX_HISTORY
    assert cfg.history[0]["text"] == "第0条"


def test_store_roundtrip_is_utf8_and_local(paths):
    store = ConfigStore(paths.config_file)
    cfg = store.load()
    assert cfg.trigger == "mouse_x2"
    cfg.hotwords = "语落\n阿尼亚"
    cfg.rules = "赫兹 = Hz"
    cfg.history.append({"text": "你好，世界", "delivered": False})
    store.save(cfg)
    assert paths.config_file.exists()
    raw = json.loads(paths.config_file.read_text(encoding="utf-8"))
    assert raw["hotwords"] == "语落\n阿尼亚"
    loaded = store.load()
    assert loaded.hotwords == "语落\n阿尼亚"
    assert loaded.rules == "赫兹 = Hz"
    assert loaded.history[0]["delivered"] is False
    assert not list(paths.data_dir.glob(".config-*.tmp"))


def test_old_config_without_hud_setting_stays_quiet():
    cfg = normalize_config({"output_mode": "direct", "history": [{"text": "旧记录"}]})
    assert cfg.show_hud is False
    assert cfg.history[0]["text"] == "旧记录"


def test_corrupt_config_falls_back_to_defaults_without_crashing(paths):
    paths.config_file.write_text("{ definitely not json", encoding="utf-8")
    cfg = ConfigStore(paths.config_file).load()
    assert cfg == AppConfig()
    # The unreadable file is preserved so the user can recover it manually.
    assert paths.config_file.read_text(encoding="utf-8") == "{ definitely not json"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("caps_lock", "caps_lock"),
        ("right_alt", "right_alt"),
        ("f2", "f2"),
        ("mouse_x1", "mouse_x1"),
        ("mouse_x2", "mouse_x2"),
        ("mouse_middle", "mouse_middle"),
        ("mouse_right", "mouse_right"),
        ("vk:41", "vk:41"),
        ("VK:A0", "vk:a0"),
        (" VK:20 ", "vk:20"),
    ],
)
def test_normalize_accepts_preset_captured_and_mouse_triggers(raw, expected):
    assert normalize_config({"trigger": raw}).trigger == expected


@pytest.mark.parametrize(
    "raw",
    ["", "mouse_left", "enter", "vk:", "vk:zz", "vk:07", "vk:1b", "vk:0x1b", "vk:ff", "vk:100", 42, None],
)
def test_normalize_rejects_unsafe_or_unknown_triggers(raw):
    assert normalize_config({"trigger": raw}).trigger == "mouse_x2"


def test_custom_key_trigger_survives_store_roundtrip(paths):
    store = ConfigStore(paths.config_file)
    cfg = store.load()
    cfg.trigger = "vk:20"
    cfg.custom_triggers.append("vk:20")
    store.save(cfg)
    loaded = store.load()
    assert loaded.trigger == "vk:20"
    assert loaded.custom_triggers == ["mouse_x2", "vk:20"]


def test_custom_trigger_inventory_is_clean_and_never_becomes_the_active_key_by_itself():
    cfg = normalize_config(
        {
            "trigger": "right_alt",
            "custom_triggers": ["vk:20", "caps_lock", "vk:20", "bogus", "vk:7B", "vk:1b", 42, "mouse_x1"],
        }
    )
    assert cfg.trigger == "right_alt"
    assert cfg.custom_triggers == ["vk:20", "vk:7b", "mouse_x1"]


def test_old_config_without_custom_inventory_keeps_side_button_available():
    cfg = normalize_config({"trigger": "f2"})
    assert cfg.trigger == "f2"
    assert cfg.custom_triggers == ["mouse_x2"]


def test_empty_custom_inventory_is_valid_when_a_preset_is_active():
    cfg = normalize_config({"trigger": "caps_lock", "custom_triggers": []})
    assert cfg.trigger == "caps_lock"
    assert cfg.custom_triggers == []


def test_active_custom_trigger_is_added_to_inventory_when_missing():
    cfg = normalize_config({"trigger": "vk:20", "custom_triggers": ["mouse_x2"]})
    assert cfg.trigger == "vk:20"
    assert cfg.custom_triggers == ["mouse_x2", "vk:20"]
