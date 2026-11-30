"""Chat message bubble widget."""

from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QTextBrowser, QPushButton, QSizePolicy
)
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QFont, QColor, QPalette, QCursor
from core.config import Config
import datetime


class MessageBubble(QWidget):
    copy_requested = Signal(str)

    def __init__(self, role: str, content: str, timestamp: datetime.datetime = None, parent=None):
        super().__init__(parent)
        self.role = role
        self.content = content
        self.timestamp = timestamp or datetime.datetime.now()
        self._build_ui()

    def _build_ui(self):
        cfg = Config()
        t = cfg.theme()
        is_user = self.role == "user"

        outer = QHBoxLayout(self)
        outer.setContentsMargins(8, 2, 8, 2)
        outer.setSpacing(0)

        if is_user:
            outer.addStretch()

        bubble = QWidget()
        bubble.setObjectName("bubble")
        bubble_layout = QVBoxLayout(bubble)
        bubble_layout.setContentsMargins(12, 8, 12, 8)
        bubble_layout.setSpacing(4)

        # Role label
        role_label = QLabel("You" if is_user else cfg.get("assistant_name", "AI"))
        role_label.setFont(QFont("Inter", 9, QFont.Weight.Bold if is_user else QFont.Weight.Normal))
        role_font_color = t["accent"] if is_user else t["text_secondary"]
        role_label.setStyleSheet(f"color: {role_font_color}; padding: 0;")
        bubble_layout.addWidget(role_label)

        # Message content
        content_label = QTextBrowser()
        content_label.setOpenExternalLinks(True)
        content_label.setPlainText(self.content)
        content_label.setReadOnly(True)
        content_label.setFrameStyle(0)
        content_label.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content_label.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        content_label.document().setDocumentMargin(0)

        # Auto-resize height
        content_label.document().contentsChanged.connect(
            lambda: self._resize_text(content_label)
        )

        text_color = t["text_primary"]
        bg_color = t["user_bubble"] if is_user else t["ai_bubble"]
        content_label.setStyleSheet(
            f"color: {text_color}; background: transparent; border: none;"
            f"font-family: 'Inter', 'Segoe UI', sans-serif; font-size: 13px;"
            f"selection-background-color: {t['accent']}40;"
        )
        bubble_layout.addWidget(content_label)

        # Timestamp + copy row
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(8)
        ts_label = QLabel(self.timestamp.strftime("%H:%M"))
        ts_label.setStyleSheet(f"color: {t['text_muted']}; font-size: 10px;")
        bottom_row.addWidget(ts_label)
        bottom_row.addStretch()

        copy_btn = QPushButton("Copy")
        copy_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        copy_btn.setStyleSheet(
            f"color: {t['text_muted']}; background: transparent; border: none;"
            f"font-size: 10px; padding: 0 2px;"
        )
        copy_btn.clicked.connect(lambda: self.copy_requested.emit(self.content))
        bottom_row.addWidget(copy_btn)
        bubble_layout.addLayout(bottom_row)

        # Bubble style
        bubble.setStyleSheet(
            f"QWidget#bubble {{"
            f"  background: {bg_color};"
            f"  border-radius: 12px;"
            f"  {'border-top-right-radius: 4px;' if is_user else 'border-top-left-radius: 4px;'}"
            f"}}"
        )
        bubble.setMaximumWidth(520)
        outer.addWidget(bubble)

        if not is_user:
            outer.addStretch()

    @staticmethod
    def _resize_text(widget: QTextBrowser):
        doc_height = widget.document().size().height()
        widget.setFixedHeight(int(doc_height) + 4)

    def update_content(self, text: str):
        """Update content (for streaming)."""
        self.content = text
        # find QTextBrowser
        for child in self.findChildren(QTextBrowser):
            child.setPlainText(text)
            self._resize_text(child)
            break
