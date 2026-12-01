"""Global keyboard shortcuts — Windows RegisterHotKey via ctypes (stdlib only, no `pynput`)."""

from __future__ import annotations
import sys
import threading
from typing import Callable, Dict, Optional
from core.config import Config

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012

_VK_SPECIAL = {
    "space": 0x20, "enter": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74, "f6": 0x75,
    "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
}


def _parse_hotkey(hk: str):
    """'ctrl+shift+space' -> (modifiers, vk). Returns (0, None) if unparseable."""
    parts = [p.strip().lower() for p in hk.replace("<", "").replace(">", "").split("+") if p.strip()]
    mods = 0
    vk = None
    for p in parts:
        if p == "ctrl":
            mods |= MOD_CONTROL
        elif p == "shift":
            mods |= MOD_SHIFT
        elif p == "alt":
            mods |= MOD_ALT
        elif p == "win":
            mods |= MOD_WIN
        elif p in _VK_SPECIAL:
            vk = _VK_SPECIAL[p]
        elif len(p) == 1:
            vk = ord(p.upper())
    return mods, vk


class HotkeyManager:
    """
    Listens for global hotkeys in a background Windows thread using the
    native RegisterHotKey/GetMessage API, so it works even when the app
    doesn't have focus — with zero third-party dependencies.
    """

    def __init__(self):
        self._callbacks: Dict[str, Callable] = {}
        self._thread: Optional[threading.Thread] = None
        self._thread_id: Optional[int] = None
        self._running = False

    def register(self, action: str, callback: Callable):
        self._callbacks[action] = callback

    def start(self):
        if sys.platform != "win32":
            print("[hotkeys] Global hotkeys require Windows — disabled on this platform.")
            return

        cfg = Config()
        hotkey_map = {
            1: (cfg.get("hotkey_toggle", "ctrl+shift+space"), "toggle"),
            2: (cfg.get("hotkey_chat", "ctrl+shift+a"), "chat"),
            3: (cfg.get("hotkey_voice", "ctrl+shift+v"), "voice"),
        }
        self._running = True
        self._thread = threading.Thread(target=self._run, args=(hotkey_map,), daemon=True)
        self._thread.start()

    def _run(self, hotkey_map: dict):
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = kernel32.GetCurrentThreadId()

        registered_ids = []
        for hk_id, (hk_str, action) in hotkey_map.items():
            mods, vk = _parse_hotkey(hk_str)
            if vk is None:
                print(f"[hotkeys] Could not parse hotkey '{hk_str}' for '{action}'")
                continue
            if user32.RegisterHotKey(None, hk_id, mods, vk):
                registered_ids.append(hk_id)
            else:
                print(f"[hotkeys] Failed to register '{hk_str}' for '{action}' (already in use?)")

        class MSG(ctypes.Structure):
            _fields_ = [
                ("hwnd", wintypes.HWND),
                ("message", wintypes.UINT),
                ("wParam", wintypes.WPARAM),
                ("lParam", wintypes.LPARAM),
                ("time", wintypes.DWORD),
                ("pt_x", wintypes.LONG),
                ("pt_y", wintypes.LONG),
            ]

        msg = MSG()
        try:
            while self._running:
                ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if ret <= 0:
                    break
                if msg.message == WM_HOTKEY:
                    hk_id = msg.wParam
                    action = hotkey_map.get(hk_id, (None, None))[1]
                    cb = self._callbacks.get(action)
                    if cb:
                        try:
                            cb()
                        except Exception as e:
                            print(f"[hotkeys] Error in {action}: {e}")
        finally:
            for hk_id in registered_ids:
                user32.UnregisterHotKey(None, hk_id)

    def stop(self):
        self._running = False
        if sys.platform == "win32" and self._thread_id:
            try:
                import ctypes
                ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            except Exception:
                pass
