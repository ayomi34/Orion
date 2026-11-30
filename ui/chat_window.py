"""Expanded chat window — dashboard home + chat view matching the design screenshot."""

from __future__ import annotations
import asyncio
import math
from pathlib import Path
from typing import Optional, List

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QTextEdit, QLabel, QScrollArea, QFrame, QFileDialog,
    QApplication, QToolButton, QLineEdit,
    QListWidget, QListWidgetItem, QStackedWidget,
    QMenu, QSizePolicy, QGridLayout, QCheckBox,
    QComboBox,
)
from PySide6.QtCore import (
    Qt, QThread, Signal, QObject, QTimer, QPoint, QRectF,
)
from PySide6.QtGui import (
    QFont, QColor, QCursor, QPainter, QPen, QBrush,
    QConicalGradient, QRadialGradient, QPainterPath,
)

from core.config import Config
from core.database import DB
from ai.provider import AIMessage, build_provider
from ui.components.message_bubble import MessageBubble
from ui.components.quick_actions import QuickActionsPanel
from features.documents import extract_text, image_to_base64
from features.screenshot import capture_fullscreen, png_to_base64

# ── colours that match the screenshot exactly ────────────────────────────────
BG_PRIMARY   = "#0A0E1A"
BG_SECONDARY = "#111827"
BG_SIDEBAR   = "#0F1623"
ACCENT_GREEN = "#00C896"
ACCENT_BLUE  = "#3B82F6"
TEXT_PRIMARY = "#F0F4FF"
TEXT_SEC     = "#8899AA"
BORDER       = "#1E3A5F"
BORDER_LT    = "#1E3A5F"
ERROR_RED    = "#FF4D6D"
WARNING      = "#FFB347"


# ─────────────────────────────────────────────────────────────────────────────
# Circular progress ring widget
# ─────────────────────────────────────────────────────────────────────────────
class RingWidget(QWidget):
    def __init__(self, percent: int = 87, parent=None):
        super().__init__(parent)
        self.percent = percent
        self.setFixedSize(90, 90)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        margin = 8
        rect = QRectF(margin, margin, w - 2*margin, h - 2*margin)

        # track
        pen = QPen(QColor(BORDER), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(rect, 0, 360 * 16)

        # fill
        pen2 = QPen(QColor(ACCENT_GREEN), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen2)
        span = int(self.percent / 100 * 360 * 16)
        p.drawArc(rect, 90 * 16, -span)

        # text
        p.setPen(QColor(TEXT_PRIMARY))
        f = QFont("Segoe UI", 13, QFont.Weight.Bold)
        p.setFont(f)
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"{self.percent}%")
        p.end()


# ─────────────────────────────────────────────────────────────────────────────
# Robot illustration placeholder widget
# ─────────────────────────────────────────────────────────────────────────────
class RobotWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(170, 170)
        self._phase = 0.0
        t = QTimer(self)
        t.timeout.connect(self._tick)
        t.start(40)

    def _tick(self):
        self._phase += 0.07
        if self._phase > 2 * math.pi:
            self._phase -= 2 * math.pi
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = self.width() / 2, self.height() / 2

        # outer glow
        pulse = 0.5 + 0.5 * math.sin(self._phase)
        glow_r = 68 + 6 * pulse
        glow = QRadialGradient(cx, cy, glow_r)
        glow.setColorAt(0.0, QColor(59, 130, 246, int(60 * pulse + 20)))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setBrush(QBrush(glow))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(int(cx-glow_r), int(cy-glow_r), int(glow_r*2), int(glow_r*2))

        # body circle gradient
        body_r = 58
        bg = QRadialGradient(cx - 10, cy - 10, body_r * 1.3)
        bg.setColorAt(0.0, QColor("#1E3A6E"))
        bg.setColorAt(1.0, QColor("#0A1628"))
        p.setBrush(QBrush(bg))
        pen = QPen(QColor(ACCENT_BLUE), 1.5)
        pen.setColor(QColor(59, 130, 246, 160))
        p.setPen(pen)
        p.drawEllipse(int(cx-body_r), int(cy-body_r), body_r*2, body_r*2)

        # inner ring
        pen2 = QPen(QColor(ACCENT_BLUE), 1.0)
        pen2.setColor(QColor(59, 130, 246, 80))
        p.setPen(pen2)
        ir = 48
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(int(cx-ir), int(cy-ir), ir*2, ir*2)

        # eyes
        p.setPen(Qt.PenStyle.NoPen)
        eye_color = QColor(ACCENT_BLUE)
        eye_color.setAlpha(230)
        p.setBrush(QBrush(eye_color))
        p.drawEllipse(int(cx - 16), int(cy - 10), 10, 10)
        p.drawEllipse(int(cx + 6),  int(cy - 10), 10, 10)

        # smile arc
        pen3 = QPen(QColor(ACCENT_BLUE), 2)
        pen3.setColor(QColor(ACCENT_BLUE))
        p.setPen(pen3)
        p.setBrush(Qt.BrushStyle.NoBrush)
        smile = QRectF(cx - 14, cy + 2, 28, 18)
        p.drawArc(smile, 0, -180 * 16)

        # sparkle icon in chest
        p.setPen(Qt.PenStyle.NoPen)
        spark = QColor(ACCENT_GREEN)
        spark.setAlpha(200)
        p.setBrush(QBrush(spark))
        s = 10.0
        path = QPainterPath()
        path.moveTo(cx, cy + 18 - s)
        path.lineTo(cx + s*0.25, cy + 18 - s*0.25)
        path.lineTo(cx + s, cy + 18)
        path.lineTo(cx + s*0.25, cy + 18 + s*0.25)
        path.lineTo(cx, cy + 18 + s)
        path.lineTo(cx - s*0.25, cy + 18 + s*0.25)
        path.lineTo(cx - s, cy + 18)
        path.lineTo(cx - s*0.25, cy + 18 - s*0.25)
        path.closeSubpath()
        p.drawPath(path)
        p.end()


