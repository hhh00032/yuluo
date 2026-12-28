"""Quiet monochrome controls: navigation, the horizontal voice bar, switches and history rows."""

from __future__ import annotations

import math
import time

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QLineF,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..i18n import tr
from ..recordings import format_duration
from . import theme


class NavButton(QPushButton):
    def __init__(self, text: str, icon_name: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._icon_name = icon_name
        self.setObjectName("navButton")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(36)
        self.setIconSize(QSize(17, 17))
        self._refresh_icon(False)
        self.toggled.connect(self._refresh_icon)

    def _refresh_icon(self, checked: bool) -> None:
        color = theme.COLORS["sidebar_active_fg"] if checked else theme.COLORS["sidebar_text"]
        self.setIcon(theme.icon(self._icon_name, color, 17))

    def refresh_theme(self) -> None:
        self._refresh_icon(self.isChecked())


class TriggerChip(QPushButton):
    """A wake-key chip with a quiet, delayed remove badge in its corner.

    The badge is painted inside the chip's own extra side air rather than added
    as another layout item, so the label stays clear and nothing moves on hover.
    It only appears after the pointer has rested on a custom key for a moment,
    and clicking it removes that key instead of switching to it.
    """

    remove_requested = Signal()
    HOVER_DELAY_MS = 550
    BADGE_SIZE = 15.0
    BADGE_RADIUS = 6.75
    BADGE_CLEARANCE = 16

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._remove_enabled = True
        self._remove_visible = False
        self._remove_pressed = False
        self._hovered = False
        self.setMouseTracking(True)
        self._hover_timer = QTimer(self)
        self._hover_timer.setSingleShot(True)
        self._hover_timer.setInterval(self.HOVER_DELAY_MS)
        self._hover_timer.timeout.connect(self._reveal_remove)
        self.setAccessibleDescription(tr("widget.trigger.remove_hint"))

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        return QSize(hint.width() + self.BADGE_CLEARANCE, hint.height())

    def remove_visible(self) -> bool:
        return self._remove_visible

    def set_remove_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled == self._remove_enabled:
            return
        self._remove_enabled = enabled
        if not enabled:
            self._hide_remove()

    def _hide_remove(self) -> None:
        self._hover_timer.stop()
        self._remove_pressed = False
        if self._remove_visible:
            self._remove_visible = False
            self.update()

    def _badge_rect(self) -> QRectF:
        size = self.BADGE_SIZE
        return QRectF(self.width() - size - 0.5, self.height() - size - 0.5, size, size)

    def _on_remove_badge(self, pos: QPointF) -> bool:
        return self._remove_visible and self._remove_enabled and self._badge_rect().contains(pos)

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self._hovered = True
        if self._remove_enabled and self.isEnabled() and not self._remove_visible:
            self._hover_timer.start()

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._hide_remove()
        super().leaveEvent(event)

    def _reveal_remove(self) -> None:
        if self._hovered and self._remove_enabled and self.isEnabled():
            self._remove_visible = True
            self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._on_remove_badge(event.position()):
            self._remove_pressed = True
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._remove_pressed:
            remove_clicked = event.button() == Qt.MouseButton.LeftButton and self._on_remove_badge(event.position())
            self._remove_pressed = False
            self._hover_timer.stop()
            self._remove_visible = False
            self._hovered = False
            self.update()
            event.accept()
            if remove_clicked:
                self.remove_requested.emit()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Delete and self._remove_enabled:
            self.remove_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if not self._remove_visible:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self._badge_rect()
        center = rect.center()
        radius = self.BADGE_RADIUS
        circle = QRectF(center.x() - radius, center.y() - radius, radius * 2, radius * 2)
        active = self.isChecked()
        if active:
            fill = QColor(theme.COLORS["border_hover"] if self._remove_pressed else theme.COLORS["on_primary"])
            mark = QColor(theme.COLORS["primary"])
        else:
            fill = QColor(theme.COLORS["primary_hover"] if self._remove_pressed else theme.COLORS["primary"])
            mark = QColor(theme.COLORS["on_primary"])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill)
        painter.drawEllipse(circle)
        pen = QPen(mark, 1.3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        d = 2.4
        painter.drawLine(QLineF(center.x() - d, center.y() - d, center.x() + d, center.y() + d))
        painter.drawLine(QLineF(center.x() + d, center.y() - d, center.x() - d, center.y() + d))
        painter.end()


class ToggleSwitch(QAbstractButton):
    """A small animated monochrome pill switch."""

    def __init__(self, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self._offset = 1.0 if checked else 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(44, 24)
        self._anim = QPropertyAnimation(self, b"offset", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate)

    def _get_offset(self) -> float:
        return self._offset

    def _set_offset(self, value: float) -> None:
        self._offset = float(value)
        self.update()

    offset = Property(float, _get_offset, _set_offset)

    def _animate(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._offset)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def sizeHint(self) -> QSize:
        return QSize(44, 24)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(1, 2, self.width() - 2, self.height() - 4)
        radius = rect.height() / 2
        off = QColor(theme.COLORS["track_off"])
        on = QColor(theme.COLORS["primary"])
        if not self.isEnabled():
            off = QColor(theme.COLORS["track_disabled"])
            on = QColor(theme.COLORS["primary_disabled_bg"])
        t = max(0.0, min(1.0, self._offset))
        track = QColor(
            int(off.red() + (on.red() - off.red()) * t),
            int(off.green() + (on.green() - off.green()) * t),
            int(off.blue() + (on.blue() - off.blue()) * t),
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(rect, radius, radius)
        knob_r = radius - 3.0
        x = rect.left() + radius + (rect.width() - 2 * radius) * t
        cy = rect.center().y()
        painter.setBrush(QColor(0, 0, 0, 28))
        painter.drawEllipse(QRectF(x - knob_r, cy - knob_r + 1.0, knob_r * 2, knob_r * 2))
        painter.setBrush(QColor(theme.COLORS["knob"]))
        painter.drawEllipse(QRectF(x - knob_r, cy - knob_r, knob_r * 2, knob_r * 2))
        if self.hasFocus():
            painter.setPen(QPen(QColor(theme.COLORS["focus_border"]), 1.1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect.adjusted(-0.5, -0.5, 0.5, 0.5), radius, radius)
        painter.end()


class VoiceBar(QWidget):
    """Slim hold-to-talk bar: neutral at rest, warm amber only while listening."""

    hold_started = Signal()
    hold_ended = Signal()
    hold_cancelled = Signal()

    HEIGHT = 38

    _STATES = ("ready", "listening", "recognizing", "loading", "error", "paused", "unloaded", "stopped")

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = "loading"
        self._hover = False
        self._pressing = False
        self._phase = 0.0
        self._level = 0.0
        self._trigger_label = tr("trigger.default")
        self.setObjectName("voiceBar")
        self.setFixedHeight(self.HEIGHT)
        self.setMinimumWidth(320)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(tr(f"voicebar.label.{self._state}"))
        self.setToolTip(self._hint())
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    @property
    def state(self) -> str:
        return self._state

    def set_state(self, state: str) -> None:
        state = state if state in self._STATES else "unloaded"
        self.setAccessibleName(tr(f"voicebar.label.{state}"))
        if state == self._state:
            return
        self._state = state
        interactive = state in ("ready", "listening")
        self.setCursor(
            Qt.CursorShape.PointingHandCursor if (interactive or state == "paused") else Qt.CursorShape.ArrowCursor
        )
        self.setToolTip(self._tooltip())
        self.update()

    def set_trigger_label(self, label: str) -> None:
        self._trigger_label = str(label or tr("trigger.default"))
        self.setToolTip(self._tooltip())
        self.update()

    def retranslate(self) -> None:
        self.setAccessibleName(tr(f"voicebar.label.{self._state}"))
        self.setToolTip(self._tooltip())
        self.update()

    def set_level(self, level: float) -> None:
        try:
            self._level = max(0.0, min(1.0, float(level or 0.0)))
        except (TypeError, ValueError):
            self._level = 0.0

    def pressed_active(self) -> bool:
        """True only while the voice key is visibly pressed down (listening)."""
        return self._state == "listening"

    def _hint(self) -> str:
        state = "unloaded" if self._state in ("stopped", "unloaded") else self._state
        if state == "ready":
            return tr("voicebar.hint.ready", trigger=self._trigger_label)
        return tr(f"voicebar.hint.{state}")

    def _tooltip(self) -> str:
        if self._state == "ready":
            return tr("voicebar.tooltip.ready")
        return self._hint()

    def _tick(self) -> None:
        if self._state in ("listening", "recognizing", "loading"):
            self._phase = (self._phase + 0.18) % (math.pi * 2)
            self.update()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._state == "ready":
            self._pressing = True
            self.hold_started.emit()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._pressing:
            self._pressing = False
            self.hold_ended.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def enterEvent(self, event) -> None:
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat() and self._state == "ready":
            self._pressing = True
            self.hold_started.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat() and self._pressing:
            self._pressing = False
            self.hold_ended.emit()
            event.accept()
            return
        super().keyReleaseEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        w, h = float(self.width()), float(self.height())
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        state = self._state

        pressed = state == "listening"
        if pressed:
            bg = QColor(theme.COLORS["voice_listening_bg"])
            border = QColor(theme.COLORS["voice_listening_border"] if not self._hover else theme.COLORS["voice_listening_hover_border"])
            fg = QColor(theme.COLORS["voice_listening_ink"])
            subtle = QColor(theme.COLORS["voice_listening_subtle"])
            wave = QColor(theme.COLORS["voice_listening_wave"])
        else:
            hovered = self._hover and state == "ready"
            bg = QColor(theme.COLORS["voice_idle_hover"] if hovered else theme.COLORS["voice_idle"])
            border = QColor(theme.COLORS["voice_idle_hover_border"] if hovered else theme.COLORS["voice_idle_border"])
            muted_state = state in ("paused", "unloaded", "stopped")
            fg = QColor(theme.COLORS["voice_idle_muted"] if muted_state else theme.COLORS["voice_idle_ink"])
            subtle = QColor(theme.COLORS["voice_idle_muted"] if muted_state else theme.COLORS["voice_idle_hint"])
            active_busy = state in ("ready", "recognizing", "loading")
            wave = QColor(theme.COLORS["voice_idle_wave_active"] if active_busy else theme.COLORS["voice_idle_wave"])

        painter.setPen(QPen(border, 1.0))
        painter.setBrush(bg)
        painter.drawRoundedRect(rect, 7.0, 7.0)
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(theme.COLORS["voice_listening_hover_border"] if pressed else theme.COLORS["voice_key_border"]), 1.0))
            painter.drawRoundedRect(rect.adjusted(1.5, 1.5, -1.5, -1.5), 6.0, 6.0)

        cy = h / 2.0
        # Leading icon / activity spinner.
        if state in ("recognizing", "loading"):
            spinner = QRectF(15.0, cy - 7.5, 15.0, 15.0)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(fg, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            start = -int(math.degrees(self._phase * 2.0) * 16) % (360 * 16)
            painter.drawArc(spinner, start, 100 * 16)
        else:
            icon_name = "pause" if state == "paused" else ("info" if state in ("error", "unloaded", "stopped") else "mic")
            pm = theme.icon_pixmap(icon_name, fg.name(), 16, 2.0)
            painter.drawPixmap(14, int(cy - 8), 16, 16, pm)

        font = theme.ui_font(10, 600)
        painter.setFont(font)
        painter.setPen(fg)
        title = tr(f"voicebar.label.{state}")
        title_w = float(QFontMetrics(font).horizontalAdvance(title)) + 4.0
        title_rect = QRectF(38.0, 0.0, title_w, h)
        painter.drawText(title_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title)

        # Right-aligned hint.
        hint = self._hint()
        small = theme.ui_font(9)
        painter.setFont(small)
        painter.setPen(subtle)
        metrics = QFontMetrics(small)
        hint_w = float(metrics.horizontalAdvance(hint)) + 2.0
        hint_left = w - 14.0 - hint_w
        painter.drawText(QRectF(hint_left, 0.0, hint_w, h), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, hint)

        # Long, quiet waveform rail between the label and the hint.
        wave_left = max(164.0, 38.0 + title_w + 12.0)
        wave_right = hint_left - 16.0
        if wave_right - wave_left > 36.0:
            self._paint_wave(painter, wave_left, wave_right, cy, state, wave)
        painter.end()

    def _paint_wave(self, p: QPainter, left: float, right: float, cy: float, state: str, color: QColor) -> None:
        span = right - left
        step = 5.0
        n = max(7, int(span / step))
        bar_w = 2.0
        p.setPen(Qt.PenStyle.NoPen)
        max_half = 9.5
        for i in range(n):
            t = i / max(1, n - 1)
            edge = math.sin(math.pi * t) ** 0.55
            x = left + t * span
            half = 0.9
            if state == "listening":
                shape = 0.24 + 0.76 * abs(math.sin(self._phase * 1.55 + i * 0.53)) * abs(math.cos(self._phase * 0.7 + i * 0.21))
                half = 1.2 + edge * (2.2 + 7.3 * self._level) * shape + edge * 1.2
                c = QColor(color)
                c.setAlpha(int(180 + 70 * shape))
            elif state == "recognizing":
                sweep = 0.5 + 0.5 * math.sin(self._phase * 2.1 - t * 10.0)
                half = 1.0 + edge * 3.4 * sweep
                c = QColor(color)
                c.setAlpha(int(120 + 100 * sweep))
            elif state == "loading":
                sweep = 0.5 + 0.5 * math.sin(self._phase * 1.3 - t * 7.0)
                half = 1.0 + edge * 2.4 * sweep
                c = QColor(color)
                c.setAlpha(int(110 + 80 * sweep))
            elif state == "ready":
                # A calm, static voice-print line: present, but not shouting.
                shape = 0.35 + 0.65 * abs(math.sin(t * math.pi * 3.0))
                half = 1.1 + edge * 3.8 * shape
                c = QColor(color)
                c.setAlpha(int(170 + 50 * shape))
            else:
                half = 1.0 + edge * 0.8
                c = QColor(color)
                c.setAlpha(120)
            half = min(max_half, half)
            p.setBrush(c)
            p.drawRoundedRect(QRectF(x - bar_w / 2.0, cy - half, bar_w, half * 2.0), 1.0, 1.0)


# Backwards-compatible name for callers that imported the old hero control.
RecordButton = VoiceBar


class LiveWave(QWidget):
    """Smooth symmetric bars driven by the microphone level (0..1)."""

    def __init__(self, color: str = "#555555", count: int = 25, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor(color)
        self._count = count
        self._values = [0.0] * count
        self._phase = 0.0
        self.setMinimumWidth(count * 6)
        self.setFixedHeight(46)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_color(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def set_level(self, level: float) -> None:
        level = max(0.0, min(1.0, float(level or 0.0)))
        self._phase += 0.28
        center = (self._count - 1) / 2.0
        for i in range(self._count):
            norm = 1.0 - abs(i - center) / max(1.0, center)
            envelope = 0.28 + 0.72 * math.sin(norm * math.pi / 2.0)
            shape = 0.55 + 0.45 * abs(math.sin(self._phase * 0.9 + i * 0.62))
            target = min(1.0, level * envelope * shape * 1.45)
            prev = self._values[i]
            self._values[i] = target if target > prev else prev * 0.78 + target * 0.22
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        w = self.width()
        n = self._count
        gap = 3.0
        bar_w = 3.2
        total = n * bar_w + (n - 1) * gap
        start_x = (w - total) / 2.0
        cy = self.height() / 2.0
        max_half = self.height() / 2.0 - 2
        for i, value in enumerate(self._values):
            half = 2.0 + value * (max_half - 2.0)
            color = QColor(self._color)
            color.setAlpha(210)
            painter.setBrush(color)
            x = start_x + i * (bar_w + gap)
            painter.drawRoundedRect(QRectF(x, cy - half, bar_w, half * 2), bar_w / 2, bar_w / 2)
        painter.end()


class Toast(QLabel):
    """Transient message floating at the bottom of the main window."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(True)
        self.setMaximumWidth(620)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(180)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)
        self.hide()

    def show_message(self, message: str, kind: str = "info", duration_ms: int = 3200) -> None:
        if not message:
            return
        palette = {
            "info": (theme.COLORS["toast_bg"], theme.COLORS["toast_fg"], theme.COLORS["toast_border"]),
            "success": (theme.COLORS["toast_success_bg"], theme.COLORS["toast_success_fg"], theme.COLORS["toast_success_border"]),
            "error": (theme.COLORS["toast_error_bg"], theme.COLORS["toast_error_fg"], theme.COLORS["toast_error_border"]),
        }
        bg, fg, border = palette.get(kind, palette["info"])
        self.setStyleSheet(
            f"background:{bg}; color:{fg}; border:1px solid {border}; border-radius:8px;"
            "padding:9px 16px; font-size:12px; font-weight:500;"
        )
        self.setText(message)
        self.setFixedWidth(min(620, max(240, self.fontMetrics().horizontalAdvance(message) + 64)))
        self.setMaximumWidth(620)
        self.adjustSize()
        self.reposition()
        self._anim.stop()
        self.show()
        self.raise_()
        self._effect.setOpacity(0.0)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._timer.start(duration_ms)

    def _fade_out(self) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(0.0)
        self._anim.start()
        QTimer.singleShot(200, self._hide_if_faded)

    def _hide_if_faded(self) -> None:
        if not self._timer.isActive() and self._effect.opacity() < 0.05:
            self.hide()

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.adjustSize()
        x = max(16, (parent.width() - self.width()) // 2)
        y = max(16, parent.height() - self.height() - 24)
        self.move(x, y)


class ElidedLabel(QLabel):
    """A label that ellipsises a long single line until it is expanded."""

    clicked = Signal()

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full_text = text
        self._expanded = False
        self._clickable = False
        self._elided = False
        self.setWordWrap(False)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setToolTip(text)
        self._refresh()

    def set_full_text(self, text: str) -> None:
        self._full_text = str(text)
        self.setToolTip(self._full_text)
        self._refresh()

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = bool(expanded)
        self._refresh()

    def set_clickable(self, clickable: bool) -> None:
        self._clickable = bool(clickable)
        self.setCursor(Qt.CursorShape.PointingHandCursor if self._clickable else Qt.CursorShape.ArrowCursor)

    def is_elided(self) -> bool:
        return self._elided

    def minimumSizeHint(self) -> QSize:
        return QSize(80, super().minimumSizeHint().height())

    def sizeHint(self) -> QSize:
        if self._expanded:
            return super().sizeHint()
        fm = self.fontMetrics()
        return QSize(min(640, fm.horizontalAdvance(self._full_text) + 4), fm.height() + 2)

    def _refresh(self) -> None:
        if self._expanded:
            self._elided = False
            self.setWordWrap(True)
            self.setToolTip("")
            super().setText(self._full_text)
            self.updateGeometry()
            return
        self.setWordWrap(False)
        self._apply_elide()
        self.updateGeometry()

    def _apply_elide(self) -> None:
        fm = self.fontMetrics()
        full_w = fm.horizontalAdvance(self._full_text)
        avail = max(40, self.width() - 2) if self.width() > 80 else 480
        self._elided = full_w > avail
        self.setToolTip(self._full_text if self._elided else "")
        if self._elided:
            super().setText(fm.elidedText(self._full_text, Qt.TextElideMode.ElideRight, avail))
        else:
            super().setText(self._full_text)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if not self._expanded:
            self._apply_elide()

    def mouseReleaseEvent(self, event) -> None:
        if (
            self._clickable
            and event.button() == Qt.MouseButton.LeftButton
            and self.rect().contains(event.position().toPoint())
        ):
            self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class HistoryItem(QFrame):
    """One compact row: text and optional recording on the same timeline."""

    copy_requested = Signal(str)
    redeliver_requested = Signal(str)
    play_requested = Signal(str, float)

    def __init__(
        self,
        entry: dict,
        compact: bool = False,
        parent: QWidget | None = None,
        *,
        latest: bool = False,
        recording=None,
        playing: bool = False,
    ) -> None:
        super().__init__(parent)
        self.entry = entry
        self.recording = recording
        self.audio_path: str | None = str(recording.path) if recording is not None else None
        self._audio_only = bool(entry.get("_audio_only"))
        self._playing = False
        self._play_btn: QPushButton | None = None
        self._compact = compact
        self._expanded = False
        self._text = str(entry.get("text", ""))
        self.setObjectName("historyItem")
        self.setProperty("latest", "true" if latest else "false")

        outer = QHBoxLayout(self)
        outer.setContentsMargins(12, 8, 8, 8)
        outer.setSpacing(12)

        # --- left: clock, date and a small plain "latest" badge ---
        time_col = QVBoxLayout()
        time_col.setContentsMargins(0, 0, 0, 0)
        time_col.setSpacing(0)
        clock_text = str(entry.get("clock", "") or "")
        date_text = str(entry.get("date", "") or "")
        if len(date_text) >= 10:
            date_text = date_text[5:10]
        clock_label = QLabel(clock_text or "—")
        clock_label.setObjectName("historyTime")
        date_label = QLabel(date_text or tr("history.local"))
        date_label.setObjectName("historyDate")
        time_col.addWidget(clock_label, 0, Qt.AlignmentFlag.AlignLeft)
        time_col.addWidget(date_label, 0, Qt.AlignmentFlag.AlignLeft)
        if latest:
            badge = QLabel(tr("history.latest"))
            badge.setObjectName("latestChip")
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            time_col.addSpacing(3)
            time_col.addWidget(badge, 0, Qt.AlignmentFlag.AlignLeft)
        outer.addLayout(time_col)

        # --- middle: full-width text row, collapsible when long ---
        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)
        self._text_label: ElidedLabel | None = None
        if self._audio_only and recording is not None:
            audio_label = QLabel(
                tr("history.audio_only", duration=format_duration(recording.duration))
            )
            audio_label.setObjectName("audioOnlyText")
            audio_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            text_col.addWidget(audio_label)
            self._is_long = False
        else:
            self._text_label = ElidedLabel(self._text)
            self._text_label.setObjectName("resultText")
            self._text_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            threshold = 440 if recording is not None else 520
            self._is_long = ("\n" in self._text) or (
                QFontMetrics(theme.ui_font(10)).horizontalAdvance(self._text) > threshold
            )
            if self._is_long:
                self._text_label.set_clickable(True)
                self._text_label.clicked.connect(self._toggle_expanded)
            text_col.addWidget(self._text_label)

        not_delivered = not bool(entry.get("delivered", True))
        if not self._audio_only and (not_delivered or entry.get("_demo")):
            meta_bits = []
            if not_delivered:
                meta_bits.append(tr("history.not_delivered"))
            if entry.get("_demo"):
                meta_bits.append(tr("history.demo"))
            meta_label = QLabel(" · ".join(meta_bits))
            meta_label.setObjectName("notDelivered")
            text_col.addWidget(meta_label, 0, Qt.AlignmentFlag.AlignLeft)
        outer.addLayout(text_col, 1)

        # --- right: minimal actions ---
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(2)
        actions.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self._expand_btn: QPushButton | None = None
        if self.audio_path is not None and recording is not None:
            play_btn = QPushButton(tr("history.play"))
            play_btn.setObjectName("ghostButton")
            play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            play_btn.setIconSize(QSize(14, 14))
            play_btn.clicked.connect(
                lambda: self.play_requested.emit(self.audio_path, float(recording.duration))
            )
            actions.addWidget(play_btn)
            self._play_btn = play_btn
            self.set_playing(playing)

        if self._is_long and not self._audio_only:
            self._expand_btn = QPushButton(tr("history.expand"))
            self._expand_btn.setObjectName("linkButton")
            self._expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._expand_btn.clicked.connect(self._toggle_expanded)
            actions.addWidget(self._expand_btn)

        if not self._audio_only:
            copy_btn = QPushButton(tr("history.copy"))
            copy_btn.setObjectName("ghostButton")
            copy_btn.setIcon(theme.icon("copy", theme.COLORS["secondary"], 14))
            copy_btn.setIconSize(QSize(14, 14))
            copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            copy_btn.clicked.connect(lambda: self.copy_requested.emit(self._text))
            actions.addWidget(copy_btn)

            again_btn = QPushButton(tr("history.retype"))
            again_btn.setObjectName("ghostButton")
            again_btn.setIcon(theme.icon("pen", theme.COLORS["secondary"], 14))
            again_btn.setIconSize(QSize(14, 14))
            again_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            again_btn.setToolTip(tr("history.tip.type_active"))
            again_btn.clicked.connect(lambda: self.redeliver_requested.emit(self._text))
            actions.addWidget(again_btn)
        outer.addLayout(actions)

        duration = float(entry.get("duration", 0.0) or 0.0)
        elapsed = float(entry.get("elapsed", 0.0) or 0.0)
        if duration or elapsed:
            self.setToolTip(tr("history.tip.stats", duration=duration, elapsed=elapsed))

    def is_expanded(self) -> bool:
        return self._expanded

    def set_playing(self, playing: bool) -> None:
        if self._play_btn is None or self.recording is None:
            self._playing = False
            return
        self._playing = bool(playing)
        self._play_btn.setText(tr("history.stop") if self._playing else tr("history.play"))
        self._play_btn.setIcon(
            theme.icon(
                "stop" if self._playing else "play",
                theme.COLORS["on_primary"] if self._playing else theme.COLORS["secondary"],
                14,
            )
        )
        self._play_btn.setToolTip(tr("history.tip.stop") if self._playing else tr("history.tip.play"))
        self._play_btn.setProperty("playing", "true" if self._playing else "false")
        self._play_btn.style().unpolish(self._play_btn)
        self._play_btn.style().polish(self._play_btn)
        self._play_btn.update()

    def _toggle_expanded(self) -> None:
        if not self._is_long:
            return
        self._expanded = not self._expanded
        if self._text_label is not None:
            self._text_label.set_expanded(self._expanded)
        if self._expand_btn is not None:
            self._expand_btn.setText(tr("history.collapse") if self._expanded else tr("history.expand"))
        self.updateGeometry()


def add_shadow(widget: QWidget, blur: int = 28, y_offset: int = 8, alpha: int = 26) -> None:
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, y_offset)
    effect.setColor(QColor(0, 0, 0, alpha))
    widget.setGraphicsEffect(effect)
