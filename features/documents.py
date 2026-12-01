"""Document parsing: PDF, DOCX, TXT, CSV, XLSX, images — stdlib only.

Replaces PyMuPDF, python-docx, pandas and openpyxl with built-in modules:
- DOCX/XLSX are ZIP archives of XML, so `zipfile` + `xml.etree` read them directly.
- CSV uses the stdlib `csv` module.
- PDF has no good stdlib parser, so this includes a small best-effort text
  extractor using `zlib` (for FlateDecode streams) and `re` (for text-showing
  operators). It won't handle every PDF perfectly (scanned/image-only PDFs,
  some font encodings) but covers the common case of text-based PDFs.
"""

from __future__ import annotations
import csv
import re
import zlib
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import List, Tuple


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
        if ext in (".txt", ".md"):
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


# ── PDF: lightweight stdlib-only text extractor ──────────────────────────────

_STREAM_RE = re.compile(rb"stream\r?\n(.*?)endstream", re.DOTALL)
_TEXT_SHOW_RE = re.compile(rb"\((?:[^()\\]|\\.)*\)\s*Tj|\[(?:[^\[\]]|\\.)*\]\s*TJ", re.DOTALL)
_PAREN_RE = re.compile(rb"\((?:[^()\\]|\\.)*\)")

_ESCAPE_MAP = {0x6E: 0x0A, 0x72: 0x0D, 0x74: 0x09, 0x62: 0x08, 0x66: 0x0C, 0x28: 0x28, 0x29: 0x29, 0x5C: 0x5C}


def _pdf_decode_string(raw: bytes) -> str:
    """Decode a PDF literal string's bytes (the content between ( and )), handling escapes."""
    out = bytearray()
    i = 0
    n = len(raw)
    while i < n:
        c = raw[i]
        if c == 0x5C and i + 1 < n:  # backslash
            nxt = raw[i + 1]
            if nxt in _ESCAPE_MAP:
                out.append(_ESCAPE_MAP[nxt])
                i += 2
            elif 0x30 <= nxt <= 0x37:  # octal escape, up to 3 digits
                j = i + 1
                digits = b""
                while j < n and len(digits) < 3 and 0x30 <= raw[j] <= 0x37:
                    digits += bytes([raw[j]])
                    j += 1
                out.append(int(digits, 8) & 0xFF)
                i = j
            else:
                i += 2
        else:
            out.append(c)
            i += 1
    try:
        return out.decode("latin-1")
    except Exception:
        return out.decode("utf-8", errors="replace")


def _extract_text_from_stream_bytes(data: bytes) -> str:
    parts = []
    for m in _TEXT_SHOW_RE.finditer(data):
        token = m.group(0)
        for pm in _PAREN_RE.finditer(token):
            inner = pm.group(0)[1:-1]
            parts.append(_pdf_decode_string(inner))
        if token.rstrip().endswith(b"TJ"):
            parts.append(" ")
    return "".join(parts)


def _read_pdf(path: Path) -> str:
    raw = path.read_bytes()
    texts: List[str] = []
    total = 0
    for sm in _STREAM_RE.finditer(raw):
        chunk = sm.group(1).rstrip(b"\r\n")
        try:
            decoded = zlib.decompress(chunk)
        except zlib.error:
            decoded = chunk  # assume it's already a plain (uncompressed) content stream
        text = _extract_text_from_stream_bytes(decoded)
        if text.strip():
            texts.append(text)
            total += len(text)
        if total >= MAX_CHARS:
            break

    body = "\n\n".join(texts)[:MAX_CHARS]
    if not body.strip():
        body = (
            "[No extractable text found — this PDF may be scanned/image-based, "
            "or use a compression/encoding this lightweight parser doesn't support.]"
        )
    return (
        f"[PDF: {path.name}]\n"
        f"[Extracted with a built-in lightweight parser — formatting and page order are approximate.]\n\n"
        f"{body}"
    )


# ── DOCX: zipfile + xml.etree ────────────────────────────────────────────────

