"""YuLuo's visual language: white and black monochrome surfaces.

Warm orange is reserved for one state only: the voice bar while listening.
All colours live in the active palette so widgets can switch themes instantly.
"""

from __future__ import annotations

from functools import lru_cache
from string import Template

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from ..i18n import current_language

_LIGHT = {
    "mode": "light",
    "bg": "#F3F3F3",
    "surface": "#FFFFFF",
    "surface_soft": "#F8F8F8",
    "surface_alt": "#FAFAFA",
    "pine": "#1D1D1D",
    "pine_light": "#2B2B2B",
    "primary": "#1A1A1A",
    "primary_hover": "#303030",
    "primary_pressed": "#000000",
    "primary_soft": "#ECECEC",
    "primary_disabled_bg": "#C9C9C9",
    "primary_disabled_fg": "#F5F5F5",
    "on_primary": "#FFFFFF",
    "lime": "#FFFFFF",
    "ink": "#181818",
    "ink_soft": "#1F1F1F",
    "body": "#262626",
    "secondary": "#333333",
    "copy": "#4A4A4A",
    "muted": "#666666",
    "faint": "#6E6E6E",
    "border": "#DCDCDC",
    "border_strong": "#C6C6C6",
    "border_hover": "#B8B8B8",
    "border_hover_strong": "#A8A8A8",
    "edge_hover": "#AEAEAE",
    "focus_border": "#8C8C8C",
    "danger": "#1A1A1A",
    "danger_soft": "#F0F0F0",
    "success": "#1A1A1A",
    "sidebar_bg": "#FFFFFF",
    "sidebar_text": "#3F3F3F",
    "sidebar_muted": "#757575",
    "sidebar_strong": "#333333",
    "sidebar_heading": "#111111",
    "sidebar_active": "#1D1D1D",
    "sidebar_active_fg": "#FFFFFF",
    "sidebar_hover": "#EDEDED",
    "sidebar_hover_fg": "#111111",
    "sidebar_line": "#E2E2E2",
    "status_text": "#3A3A3A",
    "status_bg": "#FFFFFF",
    "voice_idle": "#D9D9D9",
    "voice_idle_hover": "#CFCFCF",
    "voice_idle_border": "#C2C2C2",
    "voice_idle_hover_border": "#B6B6B6",
    "voice_idle_ink": "#262626",
    "voice_idle_muted": "#555555",
    "voice_idle_hint": "#444444",
    "voice_idle_wave_active": "#6B6B6B",
    "voice_idle_wave": "#858585",
    "voice_key_border": "#5A5A5A",
    "voice_listening_bg": "#B05712",
    "voice_listening_border": "#97480E",
    "voice_listening_hover_border": "#FFE0C2",
    "voice_listening_ink": "#FFFFFF",
    "voice_listening_subtle": "#FFF4EA",
    "voice_listening_wave": "#FFF8F2",
    # Legacy names used by older callers now point at the active state.
    "voice_pressed": "#B05712",
    "voice_pressed_border": "#97480E",
    "voice_disabled": "#E5E5E5",
    "track_off": "#CECECE",
    "track_disabled": "#E5E5E5",
    "knob": "#FFFFFF",
    "dark_surface": "#1C1C1C",
    "guide_bg": "#FAFAFA",
    "guide_border": "#ECECEC",
    "guide_label": "#6E6E6E",
    "guide_text": "#262626",
    "chip_bg": "#EAEAEA",
    "chip_text": "#4A4A4A",
    "error_body": "#4A4A4A",
    "error_banner_bg": "#FAFAFA",
    "error_banner_border": "#BDBDBD",
    "secondary_bg": "#FFFFFF",
    "secondary_hover_bg": "#F2F2F2",
    "secondary_pressed_bg": "#E6E6E6",
    "secondary_disabled_bg": "#F7F7F7",
    "secondary_disabled_fg": "#A0A0A0",
    "ghost_hover": "#EAEAEA",
    "ghost_pressed": "#DEDEDE",
    "ghost_disabled": "#A8A8A8",
    "chip_hover": "#F2F2F2",
    "chip_disabled_bg": "#F5F5F5",
    "chip_disabled_fg": "#9E9E9E",
    "input_bg": "#FCFCFC",
    "input_focus_bg": "#FFFFFF",
    "input_border": "#CFCFCF",
    "input_focus_border": "#1A1A1A",
    "selection_bg": "#D5D5D5",
    "selection_fg": "#111111",
    "combo_hover_border": "#9C9C9C",
    "combo_arrow": "#555555",
    "combo_select_bg": "#E8E8E8",
    "combo_select_fg": "#111111",
    "scrollbar": "#C3C3C3",
    "scrollbar_hover": "#9E9E9E",
    "tooltip_bg": "#1E1E1E",
    "tooltip_fg": "#FAFAFA",
    "menu_select_bg": "#E9E9E9",
    "menu_select_fg": "#111111",
    "link": "#333333",
    "link_hover": "#000000",
    "toast_bg": "#202020",
    "toast_fg": "#FAFAFA",
    "toast_border": "#202020",
    "toast_success_bg": "#FFFFFF",
    "toast_success_fg": "#181818",
    "toast_success_border": "#BDBDBD",
    "toast_error_bg": "#111111",
    "toast_error_fg": "#FFFFFF",
    "toast_error_border": "#000000",
    "hud_bg": "#1C1C1C",
    "hud_border": "#3C3C3C",
    "hud_fg": "#FAFAFA",
    "hud_muted": "#BDBDBD",
    "hud_dim": "#B5B5B5",
    "hud_accent": "#F2A45C",
}

