"""Optional floating, never-focus-stealing status capsule (off by default).

The capsule is always dark and neutral; a subtle warm accent appears only on
its listening state, matching the main voice bar.
"""

from __future__ import annotations

import ctypes
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QCursor,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import QWidget

from ..i18n import tr
from . import theme

GWL_EXSTYLE = -20
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080


class Hud(QWidget):
    WIDTH = 460
    HEIGHT = 82

    def __init__(self, controller, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        flags = (
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self._mode = "hidden"
        self._enabled = False
        self._phase = 0.0
        self._started = time.monotonic()
        self._payload: dict = {}
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._expire)
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        try:
            hwnd = int(self.winId())
            user32 = ctypes.windll.user32
            get = user32.GetWindowLongPtrW
            setl = user32.SetWindowLongPtrW
            get.restype = ctypes.c_longlong
            setl.restype = ctypes.c_longlong
            get.argtypes = [ctypes.c_void_p, ctypes.c_int]
            setl.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_longlong]
            ex_style = get(hwnd, GWL_EXSTYLE) or 0
            setl(hwnd, GWL_EXSTYLE, ex_style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)
        except Exception:
            pass

    def _tick(self) -> None:
        if not self.isVisible():
            return
        self._phase += 0.11
        self.update()

    def _place(self) -> None:
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        geo = screen.availableGeometry()
        x = geo.x() + (geo.width() - self.width()) // 2
        y = geo.y() + geo.height() - self.height() - 34
        self.move(x, y)

    def _present(self) -> None:
        if not self._enabled:
            return
        self._place()
        if not self.isVisible():
            self.show()
        self.update()

    def set_enabled(self, enabled: bool) -> None:
        """Master switch for all floating prompts. Off by default."""
        self._enabled = bool(enabled)
        if not self._enabled:
            self.hide_hud()

    def on_state_changed(self, state: str) -> None:
        if not self._enabled:
            return
        if state == "listening":
            self._hide_timer.stop()
            if self._mode != "listening":
                self._started = time.monotonic()
            self._mode = "listening"
            self._present()
        elif state == "recognizing":
            self._hide_timer.stop()
            if self._mode not in ("listening", "recognizing"):
                self._started = time.monotonic()
            self._mode = "recognizing"
            self._present()
        elif state in ("ready", "paused", "loading", "error", "unloaded", "stopped"):
            if self._mode in ("listening", "recognizing"):
                self.hide_hud()

    def show_result(self, payload: dict) -> None:
        if not self._enabled:
            return
        self._payload = dict(payload)
        self._mode = "result"
        self._started = time.monotonic()
        self._hide_timer.start(2600)
        self._present()

    def _expire(self) -> None:
        if self._mode == "result":
            self.hide_hud()

    def hide_hud(self) -> None:
        self._hide_timer.stop()
        self._mode = "hidden"
        self.hide()

    # ---------- painting ----------
    def paintEvent(self, event) -> None:
        if self._mode == "hidden":
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        w, h = self.width(), self.height()
        card = QRectF(6, 6, w - 12, h - 12)

        # soft neutral drop shadow layers
        for i, alpha in enumerate((12, 20, 28)):
            shadow = QColor(0, 0, 0, alpha)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(shadow)
            g = 3 + i * 2.5
            p.drawRoundedRect(card.adjusted(-g, -g + 3, g, g + 3), 14 + g, 14 + g)

        if self._mode == "listening":
            p.setBrush(QColor(theme.COLORS["hud_bg"]))
            border = QColor(theme.COLORS["hud_accent"])
        else:
            p.setBrush(QColor(theme.COLORS["hud_bg"]))
            border = QColor(theme.COLORS["hud_border"])
        p.setPen(QPen(border, 1.0))
        p.drawRoundedRect(card, 14, 14)

        if self._mode == "listening":
            self._paint_listening(p, card)
        elif self._mode == "recognizing":
            self._paint_recognizing(p, card)
        else:
            self._paint_result(p, card)
        p.end()

    def _left_circle(self, p: QPainter, color: QColor, center_y: float = 41.0) -> QPointF:
        center = QPointF(38, center_y)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawEllipse(center, 15, 15)
        return center

    def _paint_listening(self, p: QPainter, card: QRectF) -> None:
        center = QPointF(38, 41)
        pulse = (math.sin(self._phase) + 1) / 2
        accent = QColor(theme.COLORS["hud_accent"])
        fg = QColor(theme.COLORS["hud_fg"])
        key = accent
        ring = accent
        ring.setAlpha(int(40 + 70 * (1 - pulse)))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(ring, 1.8))
        p.drawEllipse(center, 15 + pulse * 4, 15 + pulse * 4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(key)
        p.drawEllipse(center, 15, 15)
        p.setBrush(QColor(theme.COLORS["hud_fg"]))
        p.drawEllipse(center, 4.5, 4.5)

        title_font = theme.ui_font(11, 600)
        p.setFont(title_font)
        p.setPen(fg)
        p.drawText(QRectF(62, 15, 260, 24), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, tr("hud.listening"))
        elapsed = max(0.0, time.monotonic() - self._started)
        small = theme.ui_font(9)
        p.setFont(small)
        p.setPen(QColor(theme.COLORS["hud_muted"]))
        p.drawText(QRectF(card.right() - 90, 15, 68, 24), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{elapsed:0.1f}s")

        level = max(0.0, min(1.0, float(getattr(self.controller, "level", 0.0) or 0.0)))
        n = 32
        left = 62.0
        right = card.right() - 22.0
        gap = 3.0
        bar_w = 3.0
        total = n * bar_w + (n - 1) * gap
        if total > right - left:
            gap = max(1.5, (right - left - n * bar_w) / max(1, n - 1))
            total = n * bar_w + (n - 1) * gap
        start_x = left + (right - left - total) / 2.0
        base_y = 55.0
        center_i = (n - 1) / 2.0
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(n):
            norm = 1.0 - abs(i - center_i) / max(1.0, center_i)
            envelope = 0.22 + 0.78 * math.sin(norm * math.pi / 2.0)
            shape = 0.45 + 0.55 * abs(math.sin(self._phase * 0.8 + i * 0.55))
            bar_h = 2.0 + level * envelope * shape * 17.0
            color = accent if i % 7 in (0, 1, 2) else QColor(theme.COLORS["hud_fg"])
            color.setAlpha(215)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(start_x + i * (bar_w + gap), base_y - bar_h, bar_w, bar_h), 1.5, 1.5)

    def _paint_recognizing(self, p: QPainter, card: QRectF) -> None:
        center = QPointF(38, 41)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.COLORS["hud_border"]))
        p.drawEllipse(center, 15, 15)
        rect = QRectF(center.x() - 9, center.y() - 9, 18, 18)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(theme.COLORS["hud_fg"]), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        start = -int(math.degrees(self._phase * 2.0) * 16) % (360 * 16)
        p.drawArc(rect, start, 100 * 16)

        title_font = theme.ui_font(11, 600)
        p.setFont(title_font)
        p.setPen(QColor(theme.COLORS["hud_fg"]))
        dots = "·" * (int(self._phase * 1.4) % 3 + 1)
        p.drawText(QRectF(62, 18, 300, 24), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, tr("hud.recognizing") + dots)
        small = theme.ui_font(9)
        p.setFont(small)
        p.setPen(QColor(theme.COLORS["hud_dim"]))
        p.drawText(QRectF(62, 42, card.width() - 90, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, tr("hud.local"))

    def _paint_result(self, p: QPainter, card: QRectF) -> None:
        payload = self._payload
        ok = bool(payload.get("ok"))
        if not ok:
            center = self._left_circle(p, QColor(theme.COLORS["hud_muted"]))
            pm = theme.icon_pixmap("x", theme.COLORS["hud_bg"], 18, 2.0)
            p.drawPixmap(int(center.x() - 9), int(center.y() - 9), 18, 18, pm)
            title_font = theme.ui_font(11, 600)
            p.setFont(title_font)
            p.setPen(QColor(theme.COLORS["hud_fg"]))
            p.drawText(QRectF(62, 21, card.width() - 88, 24), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, tr("hud.no_speech"))
            return

        delivered = bool(payload.get("delivered"))
        center = self._left_circle(p, QColor(theme.COLORS["hud_fg"]) if delivered else QColor(theme.COLORS["hud_muted"]))
        pm = theme.icon_pixmap("check" if delivered else "info", theme.COLORS["hud_bg"], 18, 2.0)
        p.drawPixmap(int(center.x() - 9), int(center.y() - 9), 18, 18, pm)

        text = str(payload.get("text") or "")
        title_font = theme.ui_font(11, 600)
        p.setFont(title_font)
        p.setPen(QColor(theme.COLORS["hud_fg"]))
        metrics = QFontMetrics(title_font)
        preview = metrics.elidedText(text, Qt.TextElideMode.ElideRight, int(card.width() - 92))
        p.drawText(QRectF(62, 15, card.width() - 86, 24), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, preview)

        meta_font = theme.ui_font(9)
        p.setFont(meta_font)
        p.setPen(QColor(theme.COLORS["hud_muted"]) if delivered else QColor(theme.COLORS["hud_dim"]))
        elapsed = float(payload.get("elapsed") or 0.0)
        duration = float(payload.get("duration") or 0.0)
        chars = len(text)
        if delivered:
            meta = tr("hud.typed", chars=chars, elapsed=elapsed, duration=duration)
        else:
            meta = tr("hud.not_delivered", chars=chars, elapsed=elapsed)
        p.drawText(QRectF(62, 40, card.width() - 86, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, meta)