_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _read_docx(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        xml_bytes = z.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    paragraphs = []
    for p in root.iter(f"{_W_NS}p"):
        texts = [t.text or "" for t in p.iter(f"{_W_NS}t")]
        line = "".join(texts).strip()
        if line:
            paragraphs.append(line)
    content = "\n\n".join(paragraphs)[:MAX_CHARS]
    return f"[DOCX: {path.name}]\n\n{content}"


# ── CSV: stdlib csv module ───────────────────────────────────────────────────


def _read_csv(path: Path) -> str:
    with open(path, "r", encoding="utf-8", errors="replace", newline="") as f:
        rows = list(csv.reader(f))
    total_rows = len(rows)
    cols = len(rows[0]) if rows else 0
    preview_rows = rows[:100]
    preview = "\n".join("\t".join(r) for r in preview_rows)[:MAX_CHARS]
    more = f"\n... ({total_rows - 100} more rows)" if total_rows > 100 else ""
    return f"[CSV: {path.name} — {total_rows} rows x {cols} columns]\n\n{preview}{more}"


# ── XLSX: zipfile + xml.etree ────────────────────────────────────────────────

_SS_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _xlsx_shared_strings(z: zipfile.ZipFile) -> List[str]:
    try:
        data = z.read("xl/sharedStrings.xml")
    except KeyError:
        return []
    root = ET.fromstring(data)
    return ["".join(t.text or "" for t in si.iter(f"{_SS_NS}t")) for si in root.iter(f"{_SS_NS}si")]


def _xlsx_sheet_names(z: zipfile.ZipFile) -> List[str]:
    try:
        data = z.read("xl/workbook.xml")
    except KeyError:
        return []
    root = ET.fromstring(data)
    return [s.get("name") for s in root.iter(f"{_SS_NS}sheet") if s.get("name")]


def _col_letters_to_index(ref: str) -> int:
    letters = "".join(c for c in ref if c.isalpha())
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch.upper()) - ord("A") + 1)
    return max(idx - 1, 0)


def _parse_sheet_rows(sheet_xml: bytes, shared: List[str]) -> List[List[str]]:
    root = ET.fromstring(sheet_xml)
    rows_out = []
    for row in root.iter(f"{_SS_NS}row"):
        cells = {}
        max_col = -1
        for i, c in enumerate(row.findall(f"{_SS_NS}c")):
            ref = c.get("r", "")
            col_idx = _col_letters_to_index(ref) if ref else i
            cell_type = c.get("t")
            v_el = c.find(f"{_SS_NS}v")
            is_el = c.find(f"{_SS_NS}is")
            if cell_type == "s" and v_el is not None:
                try:
                    value = shared[int(v_el.text)]
                except (ValueError, IndexError, TypeError):
                    value = ""
            elif cell_type == "inlineStr" and is_el is not None:
                value = "".join(t.text or "" for t in is_el.iter(f"{_SS_NS}t"))
            elif v_el is not None:
                value = v_el.text or ""
            else:
                value = ""
            cells[col_idx] = value
            max_col = max(max_col, col_idx)
        rows_out.append([cells.get(i, "") for i in range(max_col + 1)])
    return rows_out


def _read_xlsx(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        shared = _xlsx_shared_strings(z)
        sheet_names = _xlsx_sheet_names(z)
        sheet_files = sorted(
            n for n in z.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
        )
        label = ", ".join(sheet_names) if sheet_names else f"{len(sheet_files)} sheet(s)"
        parts = [f"[XLSX: {path.name} — sheets: {label}]"]
        char_budget = MAX_CHARS
        for i, sheet_file in enumerate(sheet_files[:3]):
            try:
                rows = _parse_sheet_rows(z.read(sheet_file), shared)
            except Exception:
                continue
            name = sheet_names[i] if i < len(sheet_names) else sheet_file
            preview = "\n".join("\t".join(str(v) for v in r) for r in rows[:50])[:char_budget]
            char_budget -= len(preview)
            parts.append(f"\n--- Sheet: {name} ({len(rows)} rows) ---\n{preview}")
            if char_budget <= 0:
                break
        return "\n".join(parts)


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
