"""Document parsing: PDF, DOCX, TXT, CSV, XLSX, images."""

from __future__ import annotations
import os
from pathlib import Path
from typing import Tuple


MAX_CHARS = 80_000  # ~20k tokens


def extract_text(file_path: str) -> Tuple[str, str]:
    """
    Returns (extracted_text, error_message).
    error_message is empty on success.
    """
    path = Path(file_path)
    ext = path.suffix.lower()
    name = path.name

    if not path.exists():
        return "", f"File not found: {name}"

    try:
        if ext == ".txt" or ext == ".md":
            return _read_text(path), ""
        elif ext == ".pdf":
            return _read_pdf(path), ""
        elif ext in (".docx", ".doc"):
            return _read_docx(path), ""
        elif ext == ".csv":
            return _read_csv(path), ""
        elif ext in (".xlsx", ".xls"):
            return _read_xlsx(path), ""
        elif ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"):
            return _read_image(path), ""
        else:
            return _read_text(path), ""
    except Exception as e:
        return "", f"Could not read {name}: {str(e)}"


def _read_text(path: Path) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read(MAX_CHARS)
    return f"[File: {path.name}]\n\n{content}"


def _read_pdf(path: Path) -> str:
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(str(path))
        pages = []
        char_count = 0
        for i, page in enumerate(doc):
            text = page.get_text()
            pages.append(f"--- Page {i + 1} ---\n{text}")
            char_count += len(text)
            if char_count >= MAX_CHARS:
                pages.append(f"\n[Truncated at page {i + 1} of {doc.page_count}]")
                break
        doc.close()
        return f"[PDF: {path.name}, {doc.page_count} pages]\n\n" + "\n".join(pages)
    except ImportError:
        return f"[PDF: {path.name}]\n[PyMuPDF not installed — cannot extract PDF text]"


def _read_docx(path: Path) -> str:
    try:
        from docx import Document
        doc = Document(str(path))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        content = "\n\n".join(paragraphs)[:MAX_CHARS]
        return f"[DOCX: {path.name}]\n\n{content}"
    except ImportError:
        return f"[DOCX: {path.name}]\n[python-docx not installed]"


def _read_csv(path: Path) -> str:
    try:
        import pandas as pd
        df = pd.read_csv(path)
        rows, cols = df.shape
        preview = df.head(100).to_markdown(index=False) if hasattr(df, "to_markdown") else df.head(100).to_string()
        return f"[CSV: {path.name} — {rows} rows × {cols} columns]\n\n{preview}"
    except ImportError:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read(MAX_CHARS)
        return f"[CSV: {path.name}]\n\n{content}"


def _read_xlsx(path: Path) -> str:
    try:
        import pandas as pd
        xl = pd.ExcelFile(path)
        parts = [f"[XLSX: {path.name} — sheets: {', '.join(xl.sheet_names)}]"]
        for sheet in xl.sheet_names[:3]:
            df = xl.parse(sheet)
            rows, cols = df.shape
            preview = df.head(50).to_string()
            parts.append(f"\n--- Sheet: {sheet} ({rows} rows × {cols} cols) ---\n{preview}")
        return "\n".join(parts)
    except ImportError:
        return f"[XLSX: {path.name}]\n[pandas/openpyxl not installed]"


def _read_image(path: Path) -> str:
    # Images are handled by vision API calls, not text extraction
    return f"[Image: {path.name}]\n[Image attached — will be sent to vision model]"


def image_to_base64(file_path: str) -> Tuple[str, str]:
    """Returns (base64_string, mime_type)."""
    import base64
    path = Path(file_path)
    ext_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }
    mime = ext_map.get(path.suffix.lower(), "image/png")
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode("utf-8")
    return data, mime
