"""Trigger identifiers, labels and validation."""

from __future__ import annotations

from typing import Any

from .i18n import current_language

TRIGGER_PRESETS: dict[str, str] = {
    "caps_lock": "Caps Lock",
    "right_alt": "右 Alt",
    "f2": "F2",
}
DEFAULT_TRIGGER = "mouse_x2"

_BASIC_SPECS: dict[str, dict[str, Any]] = {
    "caps_lock": {"kind": "keyboard", "vk": 0x14},
    "right_alt": {"kind": "keyboard", "vk": 0xA5},
    "f2": {"kind": "keyboard", "vk": 0x71},
}
_VK_TO_PRESET = {int(spec["vk"]): name for name, spec in _BASIC_SPECS.items()}
_MOUSE_LABELS: dict[str, str] = {
    "x1": "鼠标 X1",
    "x2": "鼠标 X2",
    "middle": "鼠标中键",
    "right": "鼠标右键",
}
_MOUSE_IDS = {button: f"mouse_{button}" for button in _MOUSE_LABELS}
_ID_TO_MOUSE = {trigger: button for button, trigger in _MOUSE_IDS.items()}

_KEY_LABELS: dict[int, str] = {
    0x08: "Backspace",
    0x09: "Tab",
    0x0D: "Enter",
    0x10: "Shift",
    0x11: "Ctrl",
    0x12: "Alt",
    0x13: "Pause",
    0x14: "Caps Lock",
    0x1B: "Esc",
    0x20: "空格",
    0x21: "Page Up",
    0x22: "Page Down",
    0x23: "End",
    0x24: "Home",
    0x25: "←",
    0x26: "↑",
    0x27: "→",
    0x28: "↓",
    0x2C: "Print Screen",
    0x2D: "Insert",
    0x2E: "Delete",
    0x5B: "左 Win",
    0x5C: "右 Win",
    0x5D: "菜单键",
    0x6A: "小键盘 *",
    0x6B: "小键盘 +",
    0x6D: "小键盘 -",
    0x6E: "小键盘 .",
    0x6F: "小键盘 /",
    0x90: "Num Lock",
    0x91: "Scroll Lock",
    0xA0: "左 Shift",
    0xA1: "右 Shift",
    0xA2: "左 Ctrl",
    0xA3: "右 Ctrl",
    0xA4: "左 Alt",
    0xA5: "右 Alt",
    0xA6: "浏览器后退",
    0xA7: "浏览器前进",
    0xA8: "浏览器刷新",
    0xA9: "浏览器停止",
    0xAA: "浏览器搜索",
    0xAB: "浏览器收藏",
    0xAC: "浏览器主页",
    0xAD: "静音",
    0xAE: "音量减",
    0xAF: "音量加",
    0xB0: "下一曲",
    0xB1: "上一曲",
    0xB2: "停止播放",
    0xB3: "播放/暂停",
    0xBA: "分号",
    0xBB: "等号",
    0xBC: "逗号",
    0xBD: "减号",
    0xBE: "句号",
    0xBF: "斜杠",
    0xC0: "反引号",
    0xDB: "左方括号",
    0xDC: "反斜杠",
    0xDD: "右方括号",
    0xDE: "引号",
}

_EN_KEY_LABELS: dict[int, str] = {
    0x20: "Space",
    0x5B: "Left Win",
    0x5C: "Right Win",
    0x5D: "Menu",
    0x6A: "Numpad *",
    0x6B: "Numpad +",
    0x6D: "Numpad -",
    0x6E: "Numpad .",
    0x6F: "Numpad /",
    0xA0: "Left Shift",
    0xA1: "Right Shift",
    0xA2: "Left Ctrl",
    0xA3: "Right Ctrl",
    0xA4: "Left Alt",
    0xA5: "Right Alt",
    0xA6: "Browser Back",
    0xA7: "Browser Forward",
    0xA8: "Browser Refresh",
    0xA9: "Browser Stop",
    0xAA: "Browser Search",
    0xAB: "Browser Favorites",
    0xAC: "Browser Home",
    0xAD: "Mute",
    0xAE: "Volume Down",
    0xAF: "Volume Up",
    0xB0: "Next Track",
    0xB1: "Previous Track",
    0xB2: "Stop Media",
    0xB3: "Play/Pause",
    0xBA: "Semicolon",
    0xBB: "Equals",
    0xBC: "Comma",
    0xBD: "Minus",
    0xBE: "Period",
    0xBF: "Slash",
    0xC0: "Backquote",
    0xDB: "Left Bracket",
    0xDC: "Backslash",
    0xDD: "Right Bracket",
    0xDE: "Quote",
}

_EN_TRIGGER_LABELS: dict[str, str] = {
    "caps_lock": "Caps Lock",
    "right_alt": "Right Alt",
    "f2": "F2",
    "mouse_x1": "Mouse X1",
    "mouse_x2": "Mouse X2",
    "mouse_middle": "Middle click",
    "mouse_right": "Right click",
}


def key_label(vk: int, language: str | None = None) -> str:
    lang = language or current_language()
    if vk in _KEY_LABELS:
        return _EN_KEY_LABELS.get(vk, _KEY_LABELS[vk]) if lang == "en" else _KEY_LABELS[vk]
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        return chr(vk)
    if 0x60 <= vk <= 0x69:
        return f"Numpad {vk - 0x60}" if lang == "en" else f"小键盘 {vk - 0x60}"
    if 0x70 <= vk <= 0x87:
        return f"F{vk - 0x6F}"
    return f"Key {vk:02X}" if lang == "en" else f"按键 {vk:02X}"


def canonical_trigger(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if text in TRIGGER_PRESETS or text in _ID_TO_MOUSE:
        return text
    if text.lower().startswith("vk:"):
        try:
            vk = int(text[3:], 16)
        except ValueError:
            return None
        if 0x08 <= vk <= 0xFE and vk not in (0x1B,):
            return text.lower()
    return None


def trigger_spec(trigger: str) -> dict[str, Any] | None:
    value = canonical_trigger(trigger)
    if value is None:
        return None
    if value in _BASIC_SPECS:
        return dict(_BASIC_SPECS[value])
    if value in _ID_TO_MOUSE:
        return {"kind": "mouse", "button": _ID_TO_MOUSE[value]}
    vk = int(value[3:], 16)
    if vk in _VK_TO_PRESET:
        return dict(_BASIC_SPECS[_VK_TO_PRESET[vk]])
    return {"kind": "keyboard", "vk": vk}


def trigger_label(trigger: str, language: str | None = None) -> str:
    lang = language or current_language()
    value = canonical_trigger(trigger)
    if value is None:
        return TRIGGER_PRESETS["caps_lock"] if trigger is None else str(trigger)
    if lang == "en" and value in _EN_TRIGGER_LABELS:
        return _EN_TRIGGER_LABELS[value]
    if value in TRIGGER_PRESETS:
        return TRIGGER_PRESETS[value]
    if value in _ID_TO_MOUSE:
        return _MOUSE_LABELS[_ID_TO_MOUSE[value]]
    return key_label(int(value[3:], 16), lang)


def captured_key_trigger(vk: int) -> str:
    vk = int(vk) & 0xFF
    if vk in _VK_TO_PRESET:
        return _VK_TO_PRESET[vk]
    return f"vk:{vk:02x}"


def captured_mouse_trigger(button: str) -> str | None:
    return _MOUSE_IDS.get(button)


def is_preset(trigger: str) -> bool:
    return trigger in TRIGGER_PRESETS
