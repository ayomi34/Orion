"""Application orchestrator — wires widget, chat, settings, hotkeys."""

from __future__ import annotations
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtGui import QIcon, QColor
import sys

from core.config import Config
from ui.floating_widget import FloatingWidget
from ui.chat_window import ChatWindow
from ui.settings_panel import SettingsPanel
from utils.hotkeys import HotkeyManager


class OrionApp:
    def __init__(self):
        self.qapp = QApplication.instance() or QApplication(sys.argv)
        self.qapp.setApplicationName("Orion")
        self.qapp.setQuitOnLastWindowClosed(False)
        self._apply_global_font()

        self._widget = FloatingWidget()
        self._chat: ChatWindow | None = None
        self._settings: SettingsPanel | None = None
        self._hotkeys = HotkeyManager()

        self._setup_tray()
        self._connect_signals()
        self._hotkeys.start()

    # ------------------------------------------------------------------
    def _apply_global_font(self):
        from PySide6.QtGui import QFontDatabase, QFont
        font = QFont("Segoe UI", 10)
        font.setStyleHint(QFont.StyleHint.SansSerif)
        self.qapp.setFont(font)

    # ------------------------------------------------------------------
    def _setup_tray(self):
        cfg = Config()
        t = cfg.theme()
        icon = self._make_tray_icon(t["accent"])
        self._tray = QSystemTrayIcon(icon, self.qapp)
        self._tray.setToolTip("Orion")

        menu = QMenu()
        menu.addAction("Open Chat", self._open_chat)
        menu.addAction("Settings", self._open_settings)
        menu.addSeparator()
        menu.addAction("Quit", self.qapp.quit)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._tray_activated)
        self._tray.show()

    def _make_tray_icon(self, accent_hex: str) -> QIcon:
        from PySide6.QtGui import QPixmap, QPainter, QBrush, QPen
        px = QPixmap(32, 32)
        px.fill(Qt.GlobalColor.transparent)
        p = QPainter(px)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QBrush(QColor(accent_hex)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(2, 2, 28, 28)
        p.end()
        return QIcon(px)

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._toggle_chat()

    # ------------------------------------------------------------------
    def _connect_signals(self):
        self._widget.expand_requested.connect(self._toggle_chat)
        self._widget.settings_requested.connect(self._open_settings)

        self._hotkeys.register("toggle", self._toggle_chat_safe)
        self._hotkeys.register("chat", self._open_chat_safe)
        self._hotkeys.register("voice", self._trigger_voice_safe)

    # ------------------------------------------------------------------
    def _ensure_chat(self):
        if self._chat is None:
            self._chat = ChatWindow()
            self._chat.settings_requested.connect(self._open_settings)
        return self._chat

    def _ensure_settings(self):
        if self._settings is None:
            self._settings = SettingsPanel()
            self._settings.settings_saved.connect(self._on_settings_saved)
        return self._settings

    # ------------------------------------------------------------------
    def _toggle_chat(self):
        chat = self._ensure_chat()
        if chat.isVisible():
            chat.hide()
        else:
            self._open_chat()

    def _open_chat(self):
        chat = self._ensure_chat()
        cfg = Config()
        # Position relative to widget
        wx, wy = self._widget.x(), self._widget.y()
        screen = self._widget.screen().availableGeometry()
        # Place to the right of widget, or left if too close to edge
        cw, ch = chat.width(), chat.height()
        cx = wx + self._widget.width() + 8
        if cx + cw > screen.right():
            cx = wx - cw - 8
        cx = max(screen.left(), min(cx, screen.right() - cw))
        cy = max(screen.top(), min(wy - ch // 2, screen.bottom() - ch))
        chat.move(cx, cy)
        chat.show()
        chat.raise_()
        chat.activateWindow()

    def _open_settings(self):
        settings = self._ensure_settings()
        screen = self._widget.screen().availableGeometry()
        sw, sh = settings.width(), settings.height()
        cx = (screen.width() - sw) // 2
        cy = (screen.height() - sh) // 2
        settings.move(cx, cy)
        settings.show()
        settings.raise_()
        settings.activateWindow()

    def _on_settings_saved(self):
        cfg = Config()
        # Reapply always-on-top to chat
        if self._chat:
            if cfg.get("always_on_top", True):
                self._chat.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
            else:
                self._chat.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, False)
            self._chat._apply_theme()

    # ------------------------------------------------------------------
    # Thread-safe slot wrappers for hotkeys
    # ------------------------------------------------------------------
    def _toggle_chat_safe(self):
        QTimer.singleShot(0, self._toggle_chat)

    def _open_chat_safe(self):
        QTimer.singleShot(0, self._open_chat)

    def _trigger_voice_safe(self):
        def _do():
            chat = self._ensure_chat()
            if not chat.isVisible():
                self._open_chat()
            chat._toggle_voice()
        QTimer.singleShot(0, _do)

    # ------------------------------------------------------------------
    def run(self):
        self._widget.show()
        sys.exit(self.qapp.exec())
