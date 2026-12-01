"""Voice: Speech-to-text and text-to-speech — stdlib only.

- Recording: native Windows `winmm` waveIn API via ctypes, written to a WAV
  container with the stdlib `wave` module.
- Speech-to-text: the recorded WAV is sent to OpenAI's Whisper transcription
  endpoint over plain HTTPS (`http.client`), using the user's own OpenAI key
  (needed even if their chosen chat provider is Gemini/OpenRouter, since
  Whisper is OpenAI-only and there's no stdlib speech recognizer).
- Text-to-speech: shells out to PowerShell's built-in `System.Speech`
  synthesizer — no `pyttsx3` dependency, since Windows already ships this.
"""

from __future__ import annotations
import http.client
import io
import json
import subprocess
import sys
import threading
import time
import uuid
import wave
from typing import Callable, Optional
from core.config import Config


# ── Recording (winmm waveIn) ──────────────────────────────────────────────────

def record_wav(max_seconds: float = 30.0, sample_rate: int = 16000,
                stop_event: Optional[threading.Event] = None) -> Optional[bytes]:
    """Record mono 16-bit PCM from the default microphone until `stop_event` is
    set or `max_seconds` elapses. Returns WAV file bytes, or None on failure."""
    if sys.platform != "win32":
        print("[voice] Microphone recording requires Windows.")
        return None

    import ctypes
    from ctypes import wintypes

    class WAVEFORMATEX(ctypes.Structure):
        _fields_ = [
            ("wFormatTag", wintypes.WORD),
            ("nChannels", wintypes.WORD),
            ("nSamplesPerSec", wintypes.DWORD),
            ("nAvgBytesPerSec", wintypes.DWORD),
            ("nBlockAlign", wintypes.WORD),
            ("wBitsPerSample", wintypes.WORD),
            ("cbSize", wintypes.WORD),
        ]

    class WAVEHDR(ctypes.Structure):
        pass

    WAVEHDR._fields_ = [
        ("lpData", ctypes.c_char_p),
        ("dwBufferLength", wintypes.DWORD),
        ("dwBytesRecorded", wintypes.DWORD),
        ("dwUser", ctypes.c_void_p),
        ("dwFlags", wintypes.DWORD),
        ("dwLoops", wintypes.DWORD),
        ("lpNext", ctypes.POINTER(WAVEHDR)),
        ("reserved", ctypes.c_void_p),
    ]

    WHDR_DONE = 0x00000001
    CALLBACK_NULL = 0x00000000
    WAVE_FORMAT_PCM = 1

    try:
        winmm = ctypes.windll.winmm
    except Exception as e:
        print(f"[voice] winmm unavailable: {e}")
        return None

    fmt = WAVEFORMATEX()
    fmt.wFormatTag = WAVE_FORMAT_PCM
    fmt.nChannels = 1
    fmt.nSamplesPerSec = sample_rate
    fmt.wBitsPerSample = 16
    fmt.nBlockAlign = fmt.nChannels * fmt.wBitsPerSample // 8
    fmt.nAvgBytesPerSec = fmt.nSamplesPerSec * fmt.nBlockAlign
    fmt.cbSize = 0

    h_wavein = wintypes.HANDLE()
    rc = winmm.waveInOpen(ctypes.byref(h_wavein), 0xFFFFFFFF, ctypes.byref(fmt), 0, 0, CALLBACK_NULL)
    if rc != 0:
        print(f"[voice] waveInOpen failed (code {rc}) — no microphone available?")
        return None

    buf_size = int(sample_rate * 2 * max_seconds) + sample_rate * 2  # headroom
    buffer = (ctypes.c_char * buf_size)()
    hdr = WAVEHDR()
    hdr.lpData = ctypes.cast(buffer, ctypes.c_char_p)
    hdr.dwBufferLength = buf_size
    hdr.dwFlags = 0

    try:
        winmm.waveInPrepareHeader(h_wavein, ctypes.byref(hdr), ctypes.sizeof(hdr))
        winmm.waveInAddBuffer(h_wavein, ctypes.byref(hdr), ctypes.sizeof(hdr))
        winmm.waveInStart(h_wavein)

        waited = 0.0
        step = 0.1
        while waited < max_seconds:
            if stop_event is not None and stop_event.is_set():
                break
            time.sleep(step)
            waited += step

        winmm.waveInStop(h_wavein)
        for _ in range(50):  # wait briefly for the buffer to be marked done
            if hdr.dwFlags & WHDR_DONE:
                break
            time.sleep(0.05)

        recorded = bytes(buffer[: hdr.dwBytesRecorded]) if hdr.dwBytesRecorded else b""
        winmm.waveInUnprepareHeader(h_wavein, ctypes.byref(hdr), ctypes.sizeof(hdr))
    finally:
        winmm.waveInClose(h_wavein)

    if not recorded:
        return None

    out = io.BytesIO()
    with wave.open(out, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(recorded)
    return out.getvalue()


# ── Speech-to-text via OpenAI Whisper (plain HTTPS multipart) ────────────────

def transcribe_audio(wav_bytes: bytes) -> str:
    """Send WAV audio to OpenAI's Whisper endpoint and return the transcript.
    Public API — also used internally by VoiceManager."""
    from utils.credentials import get_api_key
    api_key = get_api_key("openai")
    if not api_key:
        raise RuntimeError(
            "Voice input requires an OpenAI API key (used only for transcription). "
            "Add one with: /key openai"
        )

    boundary = f"----OrionBoundary{uuid.uuid4().hex}"
    model_field = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="model"\r\n\r\n'
        "whisper-1\r\n"
    ).encode("utf-8")
    file_header = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="file"; filename="audio.wav"\r\n'
        "Content-Type: audio/wav\r\n\r\n"
    ).encode("utf-8")
    closing = f"\r\n--{boundary}--\r\n".encode("utf-8")
    body = model_field + file_header + wav_bytes + closing

    conn = http.client.HTTPSConnection("api.openai.com", timeout=60)
    try:
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Content-Length": str(len(body)),
        }
        conn.request("POST", "/v1/audio/transcriptions", body=body, headers=headers)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", "replace")
        if resp.status != 200:
            raise RuntimeError(f"Transcription failed ({resp.status}): {raw[:200]}")
        data = json.loads(raw)
        return (data.get("text") or "").strip()
    finally:
        conn.close()