# ─────────────────────────────────────────────────────────────────────────────
# Async AI stream worker (unchanged)
# ─────────────────────────────────────────────────────────────────────────────
class StreamWorker(QObject):
    chunk_received = Signal(str)
    finished = Signal(str)
    error = Signal(str)

    def __init__(self, messages: List[AIMessage], system_prompt: str = ""):
        super().__init__()
        self._messages = messages
        self._system_prompt = system_prompt
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            full = loop.run_until_complete(self._stream())
            self.finished.emit(full)
        except Exception as e:
            self.error.emit(str(e))
        finally:
            loop.close()

    async def _stream(self) -> str:
        provider = build_provider()
        full_response = ""
        async for chunk in provider.stream_chat(self._messages, self._system_prompt):
            if self._cancelled:
                break
            full_response += chunk
            self.chunk_received.emit(chunk)
        return full_response


# ─────────────────────────────────────────────────────────────────────────────
# Main window
# ─────────────────────────────────────────────────────────────────────────────
class ChatWindow(QWidget):
    closed = Signal()
    settings_requested = Signal()

    _ACTION_PROMPTS = {
        "ask": "",
        "write": "Please write: ",
        "summarise": "Please summarise the following:\n\n",
        "document": "I've attached a document. Please analyse it.",
        "screenshot": "__screenshot__",
        "code": "Please write code for: ",
        "translate": "Please translate the following to English:\n\n",
        "voice": "__voice__",
    }

    _SUGGESTIONS = [
        "Create a content plan for this month",
        "What's the weather like tomorrow?",
        "Summarise this PDF document",
        "Help me write an email to my team",
    ]

    _INTEGRATIONS = [
        ("Slack",      "#4A154B", "S"),
        ("WhatsApp",   "#25D366", "W"),
        ("Gmail",      "#EA4335", "G"),
        ("Notion",     "#FFFFFF", "N"),
        ("Twitter",    "#1DA1F2", "T"),
        ("Instagram",  "#E1306C", "I"),
        ("LinkedIn",   "#0077B5", "in"),
        ("+ Add",      "#1E3A5F", "+"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._conversation_id: Optional[int] = None
        self._messages: List[AIMessage] = []
        self._stream_worker: Optional[StreamWorker] = None
        self._stream_thread: Optional[QThread] = None
        self._pending_bubble: Optional[MessageBubble] = None
        self._pending_text = ""
        self._attached_file: Optional[str] = None
        self._recording = False
        self._voice_manager = None
        self._quick_actions = None
        self._drag_pos: Optional[QPoint] = None

        self._setup_window()
        self._build_ui()
        self._new_conversation()

    # ── window flags ─────────────────────────────────────────────────────────
    def _setup_window(self):
        cfg = Config()
        flags = Qt.WindowType.FramelessWindowHint
        if cfg.get("always_on_top", True):
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMinimumSize(760, 520)
        self.resize(920, 600)

    # ── full UI ───────────────────────────────────────────────────────────────
    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # outer rounded frame
        self._outer = QFrame()
        self._outer.setObjectName("outerFrame")
        self._outer.setStyleSheet(f"""
            QFrame#outerFrame {{
                background: {BG_PRIMARY};
                border-radius: 14px;
                border: 1px solid {BORDER};
            }}
        """)
        root.addWidget(self._outer)

        outer_hl = QHBoxLayout(self._outer)
        outer_hl.setContentsMargins(0, 0, 0, 0)
        outer_hl.setSpacing(0)

        outer_hl.addWidget(self._build_sidebar())
        outer_hl.addWidget(self._build_center(), 1)
        outer_hl.addWidget(self._build_right_panel())

    # ── LEFT SIDEBAR ─────────────────────────────────────────────────────────
    def _build_sidebar(self) -> QWidget:
        sb = QWidget()
        sb.setObjectName("sidebar")
        sb.setFixedWidth(188)
        sb.setStyleSheet(f"""
            QWidget#sidebar {{
                background: {BG_SIDEBAR};
                border-top-left-radius: 14px;
                border-bottom-left-radius: 14px;
                border-right: 1px solid {BORDER};
            }}
        """)
        vl = QVBoxLayout(sb)
        vl.setContentsMargins(12, 18, 12, 18)
        vl.setSpacing(4)

        # logo row
        logo_row = QHBoxLayout()
        logo_circle = QLabel("✦")
        logo_circle.setFixedSize(30, 30)
        logo_circle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_circle.setStyleSheet(
            f"background: {ACCENT_GREEN}22; color: {ACCENT_GREEN};"
            f"border-radius: 15px; font-size: 14px; font-weight: bold;"
        )
        logo_row.addWidget(logo_circle)
        cfg = Config()
        app_name = QLabel(cfg.get("assistant_name", "Orion"))
        app_name.setStyleSheet(
            f"color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 700; padding-left: 6px;"
        )
        logo_row.addWidget(app_name, 1)
        vl.addLayout(logo_row)
        vl.addSpacing(16)

        # nav items
        self._nav_btns: dict[str, QPushButton] = {}
        nav_items = [
            ("chat",         "💬", "Chat"),
            ("dashboard",    "⊞",  "Dashboard"),
            ("tasks",        "✓",  "Tasks"),
            ("calendar",     "📅", "Calendar"),
            ("notes",        "📝", "Notes"),
            ("integrations", "⚡", "Integrations"),
            ("settings",     "⚙",  "Settings"),
        ]
        for key, icon, label in nav_items:
            btn = QPushButton(f"  {icon}  {label}")
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.setObjectName(f"nav_{key}")
            btn.setProperty("navKey", key)
            btn.setFixedHeight(38)
            btn.setStyleSheet(self._nav_style(active=(key == "chat")))
            btn.clicked.connect(lambda _, k=key: self._nav_click(k))
            vl.addWidget(btn)
            self._nav_btns[key] = btn

        vl.addStretch()

        # user footer
        user_row = QHBoxLayout()
        avatar = QLabel("J")
        avatar.setFixedSize(32, 32)
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setStyleSheet(
            f"background: {ACCENT_BLUE}; color: white; border-radius: 16px;"
            f"font-size: 13px; font-weight: bold;"
        )
        user_row.addWidget(avatar)
        user_info = QVBoxLayout()
        user_info.setSpacing(1)
        name_lbl = QLabel("Mide")
        name_lbl.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 11px; font-weight: 600;")
        plan_lbl = QLabel("Premium Plan")
        plan_lbl.setStyleSheet(
            f"color: {ACCENT_GREEN}; font-size: 9px; font-weight: 700;"
            f"background: {ACCENT_GREEN}22; border-radius: 4px; padding: 1px 5px;"
        )
        user_info.addWidget(name_lbl)
        user_info.addWidget(plan_lbl)
        user_row.addLayout(user_info, 1)
        vl.addLayout(user_row)

        # make sidebar draggable
        sb.mousePressEvent = self._header_mouse_press
        sb.mouseMoveEvent = self._header_mouse_move
        sb.mouseReleaseEvent = self._header_mouse_release

        return sb

    def _nav_style(self, active: bool = False) -> str:
        if active:
            return (
                f"QPushButton {{ background: {ACCENT_GREEN}22; color: {ACCENT_GREEN};"
                f"border-radius: 8px; text-align: left; padding: 0 10px;"
                f"font-size: 13px; border: none; }}"
            )
        return (
            f"QPushButton {{ background: transparent; color: {TEXT_SEC};"
            f"border-radius: 8px; text-align: left; padding: 0 10px;"
            f"font-size: 13px; border: none; }}"
            f"QPushButton:hover {{ background: {BORDER}; color: {TEXT_PRIMARY}; }}"
        )

    def _nav_click(self, key: str):
        for k, btn in self._nav_btns.items():
            btn.setStyleSheet(self._nav_style(active=(k == key)))
        if key == "chat":
            self._stack.setCurrentWidget(self._home_page)
        elif key == "settings":
            self.settings_requested.emit()
        # other nav items → show home for now (extend as needed)
        else:
            self._stack.setCurrentWidget(self._home_page)

    # ── CENTER AREA ───────────────────────────────────────────────────────────
    def _build_center(self) -> QWidget:
        center = QWidget()
        center.setObjectName("center")
        center.setStyleSheet(f"QWidget#center {{ background: {BG_PRIMARY}; }}")
        vl = QVBoxLayout(center)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(0)

        # top bar (title bar / window controls)
        self._top_bar = QWidget()
        self._top_bar.setFixedHeight(44)
        self._top_bar.setStyleSheet(
            f"background: {BG_PRIMARY}; border-bottom: 1px solid {BORDER};"
        )
        tb_hl = QHBoxLayout(self._top_bar)
        tb_hl.setContentsMargins(14, 0, 10, 0)

        self._status_dot = QLabel("●")
        self._status_dot.setStyleSheet(f"color: {ACCENT_GREEN}; font-size: 9px;")
        tb_hl.addWidget(self._status_dot)
        self._status_label = QLabel("Ready")
        self._status_label.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px;")
        tb_hl.addWidget(self._status_label)
        tb_hl.addStretch()

        min_btn = QToolButton()
        min_btn.setText("−")
        min_btn.setStyleSheet(self._win_btn_style())
        min_btn.clicked.connect(self.showMinimized)
        tb_hl.addWidget(min_btn)

        close_btn = QToolButton()
        close_btn.setText("×")
        close_btn.setStyleSheet(self._win_btn_style(close=True))
        close_btn.clicked.connect(self.hide)
        tb_hl.addWidget(close_btn)

        self._top_bar.mousePressEvent = self._header_mouse_press
        self._top_bar.mouseMoveEvent = self._header_mouse_move
        self._top_bar.mouseReleaseEvent = self._header_mouse_release

        vl.addWidget(self._top_bar)

        # stacked: home dashboard vs chat view
        self._stack = QStackedWidget()
        self._stack.setStyleSheet(f"background: {BG_PRIMARY};")
        vl.addWidget(self._stack, 1)

        self._home_page = self._build_home_page()
        self._chat_page = self._build_chat_page()
        self._stack.addWidget(self._home_page)
        self._stack.addWidget(self._chat_page)
        self._stack.setCurrentWidget(self._home_page)

        # shared input bar (shown at all times at bottom)
        vl.addWidget(self._build_input_bar())

        return center

    # ── HOME / DASHBOARD page ─────────────────────────────────────────────────
    def _build_home_page(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet(f"background: {BG_PRIMARY};")
        vl = QVBoxLayout(page)
        vl.setContentsMargins(32, 28, 32, 16)
        vl.setSpacing(0)

        # greeting
        hello = QLabel("Hello, Mide! 👋")
        hello.setStyleSheet(
            f"color: {TEXT_PRIMARY}; font-size: 24px; font-weight: 700;"
        )
        vl.addWidget(hello)
        sub = QLabel("How can I help you today?")
        sub.setStyleSheet(f"color: {TEXT_SEC}; font-size: 14px; margin-top: 2px;")
        vl.addWidget(sub)

        vl.addSpacing(12)

        # robot + suggestion chips layout
        mid = QHBoxLayout()
        mid.setSpacing(16)

        # left chips
        left_chips = QVBoxLayout()
        left_chips.setSpacing(10)
        left_chips.addStretch()
        for text in [self._SUGGESTIONS[0], self._SUGGESTIONS[2]]:
            left_chips.addWidget(self._chip(text))
        left_chips.addStretch()
        mid.addLayout(left_chips, 1)

        # robot centre
        robot_col = QVBoxLayout()
        robot_col.setAlignment(Qt.AlignmentFlag.AlignCenter)
        robot = RobotWidget()
        robot_col.addWidget(robot, 0, Qt.AlignmentFlag.AlignCenter)
        mid.addLayout(robot_col)

        # right chips
        right_chips = QVBoxLayout()
        right_chips.setSpacing(10)
        right_chips.addStretch()
        for text in [self._SUGGESTIONS[1], self._SUGGESTIONS[3]]:
            right_chips.addWidget(self._chip(text))
        right_chips.addStretch()
        mid.addLayout(right_chips, 1)

        vl.addLayout(mid, 1)
        vl.addSpacing(8)

        # bottom quick-action toolbar
        toolbar = QWidget()
        toolbar.setFixedHeight(44)
        toolbar.setStyleSheet(
            f"background: {BG_SECONDARY}; border-radius: 22px;"
            f"border: 1px solid {BORDER};"
        )
        tb_hl = QHBoxLayout(toolbar)
        tb_hl.setContentsMargins(16, 0, 16, 0)
        tb_hl.setSpacing(0)

        for icon, label, tip in [
            ("🔍", "Smart Search",   "search"),
            ("🖼", "Generate Image", "image"),
            ("✨", "Brainstorm",     "write"),
            ("···", "More",         "more"),
        ]:
            btn = QPushButton(f" {icon}  {label}")
            btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            btn.setStyleSheet(
                f"QPushButton {{ background: transparent; color: {TEXT_SEC};"
                f"border: none; font-size: 12px; padding: 6px 14px; border-radius: 18px; }}"
                f"QPushButton:hover {{ color: {TEXT_PRIMARY}; background: {BORDER}; }}"
            )
            if tip == "more":
                btn.clicked.connect(self._show_quick_actions)
            else:
                action_id = tip
                btn.clicked.connect(lambda _, a=action_id: self._handle_quick_action(a, a))
            tb_hl.addWidget(btn)
            if label != "More":
                sep = QFrame()
                sep.setFrameShape(QFrame.Shape.VLine)
                sep.setStyleSheet(f"color: {BORDER}; margin: 10px 0;")
                tb_hl.addWidget(sep)

        vl.addWidget(toolbar, 0, Qt.AlignmentFlag.AlignHCenter)

        return page

    def _chip(self, text: str) -> QPushButton:
        btn = QPushButton(text)
        btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn.setWordWrap(True)
        btn.setStyleSheet(
            f"QPushButton {{ background: {BG_SECONDARY}; color: {TEXT_PRIMARY};"
            f"border: 1px solid {BORDER}; border-radius: 10px;"
            f"font-size: 12px; padding: 10px 14px; text-align: left; }}"
            f"QPushButton:hover {{ border-color: {ACCENT_GREEN}80;"
            f"background: {ACCENT_GREEN}10; color: {TEXT_PRIMARY}; }}"
        )
        btn.setFixedWidth(180)
        btn.clicked.connect(lambda _, t=text: self._chip_clicked(t))
        return btn

    def _chip_clicked(self, text: str):
        self._input.setPlainText(text)
        self._switch_to_chat()
        self._input.setFocus()

    # ── CHAT page ────────────────────────────────────────────────────────────
    def _build_chat_page(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet(f"background: {BG_PRIMARY};")
        vl = QVBoxLayout(page)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(0)

        # conversation title bar
        self._conv_bar = QWidget()
        self._conv_bar.setFixedHeight(40)
        self._conv_bar.setStyleSheet(
            f"background: {BG_PRIMARY}; border-bottom: 1px solid {BORDER};"
        )
        cb_hl = QHBoxLayout(self._conv_bar)
        cb_hl.setContentsMargins(14, 0, 14, 0)

        back_btn = QToolButton()
        back_btn.setText("← Home")
        back_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        back_btn.setStyleSheet(
            f"QToolButton {{ background: transparent; color: {ACCENT_GREEN};"
            f"border: none; font-size: 12px; padding: 4px 8px; border-radius: 6px; }}"
            f"QToolButton:hover {{ background: {ACCENT_GREEN}20; }}"
        )
        back_btn.clicked.connect(self._switch_to_home)
        cb_hl.addWidget(back_btn)

        self._conv_title = QLabel("New Conversation")
        self._conv_title.setStyleSheet(
            f"color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 600;"
        )
        cb_hl.addWidget(self._conv_title, 1)

        new_btn = QToolButton()
        new_btn.setText("+ New")
        new_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        new_btn.setStyleSheet(
            f"QToolButton {{ background: {ACCENT_GREEN}22; color: {ACCENT_GREEN};"
            f"border: none; font-size: 11px; padding: 4px 10px; border-radius: 6px; }}"
            f"QToolButton:hover {{ background: {ACCENT_GREEN}44; }}"
        )
        new_btn.clicked.connect(self._new_conversation)
        cb_hl.addWidget(new_btn)
        vl.addWidget(self._conv_bar)

        # scroll area for messages
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet(
            f"QScrollArea {{ background: {BG_PRIMARY}; border: none; }}"
            f"QScrollBar:vertical {{ width: 4px; background: transparent; }}"
            f"QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 2px; min-height: 20px; }}"
            f"QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}"
        )
        self._msg_container = QWidget()
        self._msg_container.setStyleSheet(f"background: {BG_PRIMARY};")
        self._msg_vl = QVBoxLayout(self._msg_container)
        self._msg_vl.setContentsMargins(12, 12, 12, 12)
        self._msg_vl.setSpacing(8)
        self._msg_vl.addStretch()
        self._scroll.setWidget(self._msg_container)
        vl.addWidget(self._scroll, 1)

        # attachment indicator
        self._attach_bar = QWidget()
        self._attach_bar.setStyleSheet(
            f"background: {ACCENT_GREEN}18; border-top: 1px solid {ACCENT_GREEN}40;"
        )
        ab_hl = QHBoxLayout(self._attach_bar)
        ab_hl.setContentsMargins(14, 4, 14, 4)
        self._attach_label = QLabel()
        self._attach_label.setStyleSheet(f"color: {ACCENT_GREEN}; font-size: 12px;")
        ab_hl.addWidget(self._attach_label)
        ab_hl.addStretch()
        clr = QToolButton()
        clr.setText("✕")
        clr.setStyleSheet(
            f"QToolButton {{ background: transparent; color: {TEXT_SEC}; border: none; }}"
        )
        clr.clicked.connect(self._clear_attachment)
        ab_hl.addWidget(clr)
        self._attach_bar.hide()
        vl.addWidget(self._attach_bar)

        return page

    # ── SHARED INPUT BAR ──────────────────────────────────────────────────────
    def _build_input_bar(self) -> QWidget:
        bar = QWidget()
        bar.setStyleSheet(
            f"background: {BG_SECONDARY}; border-top: 1px solid {BORDER};"
        )
        vl = QVBoxLayout(bar)
        vl.setContentsMargins(14, 8, 14, 12)
        vl.setSpacing(6)

        # small toolbar row
        tb = QHBoxLayout()
        tb.setSpacing(2)

        for icon, tip, slot in [
            ("📎", "Attach file",    self._attach_file),
            ("🖥", "Screenshot",    self._capture_screen),
            ("⋯", "Quick actions", self._show_quick_actions),
        ]:
            b = QToolButton()
            b.setText(icon)
            b.setToolTip(tip)
            b.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            b.setStyleSheet(
                f"QToolButton {{ background: transparent; border: none; color: {TEXT_SEC};"
                f"font-size: 15px; padding: 3px 6px; border-radius: 6px; }}"
                f"QToolButton:hover {{ background: {BORDER}; color: {TEXT_PRIMARY}; }}"
            )
            b.clicked.connect(slot)
            tb.addWidget(b)

        tb.addStretch()

        self._voice_btn = QToolButton()
        self._voice_btn.setText("🎙")
        self._voice_btn.setToolTip("Voice input")
        self._voice_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._voice_btn.setStyleSheet(
            f"QToolButton {{ background: transparent; border: none; color: {TEXT_SEC};"
            f"font-size: 15px; padding: 3px 6px; border-radius: 6px; }}"
            f"QToolButton:hover {{ background: {BORDER}; color: {TEXT_PRIMARY}; }}"
        )
        self._voice_btn.clicked.connect(self._toggle_voice)
        tb.addWidget(self._voice_btn)
        vl.addLayout(tb)

        # input row — matches screenshot exactly
        row = QHBoxLayout()
        row.setSpacing(10)

        mic_btn = QToolButton()
        mic_btn.setText("🎤")
        mic_btn.setFixedSize(38, 38)
        mic_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        mic_btn.setStyleSheet(
            f"QToolButton {{ background: {BG_PRIMARY}; border: 1px solid {BORDER};"
            f"border-radius: 19px; font-size: 16px; color: {TEXT_SEC}; }}"
            f"QToolButton:hover {{ border-color: {ACCENT_GREEN}; color: {ACCENT_GREEN}; }}"
        )
        mic_btn.clicked.connect(self._toggle_voice)
        row.addWidget(mic_btn)

        self._input = QTextEdit()
        self._input.setPlaceholderText("Type your message here...")
        self._input.setMaximumHeight(80)
        self._input.setMinimumHeight(40)
        self._input.installEventFilter(self)
        self._input.setStyleSheet(
            f"QTextEdit {{ background: {BG_PRIMARY}; color: {TEXT_PRIMARY};"
            f"border: 1px solid {BORDER}; border-radius: 20px;"
            f"padding: 10px 14px; font-size: 13px;"
            f"font-family: 'Segoe UI', sans-serif; }}"
            f"QTextEdit:focus {{ border-color: {ACCENT_BLUE}80; }}"
        )
        row.addWidget(self._input, 1)

        self._send_btn = QPushButton("➤")
        self._send_btn.setFixedSize(42, 42)
        self._send_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._send_btn.setStyleSheet(
            f"QPushButton {{ background: {ACCENT_BLUE}; color: white; border: none;"
            f"border-radius: 21px; font-size: 16px; }}"
            f"QPushButton:hover {{ background: #5B9AF8; }}"
            f"QPushButton:disabled {{ background: {BORDER}; }}"
        )
        self._send_btn.clicked.connect(self._send_message)
        row.addWidget(self._send_btn)

        vl.addLayout(row)
        return bar

    # ── RIGHT PANEL ───────────────────────────────────────────────────────────
    def _build_right_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("rightPanel")
        panel.setFixedWidth(272)
        panel.setStyleSheet(
            f"QWidget#rightPanel {{ background: {BG_SECONDARY};"
            f"border-left: 1px solid {BORDER};"
            f"border-top-right-radius: 14px; border-bottom-right-radius: 14px; }}"
        )
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameStyle(0)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            f"QScrollArea {{ background: transparent; border: none; }}"
            f"QScrollBar:vertical {{ width: 3px; background: transparent; }}"
            f"QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 2px; }}"
            f"QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}"
        )
        inner = QWidget()
        inner.setStyleSheet(f"background: transparent;")
        vl = QVBoxLayout(inner)
        vl.setContentsMargins(14, 16, 14, 16)
        vl.setSpacing(20)

        vl.addWidget(self._build_integrations_section())
        vl.addWidget(self._build_tasks_section())
        vl.addWidget(self._build_productivity_section())
        vl.addStretch()

        scroll.setWidget(inner)
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.addWidget(scroll)
        return panel

    def _section_header(self, title: str, link: str = "View all") -> QWidget:
        w = QWidget()
        hl = QHBoxLayout(w)
        hl.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel(title)
        lbl.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 700;")
        hl.addWidget(lbl)
        hl.addStretch()
        lnk = QLabel(f'<a href="#" style="color:{ACCENT_GREEN};text-decoration:none;font-size:11px;">{link}</a>')
        lnk.setOpenExternalLinks(False)
        hl.addWidget(lnk)
        return w

    def _build_integrations_section(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(10)
        vl.addWidget(self._section_header("Integrations"))

        grid = QGridLayout()
        grid.setSpacing(8)
        for i, (name, color, abbr) in enumerate(self._INTEGRATIONS):
            cell = QWidget()
            cl = QVBoxLayout(cell)
            cl.setContentsMargins(0, 0, 0, 0)
            cl.setSpacing(3)
            cl.setAlignment(Qt.AlignmentFlag.AlignCenter)

            icon_lbl = QLabel(abbr)
            icon_lbl.setFixedSize(38, 38)
            icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            if name == "+ Add":
                icon_lbl.setStyleSheet(
                    f"background: {BG_PRIMARY}; color: {TEXT_SEC};"
                    f"border: 1px dashed {BORDER}; border-radius: 10px;"
                    f"font-size: 18px; font-weight: bold;"
                )
            else:
                icon_lbl.setStyleSheet(
                    f"background: {color}22; color: {color};"
                    f"border-radius: 10px; font-size: 12px; font-weight: bold;"
                )
            cl.addWidget(icon_lbl, 0, Qt.AlignmentFlag.AlignCenter)

            name_lbl = QLabel(name)
            name_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 9px;")
            name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            cl.addWidget(name_lbl)

            grid.addWidget(cell, i // 4, i % 4)

        vl.addLayout(grid)
        return w

    def _build_tasks_section(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(8)
        vl.addWidget(self._section_header("Today's Tasks"))

        tasks = [
            (False, "Team Standup",        "10:00 AM"),
            (False, "Review Marketing Plan","1:00 PM"),
            (True,  "Client Presentation",  "3:30 PM"),
        ]
        for done, label, time in tasks:
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(8)

            dot = QLabel("✓" if done else "○")
            dot.setFixedSize(20, 20)
            dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
            dot.setStyleSheet(
                f"color: {ACCENT_GREEN}; font-size: 11px; font-weight: bold;"
                if done else
                f"color: {TEXT_SEC}; font-size: 14px;"
            )
            rl.addWidget(dot)

            task_lbl = QLabel(label)
            if done:
                task_lbl.setStyleSheet(
                    f"color: {TEXT_SEC}; font-size: 12px; text-decoration: line-through;"
                )
            else:
                task_lbl.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 12px;")
            rl.addWidget(task_lbl, 1)

            time_lbl = QLabel(time)
            time_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px;")
            rl.addWidget(time_lbl)
            vl.addWidget(row)

        return w

    def _build_productivity_section(self) -> QWidget:
        w = QWidget()
        vl = QVBoxLayout(w)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(10)

        # header with dropdown
        hdr = QWidget()
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel("Productivity")
        lbl.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 700;")
        hl.addWidget(lbl)
        hl.addStretch()
        combo = QComboBox()
        combo.addItems(["This Week", "This Month", "This Year"])
        combo.setStyleSheet(
            f"QComboBox {{ background: {BG_PRIMARY}; color: {TEXT_SEC};"
            f"border: 1px solid {BORDER}; border-radius: 6px; padding: 2px 8px;"
            f"font-size: 11px; }}"
            f"QComboBox::drop-down {{ border: none; width: 16px; }}"
            f"QComboBox QAbstractItemView {{ background: {BG_PRIMARY}; color: {TEXT_PRIMARY};"
            f"border: 1px solid {BORDER}; }}"
        )
        combo.setFixedWidth(90)
        hl.addWidget(combo)
        vl.addWidget(hdr)

        # ring + stats
        body = QHBoxLayout()
        body.setSpacing(14)
        body.addWidget(RingWidget(87))

        stats = QVBoxLayout()
        stats.setSpacing(8)
        for label, value in [
            ("Tasks Completed", "24"),
            ("Focus Time",      "18h 45m"),
            ("Goals Achieved",  "6"),
        ]:
            sl = QVBoxLayout()
            sl.setSpacing(1)
            vl2 = QLabel(label)
            vl2.setStyleSheet(f"color: {TEXT_SEC}; font-size: 10px;")
            vv = QLabel(value)
            vv.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 14px; font-weight: 700;")
            sl.addWidget(vl2)
            sl.addWidget(vv)
            sw = QWidget()
            sw.setLayout(sl)
            stats.addWidget(sw)

        body.addLayout(stats, 1)
        vl.addLayout(body)
        return w

    # ── view switching ────────────────────────────────────────────────────────
    def _switch_to_chat(self):
        self._stack.setCurrentWidget(self._chat_page)
        for k, btn in self._nav_btns.items():
            btn.setStyleSheet(self._nav_style(active=False))

    def _switch_to_home(self):
        self._stack.setCurrentWidget(self._home_page)
        self._nav_btns["chat"].setStyleSheet(self._nav_style(active=True))

    # ── conversation management ───────────────────────────────────────────────
    def _new_conversation(self):
        conv = DB.new_conversation()
        self._conversation_id = conv.id
        self._messages = []
        self._pending_bubble = None
        self._pending_text = ""
        self._conv_title.setText("New Conversation")
        while self._msg_vl.count() > 1:
            item = self._msg_vl.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._switch_to_chat()
        self._input.setFocus()

    def _load_conversation(self, item: QListWidgetItem):
        conv_id = item.data(Qt.ItemDataRole.UserRole)
        if conv_id == self._conversation_id:
            return
        while self._msg_vl.count() > 1:
            w = self._msg_vl.takeAt(0)
            if w.widget():
                w.widget().deleteLater()
        self._conversation_id = conv_id
        self._messages = []
        msgs = DB.get_messages(conv_id)
        for m in msgs:
            if m["role"] in ("user", "assistant"):
                self._messages.append(AIMessage(m["role"], m["content"]))
                bubble = MessageBubble(m["role"], m["content"], m["created_at"])
                bubble.copy_requested.connect(self._copy_text)
                self._msg_vl.insertWidget(self._msg_vl.count() - 1, bubble)
        self._conv_title.setText(item.text())
        self._switch_to_chat()
        QTimer.singleShot(50, self._scroll_to_bottom)

    # ── messaging (all original logic preserved) ──────────────────────────────
    def _send_message(self):
        text = self._input.toPlainText().strip()
        if not text and not self._attached_file:
            return
        self._send_btn.setEnabled(False)
        self._input.clear()
        self._switch_to_chat()
        self._do_send(text)

    def _do_send(self, text: str, prepend: str = ""):
        full_text = prepend + text if prepend else text
        attachment_name = None
        file_context = ""

        if self._attached_file:
            path = self._attached_file
            self._clear_attachment()
            attachment_name = Path(path).name
            suffix = Path(path).suffix.lower()
            if suffix in (".png", ".jpg", ".jpeg", ".gif", ".webp"):
                try:
                    b64, mime = image_to_base64(path)
                    file_context = f"\n[Image attached: {attachment_name}]"
                except Exception as e:
                    file_context = f"\n[Image error: {e}]"
            else:
                content, err = extract_text(path)
                file_context = f"\n[File error: {err}]" if err else f"\n\n---\n{content[:8000]}\n---"

        display_text = full_text or f"[{attachment_name}]"
        self._add_user_bubble(display_text, attachment_name)

        ai_msg_content = full_text + file_context
        self._messages.append(AIMessage("user", ai_msg_content))

        if self._conversation_id:
            DB.add_message(self._conversation_id, "user", display_text, attachment_name)
            if len(self._messages) == 1:
                title = DB.auto_title(self._conversation_id, display_text)
                self._conv_title.setText(title)

        self._start_stream()

    def _add_user_bubble(self, text: str, attachment: Optional[str] = None):
        label = text
        if attachment:
            label = f"📎 {attachment}\n{text}" if text else f"📎 {attachment}"
        bubble = MessageBubble("user", label)
        bubble.copy_requested.connect(self._copy_text)
        self._msg_vl.insertWidget(self._msg_vl.count() - 1, bubble)
        QTimer.singleShot(50, self._scroll_to_bottom)

    def _start_stream(self):
        self._set_status("Thinking…", thinking=True)
        self._pending_text = ""
        self._pending_bubble = MessageBubble("assistant", "▌")
        self._pending_bubble.copy_requested.connect(self._copy_text)
        self._msg_vl.insertWidget(self._msg_vl.count() - 1, self._pending_bubble)
        QTimer.singleShot(50, self._scroll_to_bottom)

        worker = StreamWorker(list(self._messages))
        thread = QThread()
        worker.moveToThread(thread)
        worker.chunk_received.connect(self._on_chunk)
        worker.finished.connect(self._on_stream_done)
        worker.error.connect(self._on_stream_error)
        thread.started.connect(worker.run)
        thread.start()
        self._stream_worker = worker
        self._stream_thread = thread

    def _on_chunk(self, chunk: str):
        self._pending_text += chunk
        if self._pending_bubble:
            self._pending_bubble.update_content(self._pending_text + "▌")
        QTimer.singleShot(0, self._scroll_to_bottom)

    def _on_stream_done(self, full_response: str):
        self._pending_text = full_response
        if self._pending_bubble:
            self._pending_bubble.update_content(full_response)
        self._messages.append(AIMessage("assistant", full_response))
        if self._conversation_id:
            DB.add_message(self._conversation_id, "assistant", full_response)
        self._pending_bubble = None
        self._set_status("Ready")
        self._send_btn.setEnabled(True)
        QTimer.singleShot(50, self._scroll_to_bottom)
        self._cleanup_thread()
        cfg = Config()
        if cfg.get("voice_enabled") and self._voice_manager:
            self._voice_manager.speak(full_response)

    def _on_stream_error(self, error: str):
        if self._pending_bubble:
            self._pending_bubble.update_content(f"[Error] {error}")
        self._set_status("Error", error=True)
        self._send_btn.setEnabled(True)
        QTimer.singleShot(2000, lambda: self._set_status("Ready"))
        self._cleanup_thread()

    def _cleanup_thread(self):
        if self._stream_thread:
            self._stream_thread.quit()
            self._stream_thread.wait(2000)
            self._stream_thread = None
            self._stream_worker = None

    # ── quick actions ─────────────────────────────────────────────────────────
    def _show_quick_actions(self):
        if self._quick_actions is None:
            self._quick_actions = QuickActionsPanel()
            self._quick_actions.action_selected.connect(self._handle_quick_action)
        btn = self.sender()
        if btn:
            gpos = btn.mapToGlobal(QPoint(0, -200))
            self._quick_actions.move(gpos)
        self._quick_actions.show()

    def _handle_quick_action(self, action_id: str, label: str):
        if action_id == "screenshot":
            self._capture_screen()
        elif action_id == "voice":
            self._toggle_voice()
        elif action_id == "document":
            self._attach_file()
        else:
            prompt = self._ACTION_PROMPTS.get(action_id, "")
            if prompt:
                self._input.setPlainText(prompt)
            self._switch_to_chat()
            self._input.setFocus()

    # ── attachments & screenshot ──────────────────────────────────────────────
    def _attach_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Attach File", "",
            "All Supported (*.pdf *.docx *.txt *.csv *.xlsx *.png *.jpg *.jpeg *.gif *.webp)"
        )
        if path:
            self._attached_file = path
            self._attach_label.setText(f"📎 {Path(path).name}")
            self._attach_bar.show()
            self._switch_to_chat()

    def _clear_attachment(self):
        self._attached_file = None
        self._attach_bar.hide()
        self._attach_label.setText("")

    def _capture_screen(self):
        self.hide()
        QTimer.singleShot(600, self._do_capture)

    def _do_capture(self):
        png = capture_fullscreen()
        self.show()
        if png:
            import tempfile
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
                f.write(png)
                tmp_path = f.name
            self._attached_file = tmp_path
            self._attach_label.setText("🖥 Screenshot captured")
            self._attach_bar.show()
            self._input.setPlainText("Please analyse this screenshot and explain what you see.")
            self._switch_to_chat()
        else:
            self._set_status("Screenshot failed", error=True)
            QTimer.singleShot(2000, lambda: self._set_status("Ready"))

    # ── voice ────────────────────────────────────────────────────────────────
    def _toggle_voice(self):
        if self._voice_manager is None:
            from features.voice import VoiceManager
            self._voice_manager = VoiceManager()
        if self._recording:
            self._voice_manager.stop_listening()
            self._recording = False
            self._voice_btn.setStyleSheet(
                f"QToolButton {{ background: transparent; border: none; color: {TEXT_SEC};"
                f"font-size: 15px; padding: 3px 6px; border-radius: 6px; }}"
            )
            self._set_status("Ready")
        else:
            self._recording = True
            self._voice_btn.setStyleSheet(
                f"QToolButton {{ background: transparent; border: none; color: {ERROR_RED};"
                f"font-size: 15px; padding: 3px 6px; border-radius: 6px; }}"
            )
            self._set_status("Listening…")
            self._voice_manager.start_listening(
                on_result=self._on_voice_result,
                on_error=self._on_voice_error,
            )

    def _on_voice_result(self, text: str):
        self._recording = False
        self._voice_btn.setStyleSheet("")
        self._input.setPlainText(text)
        self._set_status("Ready")

    def _on_voice_error(self, error: str):
        self._recording = False
        self._voice_btn.setStyleSheet("")
        self._set_status(error[:40], error=True)
        QTimer.singleShot(3000, lambda: self._set_status("Ready"))

    # ── helpers ───────────────────────────────────────────────────────────────
    def _set_status(self, text: str, thinking: bool = False, error: bool = False):
        self._status_label.setText(text)
        color = ERROR_RED if error else (WARNING if thinking else ACCENT_GREEN)
        self._status_dot.setStyleSheet(f"color: {color}; font-size: 9px;")

    def _scroll_to_bottom(self):
        sb = self._scroll.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _copy_text(self, text: str):
        QApplication.clipboard().setText(text)

    @staticmethod
    def _win_btn_style(close: bool = False) -> str:
        hover_bg = f"{ERROR_RED}30" if close else f"{BORDER}"
        hover_color = ERROR_RED if close else TEXT_PRIMARY
        return (
            f"QToolButton {{ background: transparent; border: none; color: {TEXT_SEC};"
            f"font-size: 16px; padding: 2px 8px; border-radius: 6px; }}"
            f"QToolButton:hover {{ background: {hover_bg}; color: {hover_color}; }}"
        )

    # ── drag ─────────────────────────────────────────────────────────────────
    def _header_mouse_press(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def _header_mouse_move(self, event):
        if self._drag_pos and event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def _header_mouse_release(self, event):
        self._drag_pos = None

    # ── key / events ─────────────────────────────────────────────────────────
    def eventFilter(self, obj, event):
        from PySide6.QtCore import QEvent
        if obj == self._input and event.type() == QEvent.Type.KeyPress:
            from PySide6.QtGui import QKeyEvent
            ke: QKeyEvent = event
            if ke.key() == Qt.Key.Key_Return and not (ke.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                self._send_message()
                return True
        return super().eventFilter(obj, event)

    def set_initial_prompt(self, prompt: str):
        self._input.setPlainText(prompt)
        self._switch_to_chat()
        self._input.setFocus()

    def closeEvent(self, event):
        self.closed.emit()
        event.accept()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)

    def _apply_theme(self):
        """Called by app.py after settings save — no-op; styles are inline."""
        pass

    # stubs kept for compatibility with app.py
    def _refresh_conversation_list(self):
        pass

    def _filter_conversations(self, text: str):
        pass

    def _conv_context_menu(self, pos):
        pass

    def _toggle_sidebar(self):
        pass

    def _minimize(self):
        self.showMinimized()