_DARK = {
    "mode": "dark",
    "bg": "#0F1110",
    "surface": "#171A18",
    "surface_soft": "#1C201D",
    "surface_alt": "#131615",
    "pine": "#F0F2EE",
    "pine_light": "#D8DDD8",
    "primary": "#EEF1EC",
    "primary_hover": "#FFFFFF",
    "primary_pressed": "#D5DBD5",
    "primary_soft": "#252B27",
    "primary_disabled_bg": "#2D332F",
    "primary_disabled_fg": "#6D766F",
    "on_primary": "#111412",
    "lime": "#111412",
    "ink": "#ECEFEA",
    "ink_soft": "#E6EAE5",
    "body": "#DDE2DD",
    "secondary": "#C5CCC6",
    "copy": "#B3BBB5",
    "muted": "#9CA49E",
    "faint": "#7B847E",
    "border": "#2A2F2C",
    "border_strong": "#3B423D",
    "border_hover": "#4C554F",
    "border_hover_strong": "#5B665F",
    "edge_hover": "#5F6B64",
    "focus_border": "#8C9990",
    "danger": "#E3E8E3",
    "danger_soft": "#202622",
    "success": "#E3E8E3",
    "sidebar_bg": "#0A0C0B",
    "sidebar_text": "#AEB6AF",
    "sidebar_muted": "#747D77",
    "sidebar_strong": "#C2CAC3",
    "sidebar_heading": "#F1F4F0",
    "sidebar_active": "#ECEfEA",
    "sidebar_active_fg": "#111512",
    "sidebar_hover": "#181C1A",
    "sidebar_hover_fg": "#F2F5F1",
    "sidebar_line": "#1E2320",
    "status_text": "#D6DCD7",
    "status_bg": "#171A18",
    "voice_idle": "#1B1F1C",
    "voice_idle_hover": "#232824",
    "voice_idle_border": "#303632",
    "voice_idle_hover_border": "#46514A",
    "voice_idle_ink": "#E0E6E1",
    "voice_idle_muted": "#98A39B",
    "voice_idle_hint": "#87928A",
    "voice_idle_wave_active": "#D7DED8",
    "voice_idle_wave": "#77827A",
    "voice_key_border": "#AAB6AC",
    "voice_listening_bg": "#B05712",
    "voice_listening_border": "#D98A48",
    "voice_listening_hover_border": "#FFE0C2",
    "voice_listening_ink": "#FFFFFF",
    "voice_listening_subtle": "#FFF4EA",
    "voice_listening_wave": "#FFF5EB",
    "voice_pressed": "#B05712",
    "voice_pressed_border": "#D98A48",
    "voice_disabled": "#1D211E",
    "track_off": "#343B36",
    "track_disabled": "#252B27",
    "knob": "#F4F6F3",
    "dark_surface": "#1C201D",
    "guide_bg": "#1C201D",
    "guide_border": "#2A302C",
    "guide_label": "#89928B",
    "guide_text": "#DCE2DD",
    "chip_bg": "#232A26",
    "chip_text": "#B5BEB7",
    "error_body": "#B5BDB6",
    "error_banner_bg": "#1A1E1B",
    "error_banner_border": "#3A423D",
    "secondary_bg": "#171A18",
    "secondary_hover_bg": "#222824",
    "secondary_pressed_bg": "#2A312C",
    "secondary_disabled_bg": "#151816",
    "secondary_disabled_fg": "#5A635C",
    "ghost_hover": "#242B26",
    "ghost_pressed": "#2D352F",
    "ghost_disabled": "#5F6B63",
    "chip_hover": "#222824",
    "chip_disabled_bg": "#1B1F1D",
    "chip_disabled_fg": "#657068",
    "input_bg": "#111412",
    "input_focus_bg": "#151917",
    "input_border": "#303732",
    "input_focus_border": "#8E9C92",
    "selection_bg": "#3A4B40",
    "selection_fg": "#FFFFFF",
    "combo_hover_border": "#657169",
    "combo_arrow": "#9AA59D",
    "combo_select_bg": "#2A342D",
    "combo_select_fg": "#F1F5F1",
    "scrollbar": "#353D37",
    "scrollbar_hover": "#566259",
    "tooltip_bg": "#E8ECE7",
    "tooltip_fg": "#111512",
    "menu_select_bg": "#26312A",
    "menu_select_fg": "#F4F7F3",
    "link": "#B8C1BA",
    "link_hover": "#FFFFFF",
    "toast_bg": "#E8ECE7",
    "toast_fg": "#121512",
    "toast_border": "#E8ECE7",
    "toast_success_bg": "#252C27",
    "toast_success_fg": "#F0F3EF",
    "toast_success_border": "#46524A",
    "toast_error_bg": "#F0F2EE",
    "toast_error_fg": "#161916",
    "toast_error_border": "#FFFFFF",
    "hud_bg": "#1B1F1C",
    "hud_border": "#414A44",
    "hud_fg": "#F8FAF6",
    "hud_muted": "#B7C0B9",
    "hud_dim": "#A3AFA6",
    "hud_accent": "#E8A15C",
}