# ── Text-to-speech via PowerShell's built-in System.Speech ──────────────────

def _speak_windows(text: str, rate_wpm: int = 150, volume: float = 0.9):
    if sys.platform != "win32":
        print("[voice] Text-to-speech requires Windows.")
        return
    sapi_rate = max(-10, min(10, int(round((rate_wpm - 150) / 15))))
    sapi_volume = max(0, min(100, int(round(volume * 100))))
    safe_text = text.replace("'", "''")
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.Rate = {sapi_rate}; $s.Volume = {sapi_volume}; "
        f"$s.Speak('{safe_text}'); $s.Dispose();"
    )
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
        creationflags=flags,
        timeout=60,
        capture_output=True,
    )


class VoiceManager:
    """Manages microphone input and TTS output — zero third-party dependencies."""

    def __init__(self):
        self._recording = False
        self._stop_event: Optional[threading.Event] = None
        self._speak_thread: Optional[threading.Thread] = None

    def start_listening(self, on_result: Callable[[str], None], on_error: Callable[[str], None]):
        """Start non-blocking microphone recording. Stops on stop_listening() or after 30s."""
        if self._recording:
            return
        self._recording = True
        self._stop_event = threading.Event()

        def _worker():
            try:
                wav_bytes = record_wav(max_seconds=30.0, stop_event=self._stop_event)
                if not wav_bytes:
                    on_error("Microphone recording failed (no mic, or Windows audio API unavailable).")
                    return
                text = transcribe_audio(wav_bytes)
                if not text:
                    on_error("Could not understand audio. Please speak clearly.")
                    return
                on_result(text)
            except RuntimeError as e:
                on_error(str(e))
            except Exception as e:
                on_error(f"Voice error: {e}")
            finally:
                self._recording = False

        threading.Thread(target=_worker, daemon=True).start()

    def stop_listening(self):
        self._recording = False
        if self._stop_event:
            self._stop_event.set()

    def speak(self, text: str):
        """Speak text asynchronously via PowerShell's System.Speech synthesizer."""
        if self._speak_thread and self._speak_thread.is_alive():
            return  # already speaking

        cfg = Config()
        clean = text.replace("**", "").replace("*", "").replace("`", "").replace("#", "").replace(">", "")
        clean = clean[:2000]
        rate = cfg.get("voice_speed", 150)
        volume = cfg.get("voice_volume", 0.9)

        def _run():
            try:
                _speak_windows(clean, rate, volume)
            except Exception as e:
                print(f"[voice] TTS error: {e}")

        self._speak_thread = threading.Thread(target=_run, daemon=True)
        self._speak_thread.start()

    def stop_speaking(self):
        # The PowerShell process runs to completion; there's no handle to
        # interrupt mid-utterance without extra bookkeeping. Acceptable
        # trade-off for a dependency-free TTS implementation.
        pass

    @property
    def is_recording(self) -> bool:
        return self._recording

    def update_settings(self):
        pass  # rate/volume are read fresh from Config on every speak() call
