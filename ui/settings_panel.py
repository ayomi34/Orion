"""Settings panel."""

from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QLineEdit, QSlider, QCheckBox, QTabWidget,
    QFrame, QScrollArea, QToolButton, QSpacerItem, QSizePolicy,
    QFormLayout, QMessageBox,
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QCursor, QFont

from core.config import Config
from utils.credentials import save_api_key, get_api_key, delete_api_key

OPENAI_MODELS = [
    "gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-4",
    "gpt-3.5-turbo",
]
GEMINI_MODELS = [
    "gemini-1.5-pro", "gemini-1.5-flash", "gemini-1.0-pro",
]
OPENROUTER_MODELS = [
    "openai/gpt-4o", "openai/gpt-4o-mini",
    "anthropic/claude-3.5-sonnet",
    "google/gemini-pro-1.5",
    "meta-llama/llama-3.1-70b-instruct",
    "mistralai/mistral-nemo",
]


class SettingsPanel(QWidget):
    settings_saved = Signal()
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.resize(480, 580)
        self._build_ui()
        self._apply_theme()
        self._load_values()

    def _build_ui(self):
        cfg = Config()
        t = cfg.theme()

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        self._container = QFrame()
        self._container.setObjectName("settingsContainer")
        root.addWidget(self._container)

        vl = QVBoxLayout(self._container)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(0)

        # Header
        header = QWidget()
        header.setObjectName("settingsHeader")
        header.setFixedHeight(48)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(16, 0, 10, 0)

        title = QLabel("Settings")
        title.setStyleSheet(
            f"color: {t['text_primary']}; font-size: 15px; font-weight: 700;"
        )
        hl.addWidget(title)
        hl.addStretch()

        close_btn = QToolButton()
        close_btn.setText("×")
        close_btn.setObjectName("settingsCloseBtn")
        close_btn.clicked.connect(self.hide)
        hl.addWidget(close_btn)
        vl.addWidget(header)

        # Tabs
        self._tabs = QTabWidget()
        self._tabs.setObjectName("settingsTabs")
        vl.addWidget(self._tabs, 1)

        self._tabs.addTab(self._build_ai_tab(), "AI Provider")
        self._tabs.addTab(self._build_appearance_tab(), "Appearance")
        self._tabs.addTab(self._build_voice_tab(), "Voice")
        self._tabs.addTab(self._build_shortcuts_tab(), "Shortcuts")
        self._tabs.addTab(self._build_advanced_tab(), "Advanced")

        # Save button
        save_btn = QPushButton("Save Settings")
        save_btn.setObjectName("saveBtn")
        save_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        save_btn.clicked.connect(self._save)
        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(16, 8, 16, 16)
        btn_row.addStretch()
        btn_row.addWidget(save_btn)
        vl.addLayout(btn_row)

        # Drag
        self._drag_pos = None
        header.mousePressEvent = self._hdr_press
        header.mouseMoveEvent = self._hdr_move

    def _scroll_tab(self, widget):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(widget)
        scroll.setFrameStyle(0)
        return scroll

    def _build_ai_tab(self):
        w = QWidget()
        fl = QFormLayout(w)
        fl.setContentsMargins(16, 16, 16, 16)
        fl.setSpacing(12)

        self._provider_combo = QComboBox()
        self._provider_combo.addItems(["openai", "gemini", "openrouter"])
        self._provider_combo.currentTextChanged.connect(self._on_provider_changed)
        fl.addRow("AI Provider:", self._provider_combo)

        self._model_combo = QComboBox()
        self._model_combo.setEditable(True)
        fl.addRow("Model:", self._model_combo)

        self._api_key_edit = QLineEdit()
        self._api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._api_key_edit.setPlaceholderText("Enter API key…")
        fl.addRow("API Key:", self._api_key_edit)

        show_key_btn = QPushButton("Show / Hide")
        show_key_btn.setObjectName("minorBtn")
        show_key_btn.clicked.connect(self._toggle_key_visibility)
        fl.addRow("", show_key_btn)

        test_btn = QPushButton("Test Connection")
        test_btn.setObjectName("minorBtn")
        test_btn.clicked.connect(self._test_connection)
        fl.addRow("", test_btn)

        self._test_result = QLabel()
        fl.addRow("", self._test_result)

        return self._scroll_tab(w)

    def _build_appearance_tab(self):
        w = QWidget()
        fl = QFormLayout(w)
        fl.setContentsMargins(16, 16, 16, 16)
        fl.setSpacing(12)

        self._theme_combo = QComboBox()
        self._theme_combo.addItems(["dark", "light"])
        fl.addRow("Theme:", self._theme_combo)

        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("Orion")
        fl.addRow("Assistant Name:", self._name_edit)

        self._transparency_slider = QSlider(Qt.Orientation.Horizontal)
        self._transparency_slider.setRange(50, 100)
        fl.addRow("Transparency:", self._transparency_slider)

        self._always_on_top_cb = QCheckBox("Always on top")
        fl.addRow("", self._always_on_top_cb)

        self._stream_cb = QCheckBox("Stream AI responses")
        fl.addRow("", self._stream_cb)

        return self._scroll_tab(w)

    def _build_voice_tab(self):
        w = QWidget()
        fl = QFormLayout(w)
        fl.setContentsMargins(16, 16, 16, 16)
        fl.setSpacing(12)

        self._voice_enabled_cb = QCheckBox("Enable voice responses (TTS)")
        fl.addRow("", self._voice_enabled_cb)

        self._voice_speed_slider = QSlider(Qt.Orientation.Horizontal)
        self._voice_speed_slider.setRange(50, 300)
        self._voice_speed_label = QLabel("150 wpm")
        self._voice_speed_slider.valueChanged.connect(
            lambda v: self._voice_speed_label.setText(f"{v} wpm")
        )
        row = QHBoxLayout()
        row.addWidget(self._voice_speed_slider)
        row.addWidget(self._voice_speed_label)
        row_w = QWidget()
        row_w.setLayout(row)
        fl.addRow("Speech Speed:", row_w)

        self._voice_volume_slider = QSlider(Qt.Orientation.Horizontal)
        self._voice_volume_slider.setRange(0, 100)
        fl.addRow("Volume:", self._voice_volume_slider)

        return self._scroll_tab(w)

    def _build_shortcuts_tab(self):
        w = QWidget()
        fl = QFormLayout(w)
        fl.setContentsMargins(16, 16, 16, 16)
        fl.setSpacing(12)

        fl.addRow(QLabel("Keyboard shortcuts (read-only in this version):"))

        for label, default in [
            ("Toggle Assistant", "Ctrl+Shift+Space"),
            ("Open Chat", "Ctrl+Shift+A"),
            ("Voice Input", "Ctrl+Shift+V"),
            ("Close Panel", "Escape"),
        ]:
            le = QLineEdit(default)
            le.setReadOnly(True)
            fl.addRow(label + ":", le)

        return self._scroll_tab(w)

    def _build_advanced_tab(self):
        w = QWidget()
        fl = QFormLayout(w)
        fl.setContentsMargins(16, 16, 16, 16)
        fl.setSpacing(12)

        self._start_with_windows_cb = QCheckBox("Start with Windows")
        fl.addRow("", self._start_with_windows_cb)

        clear_history_btn = QPushButton("Clear All Conversation History")
        clear_history_btn.setObjectName("dangerBtn")
        clear_history_btn.clicked.connect(self._clear_history)
        fl.addRow("", clear_history_btn)

        return self._scroll_tab(w)

    def _apply_theme(self):
        cfg = Config()
        t = cfg.theme()
        self.setStyleSheet(f"""
            QFrame#settingsContainer {{
                background: {t['bg_primary']};
                border: 1px solid {t['border']};
                border-radius: 14px;
            }}
            QWidget#settingsHeader {{
                background: {t['bg_secondary']};
                border-top-left-radius: 14px;
                border-top-right-radius: 14px;
                border-bottom: 1px solid {t['border']};
            }}
            QTabWidget#settingsTabs::pane {{
                border: none;
                background: {t['bg_primary']};
            }}
            QTabBar::tab {{
                background: transparent;
                color: {t['text_secondary']};
                padding: 8px 14px;
                font-size: 12px;
                border-bottom: 2px solid transparent;
            }}
            QTabBar::tab:selected {{
                color: {t['accent']};
                border-bottom: 2px solid {t['accent']};
            }}
            QLabel {{
                color: {t['text_primary']};
                font-size: 13px;
            }}
            QLineEdit, QComboBox {{
                background: {t['bg_input']};
                color: {t['text_primary']};
                border: 1px solid {t['border']};
                border-radius: 8px;
                padding: 7px 10px;
                font-size: 13px;
            }}
            QComboBox::drop-down {{
                border: none;
                width: 24px;
            }}
            QComboBox QAbstractItemView {{
                background: {t['bg_secondary']};
                color: {t['text_primary']};
                border: 1px solid {t['border']};
                selection-background-color: {t['accent_dim']};
            }}
            QSlider::groove:horizontal {{
                height: 4px;
                background: {t['border']};
                border-radius: 2px;
            }}
            QSlider::handle:horizontal {{
                width: 14px; height: 14px;
                background: {t['accent']};
                border-radius: 7px;
                margin: -5px 0;
            }}
            QCheckBox {{
                color: {t['text_primary']};
                font-size: 13px;
                spacing: 8px;
            }}
            QCheckBox::indicator {{
                width: 16px; height: 16px;
                border-radius: 4px;
                border: 1px solid {t['border_light']};
                background: {t['bg_input']};
            }}
            QCheckBox::indicator:checked {{
                background: {t['accent']};
                border-color: {t['accent']};
            }}
            QPushButton#saveBtn {{
                background: {t['accent']};
                color: white;
                border: none;
                border-radius: 8px;
                padding: 9px 24px;
                font-size: 13px;
                font-weight: 600;
            }}
            QPushButton#saveBtn:hover {{ background: {t['accent_hover']}; }}
            QPushButton#minorBtn {{
                background: {t['bg_tertiary']};
                color: {t['text_primary']};
                border: 1px solid {t['border']};
                border-radius: 7px;
                padding: 7px 14px;
                font-size: 12px;
            }}
            QPushButton#minorBtn:hover {{ background: {t['bg_input']}; }}
            QPushButton#dangerBtn {{
                background: transparent;
                color: {t['error']};
                border: 1px solid {t['error']}50;
                border-radius: 7px;
                padding: 7px 14px;
                font-size: 12px;
            }}
            QPushButton#dangerBtn:hover {{ background: {t['error']}15; }}
            QToolButton#settingsCloseBtn {{
                background: transparent;
                border: none;
                color: {t['text_secondary']};
                font-size: 18px;
                padding: 2px 8px;
                border-radius: 6px;
            }}
            QToolButton#settingsCloseBtn:hover {{
                background: {t['error']}25;
                color: {t['error']};
            }}
            QScrollArea {{ background: transparent; border: none; }}
            QScrollBar:vertical {{
                width: 4px; background: transparent;
            }}
            QScrollBar::handle:vertical {{
                background: {t['border_light']}; border-radius: 2px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)

    def _load_values(self):
        cfg = Config()
        # AI
        idx = self._provider_combo.findText(cfg.get("ai_provider", "openai"))
        if idx >= 0:
            self._provider_combo.setCurrentIndex(idx)
        self._on_provider_changed(cfg.get("ai_provider", "openai"))
        model = cfg.get("ai_model", "")
        idx2 = self._model_combo.findText(model)
        if idx2 >= 0:
            self._model_combo.setCurrentIndex(idx2)
        else:
            self._model_combo.setCurrentText(model)

        # API key
        key = get_api_key(cfg.get("ai_provider", "openai"))
        if key:
            self._api_key_edit.setText(key)

        # Appearance
        idx3 = self._theme_combo.findText(cfg.get("theme", "dark"))
        self._theme_combo.setCurrentIndex(max(0, idx3))
        self._name_edit.setText(cfg.get("assistant_name", "Orion"))
        self._transparency_slider.setValue(int(cfg.get("transparency", 0.95) * 100))
        self._always_on_top_cb.setChecked(cfg.get("always_on_top", True))
        self._stream_cb.setChecked(cfg.get("stream_responses", True))

        # Voice
        self._voice_enabled_cb.setChecked(cfg.get("voice_enabled", True))
        self._voice_speed_slider.setValue(cfg.get("voice_speed", 150))
        self._voice_volume_slider.setValue(int(cfg.get("voice_volume", 0.9) * 100))

        # Advanced
        self._start_with_windows_cb.setChecked(cfg.get("start_with_windows", False))

    def _on_provider_changed(self, provider: str):
        self._model_combo.clear()
        if provider == "openai":
            self._model_combo.addItems(OPENAI_MODELS)
        elif provider == "gemini":
            self._model_combo.addItems(GEMINI_MODELS)
        elif provider == "openrouter":
            self._model_combo.addItems(OPENROUTER_MODELS)
        # Reload key for selected provider
        key = get_api_key(provider)
        self._api_key_edit.setText(key or "")

    def _toggle_key_visibility(self):
        if self._api_key_edit.echoMode() == QLineEdit.EchoMode.Password:
            self._api_key_edit.setEchoMode(QLineEdit.EchoMode.Normal)
        else:
            self._api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)

    def _test_connection(self):
        import asyncio, threading
        cfg = Config()
        provider = self._provider_combo.currentText()
        model = self._model_combo.currentText()
        api_key = self._api_key_edit.text().strip()
        if not api_key:
            self._test_result.setText("⚠ No API key entered.")
            self._test_result.setStyleSheet("color: orange;")
            return
        self._test_result.setText("Testing…")
        self._test_result.setStyleSheet("color: gray;")

        # Save temporarily and test
        save_api_key(provider, api_key)

        def _run():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                from ai.provider import build_provider as _bp, AIMessage as _AIM
                from core.config import Config as _C
                _C().set("ai_provider", provider)
                _C().set("ai_model", model)
                prov = _bp()
                result = loop.run_until_complete(
                    prov.chat([_AIM("user", "Say OK")], system_prompt="Reply with just 'OK'.")
                )
                self._test_result.setText(f"✓ Connected: {result[:60]}")
                self._test_result.setStyleSheet("color: #00C896;")
            except Exception as e:
                self._test_result.setText(f"✗ {str(e)[:80]}")
                self._test_result.setStyleSheet("color: red;")
            finally:
                loop.close()

        threading.Thread(target=_run, daemon=True).start()

    def _save(self):
        cfg = Config()
        provider = self._provider_combo.currentText()
        model = self._model_combo.currentText()
        api_key = self._api_key_edit.text().strip()

        cfg.set("ai_provider", provider)
        cfg.set("ai_model", model)
        cfg.set("theme", self._theme_combo.currentText())
        cfg.set("assistant_name", self._name_edit.text().strip() or "Orion")
        cfg.set("transparency", self._transparency_slider.value() / 100.0)
        cfg.set("always_on_top", self._always_on_top_cb.isChecked())
        cfg.set("stream_responses", self._stream_cb.isChecked())
        cfg.set("voice_enabled", self._voice_enabled_cb.isChecked())
        cfg.set("voice_speed", self._voice_speed_slider.value())
        cfg.set("voice_volume", self._voice_volume_slider.value() / 100.0)
        cfg.set("start_with_windows", self._start_with_windows_cb.isChecked())

        if api_key:
            save_api_key(provider, api_key)

        if cfg.get("start_with_windows"):
            try:
                from utils.startup import enable_startup
                enable_startup()
            except Exception:
                pass
        else:
            try:
                from utils.startup import disable_startup
                disable_startup()
            except Exception:
                pass

        self.settings_saved.emit()
        self.hide()

    def _clear_history(self):
        reply = QMessageBox.question(
            self, "Clear History",
            "Delete all conversation history? This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            convs = __import__("core.database", fromlist=["DB"]).DB.list_conversations()
            for c in convs:
                __import__("core.database", fromlist=["DB"]).DB.delete_conversation(c["id"])

    def _hdr_press(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def _hdr_move(self, event):
        if self._drag_pos and event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)
