"""Global keyboard shortcuts using pynput."""

from __future__ import annotations
import threading
from typing import Callable, Dict
from core.config import Config


class HotkeyManager:
    """
    Listens for global hotkeys in a background thread.
    Uses pynput so it works even when the app doesn't have focus.
    """

    def __init__(self):
        self._callbacks: Dict[str, Callable] = {}
        self._listener = None
        self._running = False

    def register(self, action: str, callback: Callable):
        self._callbacks[action] = callback

    def start(self):
        cfg = Config()
        hotkey_map = {
            cfg.get("hotkey_toggle", "<ctrl>+<shift>+<space>"): "toggle",
            cfg.get("hotkey_chat", "<ctrl>+<shift>+a"): "chat",
            cfg.get("hotkey_voice", "<ctrl>+<shift>+v"): "voice",
        }

        # Normalise hotkey strings from config
        def _normalise(hk: str) -> str:
            return hk.replace("ctrl", "<ctrl>").replace("shift", "<shift>") \
                     .replace("space", "<space>").replace("alt", "<alt>") \
                     .replace("++", "+").strip("+")

        normalised = {_normalise(k): v for k, v in hotkey_map.items()}

        def _on_activate(action: str):
            cb = self._callbacks.get(action)
            if cb:
                try:
                    cb()
                except Exception as e:
                    print(f"[hotkeys] Error in {action}: {e}")

        try:
            from pynput import keyboard as kb

            def _make_handler(action):
                return lambda: _on_activate(action)

            hotkeys_dict = {hk: _make_handler(action) for hk, action in normalised.items()}
            self._listener = kb.GlobalHotKeys(hotkeys_dict)
            self._running = True
            t = threading.Thread(target=self._listener.run, daemon=True)
            t.start()
        except ImportError:
            print("[hotkeys] pynput not installed — global hotkeys disabled.")
        except Exception as e:
            print(f"[hotkeys] Failed to start: {e}")

    def stop(self):
        try:
            if self._listener:
                self._listener.stop()
        except Exception:
            pass
        self._running = False
