"""Screen capture feature — explicit user action only."""

from __future__ import annotations
import base64
import io
from typing import Optional, Tuple
from pathlib import Path


def capture_fullscreen() -> Optional[bytes]:
    """Capture the full desktop. Returns PNG bytes or None."""
    try:
        from PIL import ImageGrab
        img = ImageGrab.grab()
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception as e:
        print(f"[screenshot] capture failed: {e}")
        return None


def capture_region(x: int, y: int, width: int, height: int) -> Optional[bytes]:
    """Capture a specific screen region."""
    try:
        from PIL import ImageGrab
        img = ImageGrab.grab(bbox=(x, y, x + width, y + height))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception as e:
        print(f"[screenshot] region capture failed: {e}")
        return None


def png_to_base64(png_bytes: bytes) -> str:
    return base64.b64encode(png_bytes).decode("utf-8")


def save_screenshot(png_bytes: bytes, out_dir: Optional[Path] = None) -> str:
    """Save screenshot to temp file, return path."""
    import tempfile
    import os
    suffix = ".png"
    with tempfile.NamedTemporaryFile(
        suffix=suffix, delete=False,
        dir=str(out_dir) if out_dir else None
    ) as f:
        f.write(png_bytes)
        return f.name
