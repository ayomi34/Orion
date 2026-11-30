"""Floating circular AI assistant widget — always on top, draggable."""

from __future__ import annotations
from PySide6.QtWidgets import QWidget, QLabel, QVBoxLayout, QHBoxLayout, QApplication
from PySide6.QtCore import (
    Qt, QTimer, QPropertyAnimation, QEasingCurve,
    QPoint, QRect, QSize, Signal, QThread
)
from PySide6.QtGui import (
    QPainter, QColor, QBrush, QPen, QFont,
    QRadialGradient, QPainterPath, QLinearGradient,
)
import math
from core.config import Config


class FloatingWidget(QWidget):
    """
    Small circular AI button — always visible on the desktop.
    Click → emit expand signal.
    Drag → reposition.
    """
    expand_requested = Signal()
    settings_requested = Signal()

    _SIZE = 56  # diameter of the circle
    _PULSE_STEPS = 60

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_pos: QPoint | None = None
        self._hovered = False
        self._pulse_phase = 0.0
        self._is_thinking = False
        self._online = True

        cfg = Config()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(self._SIZE + 20, self._SIZE + 20)  # +20 for glow bleed

        # Restore saved position
        x = cfg.get("widget_x", 50)
        y = cfg.get("widget_y", 200)
        self.move(x, y)

        # Pulse animation timer
        self._pulse_timer = QTimer(self)
        self._pulse_timer.timeout.connect(self._tick_pulse)
        self._pulse_timer.start(1000 // self._PULSE_STEPS)

        # Connectivity check
        self._check_online()
        self._online_timer = QTimer(self)
        self._online_timer.timeout.connect(self._check_online)
        self._online_timer.start(30_000)

        self.setToolTip("Orion — click to open")

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------
    def paintEvent(self, event):
        cfg = Config()
        t = cfg.theme()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        cx = self.width() / 2
        cy = self.height() / 2
        r = self._SIZE / 2

        # Outer pulse glow
        pulse_alpha = int(30 + 20 * math.sin(self._pulse_phase))
        glow_r = r + 6 + 4 * math.sin(self._pulse_phase)
        glow = QRadialGradient(cx, cy, glow_r)
        accent = QColor(t["accent"])
        glow.setColorAt(0.0, QColor(accent.red(), accent.green(), accent.blue(), pulse_alpha))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.setBrush(QBrush(glow))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(
            int(cx - glow_r), int(cy - glow_r),
            int(glow_r * 2), int(glow_r * 2),
        )

        # Main circle background
        bg_grad = QRadialGradient(cx, cy - r * 0.2, r * 1.1)
        if cfg.get("theme") == "dark":
            bg_grad.setColorAt(0.0, QColor("#1A2D44"))
            bg_grad.setColorAt(1.0, QColor("#0A1628"))
        else:
            bg_grad.setColorAt(0.0, QColor("#FFFFFF"))
            bg_grad.setColorAt(1.0, QColor("#EEF2FF"))

        painter.setBrush(QBrush(bg_grad))
        border_color = QColor(t["accent"])
        border_alpha = 180 if self._hovered else 110
        border_color.setAlpha(border_alpha)
        border_width = 2.0 if self._hovered else 1.5
        painter.setPen(QPen(border_color, border_width))
        painter.drawEllipse(
            int(cx - r), int(cy - r),
            int(r * 2), int(r * 2),
        )

        # AI icon: stylised spark / star shape
        painter.setPen(Qt.PenStyle.NoPen)
        icon_color = QColor(t["accent"])
        icon_color.setAlpha(230)
        painter.setBrush(QBrush(icon_color))
        self._draw_ai_icon(painter, cx, cy, r * 0.42)

        # Online indicator dot
        dot_x = cx + r * 0.62
        dot_y = cy + r * 0.62
        dot_r = 5
        dot_color = QColor(t["accent"]) if self._online else QColor(t["error"])
        dot_color.setAlpha(255)
        painter.setBrush(QBrush(dot_color))
        painter.setPen(QPen(QColor(t["bg_primary"]), 1.5))
        painter.drawEllipse(int(dot_x - dot_r), int(dot_y - dot_r), dot_r * 2, dot_r * 2)

        painter.end()

    @staticmethod
    def _draw_ai_icon(painter: QPainter, cx: float, cy: float, size: float):
        """Draw a 4-pointed star / sparkle icon."""
        path = QPainterPath()
        s = size
        points = [
            (cx, cy - s),          # top
            (cx + s * 0.25, cy - s * 0.25),
            (cx + s, cy),          # right
            (cx + s * 0.25, cy + s * 0.25),
            (cx, cy + s),          # bottom
            (cx - s * 0.25, cy + s * 0.25),
            (cx - s, cy),          # left
            (cx - s * 0.25, cy - s * 0.25),
        ]
        path.moveTo(points[0][0], points[0][1])
        for px, py in points[1:]:
            path.lineTo(px, py)
        path.closeSubpath()
        painter.drawPath(path)

    def _tick_pulse(self):
        self._pulse_phase += 2 * math.pi / self._PULSE_STEPS
        if self._pulse_phase > 2 * math.pi:
            self._pulse_phase -= 2 * math.pi
        self.update()

    # ------------------------------------------------------------------
    # Mouse events
    # ------------------------------------------------------------------
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint()
            self._moved = False

    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() == Qt.MouseButton.LeftButton:
            delta = event.globalPosition().toPoint() - self._drag_pos
            if delta.manhattanLength() > 4:
                self._moved = True
                new_pos = self.pos() + delta
                screen = QApplication.primaryScreen().availableGeometry()
                # Clamp to screen
                nx = max(0, min(new_pos.x(), screen.width() - self.width()))
                ny = max(0, min(new_pos.y(), screen.height() - self.height()))
                self.move(nx, ny)
            self._drag_pos = event.globalPosition().toPoint()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if not getattr(self, "_moved", False):
                self.expand_requested.emit()
            else:
                # Save position
                cfg = Config()
                cfg.set("widget_x", self.x())
                cfg.set("widget_y", self.y())
            self._drag_pos = None
            self._moved = False

    def mouseDoubleClickEvent(self, event):
        # Double-click for settings
        if event.button() == Qt.MouseButton.LeftButton:
            self.settings_requested.emit()

    def enterEvent(self, event):
        self._hovered = True
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self.update()

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------
    def set_thinking(self, thinking: bool):
        self._is_thinking = thinking
        self.update()

    def _check_online(self):
        import threading
        def _ping():
            try:
                import urllib.request
                urllib.request.urlopen("https://1.1.1.1", timeout=3)
                was_online = self._online
                self._online = True
                if not was_online:
                    self.update()
            except Exception:
                was_online = self._online
                self._online = False
                if was_online:
                    self.update()
        threading.Thread(target=_ping, daemon=True).start()
