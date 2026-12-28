"""Visual language for YuLuo: a quiet black, white and grey tool.

There is no warm or coloured accent anywhere.  The hold-to-talk bar rests as a
soft grey key and sinks into near-black while listening, like a pressed button.
"""

from __future__ import annotations

from functools import lru_cache
from string import Template

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

COLORS = {
    "bg": "#F3F3F3",
    "surface": "#FFFFFF",
    "surface_soft": "#F8F8F8",
    # Legacy semantic names are kept as neutral aliases for older callers.
    "pine": "#1D1D1D",
    "pine_light": "#2B2B2B",
    "primary": "#1A1A1A",
    "primary_hover": "#303030",
    "primary_pressed": "#000000",
    "primary_soft": "#ECECEC",
    "lime": "#FFFFFF",
    "ink": "#181818",
    "muted": "#666666",
    "faint": "#868686",
    "border": "#DCDCDC",
    "border_strong": "#C6C6C6",
    "danger": "#1A1A1A",
    "danger_soft": "#F0F0F0",
    "success": "#1A1A1A",
    # Strictly neutral surfaces.  The voice key is grey at rest and near-black
    # only while the user is actually holding it down to speak.
    "voice_idle": "#D9D9D9",
    "voice_idle_hover": "#CFCFCF",
    "voice_idle_border": "#C2C2C2",
    "voice_idle_ink": "#262626",
    "voice_idle_muted": "#555555",
    "voice_idle_hint": "#444444",
    "voice_pressed": "#171717",
    "voice_pressed_border": "#0B0B0B",
    "sidebar_text": "#3F3F3F",
    "sidebar_muted": "#757575",
    "sidebar_active": "#1D1D1D",
    "sidebar_hover": "#EDEDED",
    "sidebar_line": "#E2E2E2",
    "track_off": "#CECECE",
    "dark_surface": "#1C1C1C",
}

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
    "spark": '<path d="m12 3 2 6 6 2-6 2-2 6-2-6-6-2 6-2 2-6Z"/>',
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


@lru_cache(maxsize=256)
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


@lru_cache(maxsize=8)
def logo_pixmap(size: int = 64, dpr: float = 2.0) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(LOGO_SVG.encode("utf-8")))
    pixmap = QPixmap(QSize(int(size * dpr), int(size * dpr)))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


def brand_icon() -> QIcon:
    result = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        result.addPixmap(logo_pixmap(size, 1.0))
    return result


def ui_font(size: int = 10, weight: int = 400) -> QFont:
    font = QFont("Microsoft YaHei UI", size)
    if font.family() != "Microsoft YaHei UI":
        font.setFamily("Segoe UI")
    if 100 <= weight <= 900:
        font.setWeight(QFont.Weight(weight))
    return font


