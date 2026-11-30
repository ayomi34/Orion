"""Application configuration and constants."""

import os
import json
from pathlib import Path

APP_NAME = "Orion"
APP_VERSION = "1.0.0"
APP_DIR = Path(os.environ.get("APPDATA", Path.home())) / "Orion"
DB_PATH = APP_DIR / "assistant.db"
CONFIG_PATH = APP_DIR / "config.json"
LOGS_PATH = APP_DIR / "logs"

# Ensure directories exist
APP_DIR.mkdir(parents=True, exist_ok=True)
LOGS_PATH.mkdir(parents=True, exist_ok=True)

# Default settings
DEFAULT_CONFIG = {
    "ai_provider": "openai",
    "ai_model": "gpt-4o-mini",
    "widget_x": 50,
    "widget_y": 200,
    "widget_size": "medium",
    "theme": "dark",
    "transparency": 0.95,
    "always_on_top": True,
    "start_with_windows": False,
    "voice_enabled": True,
    "voice_speed": 150,
    "voice_volume": 0.9,
    "hotkey_toggle": "ctrl+shift+space",
    "hotkey_chat": "ctrl+shift+a",
    "hotkey_voice": "ctrl+shift+v",
    "assistant_name": "Orion",
    "stream_responses": True,
}

# Color theme
DARK_THEME = {
    "bg_primary": "#0A0E1A",
    "bg_secondary": "#111827",
    "bg_tertiary": "#1A2235",
    "bg_input": "#1E2D40",
    "accent": "#00C896",
    "accent_hover": "#00E5AD",
    "accent_dim": "#00C89630",
    "text_primary": "#F0F4FF",
    "text_secondary": "#8899AA",
    "text_muted": "#4A5568",
    "border": "#1E3A5F",
    "border_light": "#2A4A6F",
    "user_bubble": "#0D2137",
    "ai_bubble": "#111827",
    "shadow": "rgba(0,0,0,0.6)",
    "error": "#FF4D6D",
    "success": "#00C896",
    "warning": "#FFB347",
}

LIGHT_THEME = {
    "bg_primary": "#F8FAFF",
    "bg_secondary": "#FFFFFF",
    "bg_tertiary": "#EEF2FF",
    "bg_input": "#F0F4FF",
    "accent": "#00A87A",
    "accent_hover": "#00C896",
    "accent_dim": "#00C89620",
    "text_primary": "#0A1628",
    "text_secondary": "#4A5568",
    "text_muted": "#8899AA",
    "border": "#D0DCF0",
    "border_light": "#E0E8F8",
    "user_bubble": "#E8F4FF",
    "ai_bubble": "#FFFFFF",
    "shadow": "rgba(0,0,0,0.12)",
    "error": "#E53E3E",
    "success": "#00A87A",
    "warning": "#D97706",
}


class Config:
    _instance = None
    _data: dict = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load()
        return cls._instance

    def _load(self):
        if CONFIG_PATH.exists():
            try:
                with open(CONFIG_PATH, "r") as f:
                    saved = json.load(f)
                self._data = {**DEFAULT_CONFIG, **saved}
            except Exception:
                self._data = dict(DEFAULT_CONFIG)
        else:
            self._data = dict(DEFAULT_CONFIG)

    def save(self):
        with open(CONFIG_PATH, "w") as f:
            json.dump(self._data, f, indent=2)

    def get(self, key: str, default=None):
        return self._data.get(key, default)

    def set(self, key: str, value):
        self._data[key] = value
        self.save()

    def theme(self) -> dict:
        return DARK_THEME if self._data.get("theme") == "dark" else LIGHT_THEME

    def all(self) -> dict:
        return dict(self._data)
