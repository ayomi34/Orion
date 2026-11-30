"""Voice: Speech-to-text and text-to-speech."""

from __future__ import annotations
import threading
from typing import Callable, Optional
from core.config import Config


class VoiceManager:
    """Manages microphone input and TTS output."""

    def __init__(self):
        self._recording = False
        self._tts_thread: Optional[threading.Thread] = None
        self._recognizer = None
        self._tts_engine = None
        self._init_tts()

    def _init_tts(self):
        try:
            import pyttsx3
            self._tts_engine = pyttsx3.init()
            cfg = Config()
            self._tts_engine.setProperty("rate", cfg.get("voice_speed", 150))
            self._tts_engine.setProperty("volume", cfg.get("voice_volume", 0.9))
        except Exception as e:
            print(f"[voice] TTS init failed: {e}")

    def _init_recognizer(self):
        try:
            import speech_recognition as sr
            if self._recognizer is None:
                self._recognizer = sr.Recognizer()
            return sr
        except ImportError:
            return None

    def start_listening(self, on_result: Callable[[str], None], on_error: Callable[[str], None]):
        """Start non-blocking microphone recording."""
        self._recording = True

        def _worker():
            sr = self._init_recognizer()
            if sr is None:
                on_error("speech_recognition package not installed.")
                return
            try:
                with sr.Microphone() as source:
                    self._recognizer.adjust_for_ambient_noise(source, duration=0.5)
                    audio = self._recognizer.listen(source, timeout=10, phrase_time_limit=30)
                if not self._recording:
                    return
                text = self._recognizer.recognize_google(audio)
                on_result(text)
            except sr.WaitTimeoutError:
                on_error("No speech detected. Please try again.")
            except sr.UnknownValueError:
                on_error("Could not understand audio. Please speak clearly.")
            except sr.RequestError as e:
                on_error(f"Speech recognition service error: {e}")
            except Exception as e:
                on_error(f"Microphone error: {e}")
            finally:
                self._recording = False

        t = threading.Thread(target=_worker, daemon=True)
        t.start()

    def stop_listening(self):
        self._recording = False

    def speak(self, text: str):
        """Speak text asynchronously."""
        if self._tts_engine is None:
            return

        def _run():
            try:
                # Strip markdown for TTS
                clean = text.replace("**", "").replace("*", "").replace("`", "")
                clean = clean.replace("#", "").replace(">", "")
                self._tts_engine.say(clean[:2000])  # limit
                self._tts_engine.runAndWait()
            except Exception as e:
                print(f"[voice] TTS error: {e}")

        if self._tts_thread and self._tts_thread.is_alive():
            return  # already speaking
        self._tts_thread = threading.Thread(target=_run, daemon=True)
        self._tts_thread.start()

    def stop_speaking(self):
        try:
            if self._tts_engine:
                self._tts_engine.stop()
        except Exception:
            pass

    @property
    def is_recording(self) -> bool:
        return self._recording

    def update_settings(self):
        cfg = Config()
        if self._tts_engine:
            self._tts_engine.setProperty("rate", cfg.get("voice_speed", 150))
            self._tts_engine.setProperty("volume", cfg.get("voice_volume", 0.9))
