"""Windows startup registry integration."""

import sys
import os


def _get_reg_key():
    try:
        import winreg
        return winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_ALL_ACCESS,
        )
    except ImportError:
        return None
    except Exception:
        return None


APP_REG_NAME = "Orion"


def enable_startup():
    try:
        import winreg
        key = _get_reg_key()
        if key is None:
            return
        exe = sys.executable
        if getattr(sys, "frozen", False):
            exe = sys.executable
        else:
            script = os.path.abspath(sys.argv[0])
            exe = f'"{sys.executable}" "{script}"'
        winreg.SetValueEx(key, APP_REG_NAME, 0, winreg.REG_SZ, exe)
        winreg.CloseKey(key)
    except Exception as e:
        print(f"[startup] enable failed: {e}")


def disable_startup():
    try:
        import winreg
        key = _get_reg_key()
        if key is None:
            return
        try:
            winreg.DeleteValue(key, APP_REG_NAME)
        except FileNotFoundError:
            pass
        winreg.CloseKey(key)
    except Exception as e:
        print(f"[startup] disable failed: {e}")


def is_startup_enabled() -> bool:
    try:
        import winreg
        key = _get_reg_key()
        if key is None:
            return False
        try:
            winreg.QueryValueEx(key, APP_REG_NAME)
            return True
        except FileNotFoundError:
            return False
    except Exception:
        return False