def _template() -> Template:
    return Template(
        """
* { outline: 0; }
QWidget {
    color: $ink;
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif;
    font-size: 13px;
}
QWidget#root, QMainWindow { background: $bg; }
QFrame#sidebar { background: #FFFFFF; border: none; border-right: 1px solid $sidebar_line; }
QLabel#brandTitle { color: #111111; font-size: 20px; font-weight: 700; letter-spacing: 2px; }
QLabel#brandSub { color: #777777; font-size: 9px; letter-spacing: 1px; }
QLabel#sideSection { color: $sidebar_muted; font-size: 10px; font-weight: 600; letter-spacing: 1px; }
QLabel#sideFooter { color: $sidebar_muted; font-size: 11px; }
QLabel#sideFooterStrong { color: #333333; font-size: 11px; font-weight: 600; }
QFrame#sidebarLine { background: $sidebar_line; border: none; }
QPushButton#navButton {
    background: transparent; color: $sidebar_text; border: none; border-radius: 6px;
    text-align: left; padding: 8px 12px; font-size: 13px; font-weight: 500;
}
QPushButton#navButton:hover { background: $sidebar_hover; color: #111111; }
QPushButton#navButton:checked { background: $sidebar_active; color: #FFFFFF; font-weight: 600; }
QFrame#statusPill { background: #FFFFFF; border: 1px solid $border; border-radius: 14px; }
QFrame#statusPill[pressed="true"] { background: $voice_pressed; border: 1px solid $voice_pressed; }
QLabel#statusPillText { color: #3A3A3A; font-size: 12px; font-weight: 500; }
QLabel#statusPillText[pressed="true"] { color: #FFFFFF; font-weight: 600; }
QLabel#pageTitle { color: #111111; font-size: 21px; font-weight: 700; }
QLabel#pageSubtitle { color: $muted; font-size: 12px; }
QLabel#aboutName { color: #111111; font-size: 22px; font-weight: 700; }
QLabel#aboutTagline { color: #4A4A4A; font-size: 12px; font-weight: 600; }
QLabel#featureLabel { color: #222222; font-size: 12px; font-weight: 600; }
QLabel#creditName { color: #1A1A1A; font-size: 13px; font-weight: 600; }
QFrame#card { background: $surface; border: 1px solid $border; border-radius: 10px; }
QFrame#softCard { background: $surface_soft; border: 1px solid $border; border-radius: 8px; }
QFrame#historyItem { background: $surface; border: 1px solid $border; border-radius: 8px; }
QFrame#historyItem:hover { border-color: #B8B8B8; }
QFrame#historyItem[latest="true"] { border-color: #AEAEAE; }
QLabel#cardEyebrow { color: $muted; font-size: 11px; font-weight: 600; letter-spacing: 0.5px; }
QLabel#cardTitle { color: $ink; font-size: 14px; font-weight: 700; }
QLabel#cardHeading { color: $ink; font-size: 16px; font-weight: 700; }
QLabel#muted { color: $muted; font-size: 12px; }
QLabel#faint { color: $faint; font-size: 11px; }
QFrame#guidePanel { background: #FAFAFA; border: 1px solid #ECECEC; border-radius: 8px; }
QLabel#guideLabel { color: #767676; font-size: 12px; font-weight: 600; }
QLabel#guideText { color: #262626; font-size: 12px; }
QLabel#resultText { color: #181818; font-size: 13px; font-weight: 500; }
QLabel#audioOnlyText { color: #555555; font-size: 13px; font-weight: 500; }
QLabel#bigResultText { color: #181818; font-size: 13px; font-weight: 500; }
QLabel#historyTime { color: #1F1F1F; font-size: 12px; font-weight: 700; }
QLabel#historyDate { color: $faint; font-size: 10px; }
QLabel#latestChip { background: $primary; color: #FFFFFF; font-size: 10px; font-weight: 600; padding: 2px 6px; border-radius: 3px; }
QLabel#notDelivered { color: $muted; font-size: 11px; }
QLabel#emptyState { color: $muted; font-size: 13px; padding: 28px 16px; }
QLabel#chip {
    background: #EFEFEF; color: #444444; font-size: 11px; font-weight: 500;
    padding: 3px 8px; border-radius: 4px;
}
QLabel#neutralChip {
    background: #EAEAEA; color: #4A4A4A; font-size: 11px; font-weight: 500;
    padding: 3px 8px; border-radius: 4px;
}
QLabel#errorTitle { color: #181818; font-size: 13px; font-weight: 700; }
QLabel#errorBody { color: #4A4A4A; font-size: 12px; }
QFrame#errorBanner { background: #FAFAFA; border: 1px solid #BDBDBD; border-radius: 8px; }
QPushButton#primaryButton {
    background: $primary; color: #FFFFFF; border: none; border-radius: 6px;
    padding: 7px 14px; font-size: 12px; font-weight: 600;
}
QPushButton#primaryButton:hover { background: $primary_hover; }
QPushButton#primaryButton:pressed { background: $primary_pressed; }
QPushButton#primaryButton:disabled { background: #C9C9C9; color: #F5F5F5; }
QPushButton#secondaryButton {
    background: #FFFFFF; color: #222222; border: 1px solid $border_strong; border-radius: 6px;
    padding: 6px 12px; font-size: 12px; font-weight: 500;
}
QPushButton#secondaryButton:hover { background: #F2F2F2; border-color: #A6A6A6; }
QPushButton#secondaryButton:pressed { background: #E6E6E6; }
QPushButton#secondaryButton:disabled { color: #A0A0A0; background: #F7F7F7; }
QPushButton#ghostButton {
    background: transparent; color: #333333; border: none; border-radius: 5px;
    padding: 4px 7px; font-size: 12px; font-weight: 500;
}
QPushButton#ghostButton:hover { background: #EAEAEA; color: #111111; }
QPushButton#ghostButton:pressed { background: #DEDEDE; }
QPushButton#ghostButton:disabled { color: #A8A8A8; }
QPushButton#ghostButton[playing="true"] { background: $primary; color: #FFFFFF; font-weight: 600; }
QPushButton#ghostButton[playing="true"]:hover { background: $primary_hover; color: #FFFFFF; }
QPushButton#ghostButton[playing="true"]:pressed { background: $primary_pressed; }
QPushButton#dangerGhost {
    background: transparent; color: #333333; border: none; border-radius: 5px;
    padding: 4px 7px; font-size: 12px; font-weight: 500;
}
QPushButton#dangerGhost:hover { background: #EAEAEA; }
QPushButton#chipButton {
    background: #FFFFFF; color: #333333; border: 1px solid $border_strong; border-radius: 6px;
    padding: 5px 12px; font-size: 12px; font-weight: 500;
}
QPushButton#chipButton:hover { background: #F2F2F2; border-color: #A8A8A8; }
QPushButton#chipButton:checked { background: $primary; border-color: $primary; color: #FFFFFF; font-weight: 600; }
QPushButton#chipButton:disabled { color: #9E9E9E; background: #F5F5F5; }
QPushButton#addTriggerButton {
    background: #FFFFFF; color: #333333; border: 1px solid $border_strong; border-radius: 6px;
    padding: 0; font-size: 18px; font-weight: 400;
}
QPushButton#addTriggerButton:hover { background: #F2F2F2; border-color: #A8A8A8; }
QPushButton#addTriggerButton:checked { background: $primary; border-color: $primary; color: #FFFFFF; }
QLabel#triggerLabel { color: #333333; font-size: 12px; font-weight: 500; }
QLabel#triggerHint { color: $muted; font-size: 11px; padding-left: 2px; }
QPlainTextEdit, QTextEdit, QLineEdit {
    background: #FCFCFC; color: $ink; border: 1px solid #CFCFCF; border-radius: 6px;
    padding: 8px 10px; selection-background-color: #D5D5D5; selection-color: #111111;
    font-size: 13px;
}
QPlainTextEdit:focus, QLineEdit:focus { border: 1px solid #1A1A1A; background: #FFFFFF; }
QComboBox {
    background: #FFFFFF; color: $ink; border: 1px solid $border_strong; border-radius: 6px;
    padding: 6px 10px; min-height: 20px; min-width: 164px; font-size: 13px;
}
QComboBox:hover { border-color: #9C9C9C; }
QComboBox:focus { border-color: #1A1A1A; }
QComboBox::drop-down { border: none; width: 28px; }
QComboBox::down-arrow { image: none; border-left: 4px solid transparent; border-right: 4px solid transparent; border-top: 5px solid #555555; margin-right: 10px; }
QComboBox QAbstractItemView {
    background: #FFFFFF; color: $ink; border: 1px solid $border; border-radius: 4px;
    selection-background-color: #E8E8E8; selection-color: #111111; padding: 4px; outline: 0;
}
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical { background: transparent; width: 9px; margin: 2px; }
QScrollBar::handle:vertical { background: #C3C3C3; border-radius: 4px; min-height: 32px; }
QScrollBar::handle:vertical:hover { background: #9E9E9E; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QToolTip { background: #1E1E1E; color: #FAFAFA; border: none; padding: 5px 8px; font-size: 12px; }
QMenu { background: #FFFFFF; color: $ink; border: 1px solid $border; border-radius: 6px; padding: 5px; }
QMenu::item { padding: 7px 22px 7px 12px; border-radius: 4px; font-size: 13px; }
QMenu::item:selected { background: #E9E9E9; color: #111111; }
QMenu::separator { height: 1px; background: $border; margin: 5px 8px; }
QPushButton#linkButton { background: transparent; border: none; color: #333333; font-size: 11px; font-weight: 600; padding: 2px; text-align: left; }
QPushButton#linkButton:hover { color: #000000; }
"""
    )


def stylesheet() -> str:
    return _template().substitute(COLORS)


def color(name: str) -> QColor:
    return QColor(COLORS[name])