_PALETTES = {"light": _LIGHT, "dark": _DARK}
_mode = "light"
COLORS: dict[str, str] = dict(_LIGHT)


def current_theme() -> str:
    return _mode


def set_theme(mode: str | None) -> str:
    """Switch the active palette in place (widgets keep using ``theme.COLORS``)."""
    global _mode
    _mode = mode if mode in _PALETTES else "light"
    COLORS.clear()
    COLORS.update(_PALETTES[_mode])
    return _mode


def palette(mode: str | None = None) -> dict[str, str]:
    return _PALETTES.get(mode or _mode, _LIGHT)


LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
  <rect x="4" y="4" width="120" height="120" rx="30" fill="#1B1B1B"/>
  <g fill="#FFFFFF">
    <rect x="31" y="58" width="9" height="18" rx="4.5"/>
    <rect x="48" y="46" width="9" height="42" rx="4.5"/>
    <rect x="65" y="34" width="9" height="64" rx="4.5"/>
    <rect x="82" y="50" width="9" height="36" rx="4.5"/>
  </g>
  <circle cx="101" cy="35" r="5.5" fill="#A6A6A6"/>
</svg>
"""

_LOGO_DARK = """<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
  <rect x="4" y="4" width="120" height="120" rx="30" fill="#ECEfEA"/>
  <g fill="#121512">
    <rect x="31" y="58" width="9" height="18" rx="4.5"/>
    <rect x="48" y="46" width="9" height="42" rx="4.5"/>
    <rect x="65" y="34" width="9" height="64" rx="4.5"/>
    <rect x="82" y="50" width="9" height="36" rx="4.5"/>
  </g>
  <circle cx="101" cy="35" r="5.5" fill="#7C857E"/>
