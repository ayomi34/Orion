"""Quick actions popup menu."""

from __future__ import annotations
from PySide6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel, QFrame
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QCursor
from core.config import Config


QUICK_ACTIONS = [
    ("💬", "Ask AI", "ask"),
    ("✍️", "Write something", "write"),
    ("📋", "Summarise text", "summarise"),
    ("📄", "Analyse document", "document"),
    ("🖥️", "Explain screenshot", "screenshot"),
    ("💻", "Generate code", "code"),
    ("🌐", "Translate text", "translate"),
    ("🎙️", "Voice assistant", "voice"),
]


class QuickActionsPanel(QWidget):
    action_selected = Signal(str, str)  # (action_id, label)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._build_ui()

    def _build_ui(self):
        cfg = Config()
        t = cfg.theme()

        container = QFrame(self)
        container.setObjectName("qa_container")
        container.setStyleSheet(
            f"QFrame#qa_container {{"
            f"  background: {t['bg_secondary']};"
            f"  border: 1px solid {t['border']};"
            f"  border-radius: 12px;"
            f"}}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(container)

        inner = QVBoxLayout(container)
        inner.setContentsMargins(8, 8, 8, 8)
        inner.setSpacing(2)

        title = QLabel("Quick Actions")
        title.setStyleSheet(
            f"color: {t['text_muted']}; font-size: 10px; font-weight: 600;"
            f"padding: 2px 8px 4px 8px; letter-spacing: 0.5px;"
        )
        inner.addWidget(title)

        for icon, label, action_id in QUICK_ACTIONS:
            btn = QPushButton(f"  {icon}  {label}")
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.setStyleSheet(
                f"QPushButton {{"
                f"  text-align: left; padding: 8px 12px;"
                f"  border: none; border-radius: 8px;"
                f"  color: {t['text_primary']}; font-size: 13px;"
                f"  background: transparent;"
                f"}}"
                f"QPushButton:hover {{"
                f"  background: {t['accent_dim']};"
                f"  color: {t['accent']};"
                f"}}"
            )
            btn.clicked.connect(lambda checked, aid=action_id, lbl=label: self._on_action(aid, lbl))
            inner.addWidget(btn)

    def _on_action(self, action_id: str, label: str):
        self.hide()
        self.action_selected.emit(action_id, label)
