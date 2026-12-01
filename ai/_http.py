"""Lightweight blocking HTTPS JSON/SSE client — stdlib only (`http.client`).

Replaces the `openai` and `google-generativeai` SDKs: every provider in this
app is just an HTTPS REST call, so we talk to it directly instead of pulling
in a client library.
"""

from __future__ import annotations
import http.client
import json
import ssl
from typing import Callable, Dict, Iterator, Optional, Tuple

_SSL_CTX = ssl.create_default_context()


def post_json(host: str, path: str, headers: Dict[str, str], payload: dict, timeout: int = 60) -> Tuple[int, object]:
    """Non-streaming POST. Returns (http_status, parsed_json_or_raw_text)."""
    conn = http.client.HTTPSConnection(host, timeout=timeout, context=_SSL_CTX)
    try:
        body = json.dumps(payload).encode("utf-8")
        h = {"Content-Type": "application/json", **headers}
        conn.request("POST", path, body=body, headers=h)
        resp = conn.getresponse()
        raw = resp.read()
        text = raw.decode("utf-8", "replace")
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = text
        return resp.status, data
    finally:
        conn.close()


def stream_sse_post(
    host: str,
    path: str,
    headers: Dict[str, str],
    payload: dict,
    extract_delta: Callable[[dict], Optional[str]],
    timeout: int = 90,
) -> Iterator[str]:
    """
    POST a streaming-style request and parse the Server-Sent Events response,
    yielding text deltas as they arrive. Never raises — failures are yielded
    as '[Error] ...' strings so callers can forward them straight to the UI.
    """
    conn = http.client.HTTPSConnection(host, timeout=timeout, context=_SSL_CTX)
    try:
        body = json.dumps(payload).encode("utf-8")
        h = {"Content-Type": "application/json", "Accept": "text/event-stream", **headers}
        conn.request("POST", path, body=body, headers=h)
        resp = conn.getresponse()

        if resp.status != 200:
            raw = resp.read().decode("utf-8", "replace")
            yield _describe_error(resp.status, raw)
            return

        buffer = b""
        while True:
            chunk = resp.read(256)
            if not chunk:
                break
            buffer += chunk
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                line = line.decode("utf-8", "replace").rstrip("\r").strip()
                if not line or not line.startswith("data:"):
                    continue
                data = line[len("data:"):].strip()
                if data == "[DONE]":
                    return
                try:
                    obj = json.loads(data)
                except json.JSONDecodeError:
                    continue
                delta = extract_delta(obj)
                if delta:
                    yield delta
    except TimeoutError:
        yield "[Error] Request timed out. Please check your internet connection."
    except (http.client.HTTPException, OSError) as e:
        yield f"[Error] Connection failed: {e}"
    finally:
        conn.close()


def _describe_error(status: int, raw: str) -> str:
    if status in (401, 403):
        return "[Error] Invalid API key. Please check your settings."
    if status == 429:
        return "[Error] Rate limit reached. Please wait a moment and try again."
    if status >= 500:
        return f"[Error] Server error ({status}). Please try again shortly."
    return f"[Error] HTTP {status}: {raw[:200]}"