</svg>
"""

_ICON_BODIES = {
    "mic": '<path d="M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3Z"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0"/><path d="M12 18v3M8.5 21h7"/>',
    "history": '<path d="M3.5 12a8.5 8.5 0 1 0 2.8-6.3L3.5 8"/><path d="M3.5 3.5V8h4.5"/><path d="M12 7.5v5l3.2 1.9"/>',
    "hotword": '<path d="m11 3 1.9 5.1L18 10l-5.1 1.9L11 17l-1.9-5.1L6 10l5.1-1.9L11 3Z"/><path d="m19 14 .9 2.4 2.4.9-2.4.9L19 20.6l-.9-2.4-2.4-.9 2.4-.9L19 14Z"/><path d="m5 16 .6 1.6 1.6.6-1.6.6L5 20.4l-.6-1.6-1.6-.6 1.6-.6L5 16Z"/>',
    "sliders": '<path d="M4 7h9M19 7h1M4 17h1M11 17h9"/><circle cx="16" cy="7" r="2.3"/><circle cx="8" cy="17" r="2.3"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.8h.01"/>',
    "copy": '<rect x="8.5" y="8.5" width="11.5" height="11.5" rx="2.5"/><path d="M15.5 8.5V6.5a2 2 0 0 0-2-2h-7a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h2"/>',
    "check": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    "x": '<path d="M6 6l12 12M18 6 6 18"/>',
    "refresh": '<path d="M20 12a8 8 0 0 0-14.2-4.8L4 9"/><path d="M4 4v5h5"/><path d="M4 12a8 8 0 0 0 14.2 4.8L20 15"/><path d="M20 20v-5h-5"/>',
    "play": '<path d="M8 5.2v13.6L19 12 8 5.2Z" fill="currentColor" stroke="none"/>',
    "stop": '<rect x="6.5" y="6.5" width="11" height="11" rx="1.8" fill="currentColor" stroke="none"/>',
    "pause": '<path d="M9 5v14M15 5v14"/>',
    "trash": '<path d="M4 7h16M9 7V4.5h6V7M6.5 7l1 12.5h9l1-12.5M10 11v5M14 11v5"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z"/>',
    "shield": '<path d="M12 3 5 6v5c0 4.4 2.8 7.8 7 10 4.2-2.2 7-5.6 7-10V6l-7-3Z"/><path d="m9 12 2 2 4-4.5"/>',
    "chevron": '<path d="m9 5 7 7-7 7"/>',
    "wave": '<path d="M4 10v4M8 7v10M12 4v16M16 8v8M20 11v2"/>',
    "spark": '<path d="m12 3 2 6 6 2-6 2-2 6-2 6-2-6-6-2 6-2-2-6Z"/>',
    "keyboard": '<rect x="2.5" y="6" width="19" height="12" rx="2.5"/><path d="M6.5 10h.01M10 10h.01M13.5 10h.01M17 10h.01M7.5 14h9"/>',
    "pen": '<path d="m4 20 4.2-1 10.6-10.6a2.1 2.1 0 0 0-3-3L5.2 16 4 20Z"/><path d="m14.5 6.5 3 3"/>',
}


def icon_svg(name: str, color: str) -> str:
    body = _ICON_BODIES.get(name, _ICON_BODIES["info"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" color="{color}" stroke-width="1.8" stroke-linecap="round" '
        f'stroke-linejoin="round">{body}</svg>'
    )


@lru_cache(maxsize=512)
def icon_pixmap(name: str, color: str = "#181818", size: int = 20, dpr: float = 2.0) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(icon_svg(name, color).encode("utf-8")))
    pixmap = QPixmap(QSize(int(size * dpr), int(size * dpr)))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


def icon(name: str, color: str = "#181818", size: int = 20) -> QIcon:
    return QIcon(icon_pixmap(name, color, size))


def themed_icon(name: str, size: int = 20) -> QIcon:
    return icon(name, COLORS["secondary"], size)


def _render_logo(svg: str, size: int, dpr: float) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(QSize(int(size * dpr), int(size * dpr)))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


@lru_cache(maxsize=24)
def _logo_cached(size: int, dpr: float, mode: str) -> QPixmap:
    return _render_logo(_LOGO_DARK if mode == "dark" else LOGO_SVG, size, dpr)


def logo_pixmap(size: int = 64, dpr: float = 2.0, mode: str | None = None) -> QPixmap:
    return _logo_cached(int(size), float(dpr), mode or ("light" if _mode == "light" else "dark"))


def brand_icon() -> QIcon:
    """Application/tray icon keeps the ink tile brand on both themes."""
    result = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        result.addPixmap(_render_logo(LOGO_SVG, size, 1.0))
    return result


def ui_font(size: int = 10, weight: int = 400) -> QFont:
    family = "Segoe UI" if current_language() == "en" else "Microsoft YaHei UI"
    font = QFont(family, size)
    if font.family().lower() != family.lower() and family != "Segoe UI":
        font.setFamily("Segoe UI")
    if weight == 600:
        font.setWeight(QFont.Weight.DemiBold)
    elif 100 <= weight <= 900:
        font.setWeight(QFont.Weight(weight))
    return font


def _template() -> Template:
    return Template(
        """
