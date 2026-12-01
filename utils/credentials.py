"""Secure API key storage — Windows DPAPI via ctypes (stdlib only, no `keyring`).

Keys are encrypted with CryptProtectData, the same OS-level API Windows
Credential Manager itself builds on, tied to the logged-in user account.
The encrypted blobs are stored in a small JSON file under %APPDATA%\\Orion.
"""

from __future__ import annotations
import base64
import json
import sys
from pathlib import Path
from typing import Optional
from core.config import APP_DIR

SECRETS_PATH = APP_DIR / "secrets.dat"
_ENTROPY = b"Orion-Desktop-Assistant-v1"

PROVIDERS = {
    "openai": "OpenAI",
    "gemini": "Google Gemini",
    "openrouter": "OpenRouter",
}


def _make_blob(data: bytes):
    """Build a Windows DATA_BLOB for the given bytes. Returns (blob, keepalive_buffer)."""
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]

    cbuf = ctypes.create_string_buffer(data, len(data))
    blob = DATA_BLOB()
    blob.cbData = len(data)
    blob.pbData = ctypes.cast(cbuf, ctypes.POINTER(ctypes.c_byte))
    return blob, cbuf, DATA_BLOB


def _protect(data: bytes) -> bytes:
    if sys.platform != "win32":
        # Non-Windows fallback for development/testing only — NOT secure.
        # Real protection requires Windows DPAPI, available on the target platform.
        return base64.b64encode(data)

    import ctypes

    in_blob, _keep1, DATA_BLOB = _make_blob(data)
    entropy_blob, _keep2, _ = _make_blob(_ENTROPY)
    out_blob = DATA_BLOB()
    ok = ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(in_blob), None, ctypes.byref(entropy_blob), None, None, 0, ctypes.byref(out_blob)
    )
    if not ok:
        raise OSError("CryptProtectData failed")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out_blob.pbData)


def _unprotect(data: bytes) -> bytes:
    if sys.platform != "win32":
        return base64.b64decode(data)

    import ctypes

    in_blob, _keep1, DATA_BLOB = _make_blob(data)
    entropy_blob, _keep2, _ = _make_blob(_ENTROPY)
    out_blob = DATA_BLOB()
    ok = ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(in_blob), None, ctypes.byref(entropy_blob), None, None, 0, ctypes.byref(out_blob)
    )
    if not ok:
        raise OSError("CryptUnprotectData failed")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out_blob.pbData)


def _load_store() -> dict:
    if not SECRETS_PATH.exists():
        return {}
    try:
        with open(SECRETS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_store(store: dict):
    with open(SECRETS_PATH, "w", encoding="utf-8") as f:
        json.dump(store, f)


def save_api_key(provider: str, api_key: str) -> bool:
    try:
        store = _load_store()
        protected = _protect(api_key.encode("utf-8"))
        store[provider] = base64.b64encode(protected).decode("ascii")
        _save_store(store)
        return True
    except Exception as e:
        print(f"[credentials] Failed to save key: {e}")
        return False


def get_api_key(provider: str) -> Optional[str]:
    try:
        store = _load_store()
        encoded = store.get(provider)
        if not encoded:
            return None
        protected = base64.b64decode(encoded)
        return _unprotect(protected).decode("utf-8")
    except Exception:
        return None


def delete_api_key(provider: str) -> bool:
    try:
        store = _load_store()
        if provider in store:
            del store[provider]
            _save_store(store)
            return True
        return False
    except Exception:
        return False


def has_api_key(provider: str) -> bool:
    return bool(get_api_key(provider))
