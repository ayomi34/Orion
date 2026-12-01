"""Screen capture — pure Win32 GDI via ctypes + a minimal stdlib PNG encoder.

Replaces Pillow: captures via BitBlt/GetDIBits (user32/gdi32) and encodes the
raw pixels into a PNG using only `struct` and `zlib` (both stdlib). Explicit
user action only — never background monitoring.
"""

from __future__ import annotations
import base64
import struct
import sys
import zlib
from pathlib import Path
from typing import List, Optional, Tuple

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79
SRCCOPY = 0x00CC0020
CAPTUREBLT = 0x40000000
DIB_RGB_COLORS = 0
BI_RGB = 0


def _capture_region_raw(x: int, y: int, width: int, height: int) -> Tuple[int, int, List[bytes]]:
    """Returns (width, height, rgb_rows) via GDI BitBlt + GetDIBits. Windows-only."""
    import ctypes
    from ctypes import wintypes

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ("biSize", wintypes.DWORD),
            ("biWidth", wintypes.LONG),
            ("biHeight", wintypes.LONG),
            ("biPlanes", wintypes.WORD),
            ("biBitCount", wintypes.WORD),
            ("biCompression", wintypes.DWORD),
            ("biSizeImage", wintypes.DWORD),
            ("biXPelsPerMeter", wintypes.LONG),
            ("biYPelsPerMeter", wintypes.LONG),
            ("biClrUsed", wintypes.DWORD),
            ("biClrImportant", wintypes.DWORD),
        ]

    class BITMAPINFO(ctypes.Structure):
        _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]

    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

    hdc_screen = user32.GetDC(0)
    if not hdc_screen:
        raise OSError("GetDC failed")
    try:
        hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
        if not hdc_mem:
            raise OSError("CreateCompatibleDC failed")
        try:
            h_bitmap = gdi32.CreateCompatibleBitmap(hdc_screen, width, height)
            if not h_bitmap:
                raise OSError("CreateCompatibleBitmap failed")
            old_obj = gdi32.SelectObject(hdc_mem, h_bitmap)
            try:
                ok = gdi32.BitBlt(
                    hdc_mem, 0, 0, width, height, hdc_screen, x, y, SRCCOPY | CAPTUREBLT
                )
                if not ok:
                    raise OSError("BitBlt failed")

                bmi = BITMAPINFO()
                bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
                bmi.bmiHeader.biWidth = width
                bmi.bmiHeader.biHeight = -height  # negative = top-down DIB
                bmi.bmiHeader.biPlanes = 1
                bmi.bmiHeader.biBitCount = 24
                bmi.bmiHeader.biCompression = BI_RGB

                row_stride = ((width * 3 + 3) // 4) * 4
                buf_size = row_stride * height
                buf = (ctypes.c_ubyte * buf_size)()

                scanlines = gdi32.GetDIBits(
                    hdc_mem, h_bitmap, 0, height, ctypes.byref(buf), ctypes.byref(bmi), DIB_RGB_COLORS
                )
                if scanlines == 0:
                    raise OSError("GetDIBits failed")

                rows = []
                for row_i in range(height):
                    start = row_i * row_stride
                    row_bgr = bytes(buf[start:start + width * 3])
                    row_rgb = bytearray(width * 3)
                    row_rgb[0::3] = row_bgr[2::3]
                    row_rgb[1::3] = row_bgr[1::3]
                    row_rgb[2::3] = row_bgr[0::3]
                    rows.append(bytes(row_rgb))
                return width, height, rows
            finally:
                gdi32.SelectObject(hdc_mem, old_obj)
                gdi32.DeleteObject(h_bitmap)
        finally:
            gdi32.DeleteDC(hdc_mem)
    finally:
        user32.ReleaseDC(0, hdc_screen)


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def _encode_png(width: int, height: int, rgb_rows: List[bytes]) -> bytes:
    """Minimal PNG encoder: 8-bit RGB, filter type 0, stdlib zlib compression."""
    raw = bytearray()
    for row in rgb_rows:
        raw.append(0)  # filter type: None
        raw.extend(row)
    compressed = zlib.compress(bytes(raw), 6)
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)  # color type 2 = RGB
    return sig + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", compressed) + _png_chunk(b"IEND", b"")


def capture_fullscreen() -> Optional[bytes]:
    """Capture the full (virtual, multi-monitor-aware) desktop. Returns PNG bytes or None."""
    if sys.platform != "win32":
        print("[screenshot] Screen capture requires Windows.")
        return None
    try:
        import ctypes
        user32 = ctypes.windll.user32
        x = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
        y = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
        w = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
        h = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
        width, height, rows = _capture_region_raw(x, y, w, h)
        return _encode_png(width, height, rows)
    except Exception as e:
        print(f"[screenshot] capture failed: {e}")
        return None


def capture_region(x: int, y: int, width: int, height: int) -> Optional[bytes]:
    """Capture a specific screen region."""
    if sys.platform != "win32":
        print("[screenshot] Screen capture requires Windows.")
        return None
    try:
        w, h, rows = _capture_region_raw(x, y, width, height)
        return _encode_png(w, h, rows)
    except Exception as e:
        print(f"[screenshot] region capture failed: {e}")
        return None


def png_to_base64(png_bytes: bytes) -> str:
    return base64.b64encode(png_bytes).decode("utf-8")


def save_screenshot(png_bytes: bytes, out_dir: Optional[Path] = None) -> str:
    """Save screenshot to a temp file, return its path."""
    import tempfile
    with tempfile.NamedTemporaryFile(
        suffix=".png", delete=False, dir=str(out_dir) if out_dir else None
    ) as f:
        f.write(png_bytes)
        return f.name