* { outline: 0; }
QWidget {
    color: $ink;
    font-family: $font_family;
    font-size: 13px;
}
QWidget#root, QMainWindow { background: $bg; }
QFrame#sidebar { background: $sidebar_bg; border: none; border-right: 1px solid $sidebar_line; }
QLabel#brandTitle { color: $sidebar_heading; font-size: 20px; font-weight: 700; letter-spacing: 2px; }
QLabel#brandSub { color: $sidebar_muted; font-size: 9px; letter-spacing: 1px; }
QLabel#sideSection { color: $sidebar_muted; font-size: 10px; font-weight: 600; letter-spacing: 1px; }
QLabel#sideFooter { color: $sidebar_muted; font-size: 11px; }
QLabel#sideFooterStrong { color: $sidebar_strong; font-size: 11px; font-weight: 600; }
QFrame#sidebarLine { background: $sidebar_line; border: none; }
QPushButton#navButton {
    background: transparent; color: $sidebar_text; border: none; border-radius: 6px;
    text-align: left; padding: 8px 12px; font-size: 13px; font-weight: 500;
}
QPushButton#navButton:hover { background: $sidebar_hover; color: $sidebar_hover_fg; }
QPushButton#navButton:checked { background: $sidebar_active; color: $sidebar_active_fg; font-weight: 600; }
QFrame#statusPill { background: $status_bg; border: 1px solid $border; border-radius: 14px; }
QFrame#statusPill[pressed="true"] { background: $voice_listening_bg; border: 1px solid $voice_listening_bg; }
QLabel#statusPillText { color: $status_text; font-size: 12px; font-weight: 500; }
QLabel#statusPillText[pressed="true"] { color: $voice_listening_ink; font-weight: 600; }
QLabel#pageTitle { color: $ink; font-size: 21px; font-weight: 700; }
QLabel#pageSubtitle { color: $muted; font-size: 12px; }
QLabel#aboutName { color: $ink; font-size: 22px; font-weight: 700; }
QLabel#aboutTagline { color: $copy; font-size: 12px; font-weight: 600; }
QLabel#featureLabel { color: $body; font-size: 12px; font-weight: 600; }
QLabel#creditName { color: $ink; font-size: 13px; font-weight: 600; }
QLabel#creditBody { color: $copy; font-size: 12px; }
QFrame#card { background: $surface; border: 1px solid $border; border-radius: 10px; }
QFrame#softCard { background: $surface_soft; border: 1px solid $border; border-radius: 8px; }
QFrame#historyItem { background: $surface; border: 1px solid $border; border-radius: 8px; }
QFrame#historyItem:hover { border-color: $border_hover; }
QFrame#historyItem[latest="true"] { border-color: $edge_hover; }
QLabel#cardEyebrow { color: $muted; font-size: 11px; font-weight: 600; letter-spacing: 0.5px; }
QLabel#cardTitle { color: $ink; font-size: 14px; font-weight: 700; }
QLabel#cardHeading { color: $ink; font-size: 16px; font-weight: 700; }
QLabel#muted { color: $muted; font-size: 12px; }
QLabel#faint { color: $faint; font-size: 11px; }
QFrame#guidePanel { background: $guide_bg; border: 1px solid $guide_border; border-radius: 8px; }
QLabel#guideLabel { color: $guide_label; font-size: 12px; font-weight: 600; }
QLabel#guideText { color: $guide_text; font-size: 12px; }
QLabel#resultText { color: $ink; font-size: 13px; font-weight: 500; }
QLabel#audioOnlyText { color: $muted; font-size: 13px; font-weight: 500; }
QLabel#bigResultText { color: $ink; font-size: 13px; font-weight: 500; }
QLabel#historyTime { color: $ink_soft; font-size: 12px; font-weight: 700; }
QLabel#historyDate { color: $faint; font-size: 10px; }
QLabel#latestChip { background: $primary; color: $on_primary; font-size: 10px; font-weight: 600; padding: 2px 6px; border-radius: 3px; }
QLabel#notDelivered { color: $muted; font-size: 11px; }
QLabel#emptyState { color: $muted; font-size: 13px; padding: 28px 16px; }
QLabel#chip {
    background: $chip_bg; color: $chip_text; font-size: 11px; font-weight: 500;
    padding: 3px 8px; border-radius: 4px;
}
QLabel#neutralChip {
    background: $chip_bg; color: $chip_text; font-size: 11px; font-weight: 500;
    padding: 3px 8px; border-radius: 4px;
}
QLabel#errorTitle { color: $ink; font-size: 13px; font-weight: 700; }
QLabel#errorBody { color: $error_body; font-size: 12px; }
QFrame#errorBanner { background: $error_banner_bg; border: 1px solid $error_banner_border; border-radius: 8px; }
QPushButton#primaryButton {
    background: $primary; color: $on_primary; border: none; border-radius: 6px;
    padding: 7px 14px; font-size: 12px; font-weight: 600;
}
QPushButton#primaryButton:hover { background: $primary_hover; }
QPushButton#primaryButton:pressed { background: $primary_pressed; }
QPushButton#primaryButton:disabled { background: $primary_disabled_bg; color: $primary_disabled_fg; }
QPushButton#secondaryButton {
    background: $secondary_bg; color: $secondary; border: 1px solid $border_strong; border-radius: 6px;
    padding: 6px 12px; font-size: 12px; font-weight: 500;
}
QPushButton#secondaryButton:hover { background: $secondary_hover_bg; border-color: $border_hover_strong; }
QPushButton#secondaryButton:pressed { background: $secondary_pressed_bg; }
QPushButton#secondaryButton:disabled { color: $secondary_disabled_fg; background: $secondary_disabled_bg; }
QPushButton#ghostButton {
    background: transparent; color: $secondary; border: none; border-radius: 5px;
    padding: 4px 7px; font-size: 12px; font-weight: 500;
}
QPushButton#ghostButton:hover { background: $ghost_hover; color: $ink; }
QPushButton#ghostButton:pressed { background: $ghost_pressed; }
QPushButton#ghostButton:disabled { color: $ghost_disabled; }
QPushButton#ghostButton[playing="true"] { background: $primary; color: $on_primary; font-weight: 600; }
QPushButton#ghostButton[playing="true"]:hover { background: $primary_hover; color: $on_primary; }
QPushButton#ghostButton[playing="true"]:pressed { background: $primary_pressed; }
QPushButton#dangerGhost {
    background: transparent; color: $secondary; border: none; border-radius: 5px;
    padding: 4px 7px; font-size: 12px; font-weight: 500;
}
QPushButton#dangerGhost:hover { background: $ghost_hover; }
QPushButton#chipButton, QPushButton#addTriggerButton {
    background: $secondary_bg; color: $secondary; border: 1px solid $border_strong; border-radius: 6px;
    padding: 5px 12px; font-size: 12px; font-weight: 500;
}
QPushButton#addTriggerButton { padding: 0; font-size: 18px; font-weight: 400; }
QPushButton#chipButton:hover, QPushButton#addTriggerButton:hover { background: $chip_hover; border-color: $border_hover_strong; }
QPushButton#chipButton:checked, QPushButton#addTriggerButton:checked { background: $primary; border-color: $primary; color: $on_primary; font-weight: 600; }
QPushButton#chipButton:disabled, QPushButton#addTriggerButton:disabled { color: $chip_disabled_fg; background: $chip_disabled_bg; }
QLabel#triggerLabel { color: $secondary; font-size: 12px; font-weight: 500; }
QLabel#triggerHint { color: $muted; font-size: 11px; padding-left: 2px; }
QPlainTextEdit, QTextEdit, QLineEdit {
    background: $input_bg; color: $ink; border: 1px solid $input_border; border-radius: 6px;
    padding: 8px 10px; selection-background-color: $selection_bg; selection-color: $selection_fg;
    font-size: 13px;
}
QPlainTextEdit:focus, QLineEdit:focus { border: 1px solid $input_focus_border; background: $input_focus_bg; }
QComboBox {
    background: $input_focus_bg; color: $ink; border: 1px solid $border_strong; border-radius: 6px;
    padding: 6px 10px; min-height: 20px; min-width: 164px; font-size: 13px;
}
QComboBox:hover { border-color: $combo_hover_border; }
QComboBox:focus { border-color: $input_focus_border; }
QComboBox::drop-down { border: none; width: 28px; }
QComboBox::down-arrow { image: none; border-left: 4px solid transparent; border-right: 4px solid transparent; border-top: 5px solid $combo_arrow; margin-right: 10px; }
QComboBox QAbstractItemView {
    background: $surface; color: $ink; border: 1px solid $border; border-radius: 4px;
    selection-background-color: $combo_select_bg; selection-color: $combo_select_fg; padding: 4px; outline: 0;
}
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 9px; margin: 2px; }
QScrollBar::handle:vertical { background: $scrollbar; border-radius: 4px; min-height: 32px; }
QScrollBar::handle:vertical:hover { background: $scrollbar_hover; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QToolTip { background: $tooltip_bg; color: $tooltip_fg; border: none; padding: 5px 8px; font-size: 12px; }
QMenu { background: $surface; color: $ink; border: 1px solid $border; border-radius: 6px; padding: 5px; }
QMenu::item { padding: 7px 22px 7px 12px; border-radius: 4px; font-size: 13px; }
QMenu::item:selected { background: $menu_select_bg; color: $menu_select_fg; }
QMenu::separator { height: 1px; background: $border; margin: 5px 8px; }
QPushButton#linkButton { background: transparent; border: none; color: $link; font-size: 11px; font-weight: 600; padding: 2px; text-align: left; }
QPushButton#linkButton:hover { color: $link_hover; }
"""
    )


def stylesheet() -> str:
    values = dict(COLORS)
    values["font_family"] = (
        '"Segoe UI", "Microsoft YaHei UI", "Microsoft YaHei", sans-serif'
        if current_language() == "en"
        else '"Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif'
    )
    return _template().substitute(values)


def color(name: str) -> QColor:
    return QColor(COLORS[name])
