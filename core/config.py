"""Application configuration and constants."""

import os
import json
from pathlib import Path

APP_NAME = "Orion"
APP_VERSION = "2.0.0"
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
    "assistant_name": "Orion",
    "stream_responses": True,
    "voice_speed": 150,
    "voice_volume": 0.9,
    "color_output": True,
    "speak_responses": False,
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

    def all(self) -> dict:
        return dict(self._data)
