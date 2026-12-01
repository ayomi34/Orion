"""Orion — terminal chat REPL. Zero third-party dependencies."""

from __future__ import annotations
import sys
import threading
from pathlib import Path
from typing import List, Optional

from core.config import Config, APP_NAME, APP_VERSION
from core.database import DB
from ai.provider import AIMessage, build_provider
from features.documents import extract_text, image_to_base64
from features.screenshot import capture_fullscreen, png_to_base64, save_screenshot
from features.voice import record_wav, transcribe_audio, VoiceManager
from utils.credentials import save_api_key, get_api_key, delete_api_key, has_api_key, PROVIDERS

# ── Colors (ANSI escape codes — no colorama needed) ──────────────────────────

class C:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    GREEN = "\033[38;5;42m"
    BLUE = "\033[38;5;75m"
    GRAY = "\033[38;5;245m"
    RED = "\033[38;5;203m"
    YELLOW = "\033[38;5;221m"
    CYAN = "\033[38;5;80m"


def _c(text: str, color: str, enabled: bool) -> str:
    return f"{color}{text}{C.RESET}" if enabled else text


def _enable_windows_ansi():
    """Turn on ANSI escape processing in classic cmd.exe (Windows Terminal
    already supports it). No-op elsewhere."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    except Exception:
        pass


HELP_TEXT = """
Commands:
  /help                 Show this help
  /new [title]          Start a new conversation
  /list                 List saved conversations
  /open <id>            Switch to a saved conversation
  /rename <title>       Rename the current conversation
  /delete <id>          Delete a conversation
  /search <query>        Search conversation history
  /provider <name>       Switch AI provider: openai | gemini | openrouter
  /model <name>          Set the model name for the current provider
  /key <provider>        Securely set an API key (openai | gemini | openrouter)
  /keys                  Show which providers have a key configured
  /attach <path>         Attach a document or image to your next message
  /screenshot            Capture the screen and attach it to your next message
  /voice                 Record from your microphone, transcribe, and send it
  /speak [on|off]        Toggle text-to-speech for AI replies
  /clear                 Clear the terminal screen
  /exit, /quit           Exit Orion

Just type a message and press Enter to chat.
""".strip()


class OrionCLI:
    def __init__(self):
        self.cfg = Config()
        self.color = self.cfg.get("color_output", True)
        self.conversation = DB.new_conversation("New Conversation")
        self.history: List[AIMessage] = []
        self.pending_attachment_text: Optional[str] = None
        self.pending_image: Optional[tuple] = None  # (base64, mime)
        self.voice = VoiceManager()
        self._first_message = True

    # ── small helpers ─────────────────────────────────────────────────────

    def _print(self, text: str, color: str = ""):
        print(_c(text, color, self.color) if color else text)

    def banner(self):
        name = self.cfg.get("assistant_name", APP_NAME)
        provider = self.cfg.get("ai_provider", "openai")
        model = self.cfg.get("ai_model", "gpt-4o-mini")
        self._print(f"\n{name} v{APP_VERSION}", C.BOLD + C.GREEN)
        self._print(f"Provider: {provider}  •  Model: {model}", C.GRAY)
        if not has_api_key(provider):
            self._print(
                f"No API key set for '{provider}'. Run: /key {provider}", C.YELLOW
            )
        self._print("Type /help for commands, or just start chatting.\n", C.GRAY)

    # ── command dispatch ──────────────────────────────────────────────────

    def handle_command(self, line: str) -> bool:
        """Returns True if the app should keep running."""
        parts = line.strip().split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd in ("/exit", "/quit"):
            self._print("Goodbye!", C.GRAY)
            return False
        elif cmd == "/help":
            self._print(HELP_TEXT)
        elif cmd == "/new":
            self.conversation = DB.new_conversation(arg or "New Conversation")
            self.history = []
            self._first_message = True
            self._print(f"Started new conversation #{self.conversation.id}", C.GREEN)
        elif cmd == "/list":
            self._list_conversations()
        elif cmd == "/open":
            self._open_conversation(arg)
        elif cmd == "/rename":
            if not arg:
                self._print("Usage: /rename <new title>", C.YELLOW)
            else:
                DB.rename_conversation(self.conversation.id, arg)
                self._print(f"Renamed to: {arg}", C.GREEN)
        elif cmd == "/delete":
            self._delete_conversation(arg)
        elif cmd == "/search":
            self._search(arg)
        elif cmd == "/provider":
            self._set_provider(arg)
        elif cmd == "/model":
            self._set_model(arg)
        elif cmd == "/key":
            self._set_key(arg)
        elif cmd == "/keys":
            self._show_keys()
        elif cmd == "/attach":
            self._attach(arg)
        elif cmd == "/screenshot":
            self._screenshot()
        elif cmd == "/voice":
            self._voice_input()
        elif cmd == "/speak":
            self._toggle_speak(arg)
        elif cmd == "/clear":
            print("\033[2J\033[H", end="")
        else:
            self._print(f"Unknown command: {cmd}  (try /help)", C.YELLOW)
        return True

    # ── conversation management ───────────────────────────────────────────

    def _list_conversations(self):
        convs = DB.list_conversations()
        if not convs:
            self._print("No saved conversations yet.", C.GRAY)
            return
        for c in convs[:30]:
            marker = "→" if c["id"] == self.conversation.id else " "
            updated = c["updated_at"].strftime("%Y-%m-%d %H:%M") if c["updated_at"] else ""
            self._print(f"{marker} #{c['id']:<4} {c['title'][:50]:<50} {updated}  ({c['message_count']} msgs)")

    def _open_conversation(self, arg: str):
        if not arg.isdigit():
            self._print("Usage: /open <id>  (see /list)", C.YELLOW)
            return
        conv_id = int(arg)
        msgs = DB.get_messages(conv_id)
        convs = {c["id"]: c for c in DB.list_conversations()}
        if conv_id not in convs:
            self._print(f"No conversation #{conv_id}", C.RED)
            return

        class _Conv:
            pass

        c = _Conv()
        c.id = conv_id
        c.title = convs[conv_id]["title"]
        self.conversation = c
        self.history = [AIMessage(m["role"], m["content"]) for m in msgs]
        self._first_message = len(msgs) == 0
        self._print(f"Switched to #{conv_id}: {c.title}  ({len(msgs)} messages)", C.GREEN)
        for m in msgs[-10:]:
            who = "You" if m["role"] == "user" else self.cfg.get("assistant_name", "Orion")
            color = C.BLUE if m["role"] == "user" else C.GREEN
            self._print(f"{who}: {m['content'][:300]}", color)

    def _delete_conversation(self, arg: str):
        if not arg.isdigit():
            self._print("Usage: /delete <id>", C.YELLOW)
            return
        conv_id = int(arg)
        DB.delete_conversation(conv_id)
        self._print(f"Deleted #{conv_id}", C.GREEN)
        if conv_id == self.conversation.id:
            self.conversation = DB.new_conversation("New Conversation")
            self.history = []
            self._first_message = True

    def _search(self, query: str):
        if not query:
            self._print("Usage: /search <text>", C.YELLOW)
            return
        results = DB.search_conversations(query)
        if not results:
            self._print("No matches.", C.GRAY)
            return
        for r in results[:20]:
            self._print(f"#{r['id']:<4} {r['title'][:60]}")

    # ── provider / model / keys ───────────────────────────────────────────

    def _set_provider(self, arg: str):
        arg = arg.lower().strip()
        if arg not in ("openai", "gemini", "openrouter"):
            self._print("Usage: /provider <openai|gemini|openrouter>", C.YELLOW)
            return
        self.cfg.set("ai_provider", arg)
        defaults = {"openai": "gpt-4o-mini", "gemini": "gemini-1.5-flash", "openrouter": "openai/gpt-4o-mini"}
        self.cfg.set("ai_model", defaults[arg])
        self._print(f"Provider set to {arg} (model: {defaults[arg]})", C.GREEN)
        if not has_api_key(arg):
            self._print(f"No key configured yet. Run: /key {arg}", C.YELLOW)

    def _set_model(self, arg: str):
        if not arg:
            self._print("Usage: /model <model-name>", C.YELLOW)
            return
        self.cfg.set("ai_model", arg)
        self._print(f"Model set to {arg}", C.GREEN)

    def _set_key(self, arg: str):
        import getpass
        provider = arg.lower().strip()
        if provider not in PROVIDERS:
            self._print("Usage: /key <openai|gemini|openrouter>", C.YELLOW)
            return
        try:
            key = getpass.getpass(f"Enter {PROVIDERS[provider]} API key (hidden): ").strip()
        except Exception:
            key = input(f"Enter {PROVIDERS[provider]} API key: ").strip()
        if not key:
            self._print("Cancelled — no key entered.", C.GRAY)
            return
        if save_api_key(provider, key):
            self._print(f"Saved key for {PROVIDERS[provider]}.", C.GREEN)
        else:
            self._print("Failed to save key.", C.RED)

    def _show_keys(self):
        for provider, label in PROVIDERS.items():
            status = "✓ set" if has_api_key(provider) else "— not set"
            color = C.GREEN if has_api_key(provider) else C.GRAY
            self._print(f"{label:<16} {status}", color)

    # ── attachments ───────────────────────────────────────────────────────

    def _attach(self, arg: str):
        if not arg:
            self._print("Usage: /attach <file path>", C.YELLOW)
            return
        path = Path(arg).expanduser()
        if not path.exists():
            self._print(f"File not found: {arg}", C.RED)
            return
        ext = path.suffix.lower()
        if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp"):
            b64, mime = image_to_base64(str(path))
            self.pending_image = (b64, mime)
            self.pending_attachment_text = None
            self._print(f"Attached image: {path.name} (will be sent with your next message)", C.GREEN)
        else:
            text, err = extract_text(str(path))
            if err:
                self._print(f"Could not read {path.name}: {err}", C.RED)
                return
            self.pending_attachment_text = text
            self.pending_image = None
            self._print(f"Attached {path.name} ({len(text)} chars, will be sent with your next message)", C.GREEN)

    def _screenshot(self):
        self._print("Capturing screen...", C.GRAY)
        png_bytes = capture_fullscreen()
        if not png_bytes:
            self._print("Screenshot capture failed (Windows only, or no display).", C.RED)
            return
        path = save_screenshot(png_bytes)
        b64 = png_to_base64(png_bytes)
        self.pending_image = (b64, "image/png")
        self.pending_attachment_text = None
        self._print(f"Screenshot captured ({path}) — will be sent with your next message.", C.GREEN)

    # ── voice ─────────────────────────────────────────────────────────────

    def _voice_input(self):
        self._print("Recording... press Enter to stop (max 30s)", C.CYAN)
        stop_event = threading.Event()

        def _wait_enter():
            try:
                input()
            except Exception:
                pass
            stop_event.set()

        threading.Thread(target=_wait_enter, daemon=True).start()
        wav_bytes = record_wav(max_seconds=30.0, stop_event=stop_event)
        if not wav_bytes:
            self._print("Recording failed (no microphone, or Windows audio API unavailable).", C.RED)
            return
        self._print("Transcribing...", C.GRAY)
        try:
            text = transcribe_audio(wav_bytes)
        except Exception as e:
            self._print(f"Transcription failed: {e}", C.RED)
            return
        if not text:
            self._print("Could not understand audio.", C.YELLOW)
            return
        self._print(f"You said: {text}", C.BLUE)
        self.send_message(text)

    def _toggle_speak(self, arg: str):
        arg = arg.lower().strip()
        if arg in ("on", "off"):
            self.cfg.set("speak_responses", arg == "on")
        else:
            self.cfg.set("speak_responses", not self.cfg.get("speak_responses", False))
        state = "on" if self.cfg.get("speak_responses") else "off"
        self._print(f"Speak responses: {state}", C.GREEN)

    # ── chat ──────────────────────────────────────────────────────────────

    def send_message(self, text: str):
        full_text = text
        if self.pending_attachment_text:
            full_text = f"{text}\n\n[Attached document content]\n{self.pending_attachment_text}"
            self.pending_attachment_text = None

        user_msg = AIMessage("user", full_text)
        self.history.append(user_msg)
        DB.add_message(self.conversation.id, "user", text)

        if self._first_message:
            DB.auto_title(self.conversation.id, text)
            self._first_message = False

        name = self.cfg.get("assistant_name", "Orion")
        print(_c(f"{name}: ", C.BOLD + C.GREEN, self.color), end="", flush=True)

        provider = build_provider()
        full_response = ""
        try:
            for chunk in provider.stream_chat(self.history):
                print(chunk, end="", flush=True)
                full_response += chunk
        except Exception as e:
            full_response = f"[Error] {e}"
            print(full_response, end="")
        print()

        self.history.append(AIMessage("assistant", full_response))
        DB.add_message(self.conversation.id, "assistant", full_response)

        if self.cfg.get("speak_responses", False) and full_response and not full_response.startswith("[Error]"):
            self.voice.speak(full_response)

    # ── main loop ─────────────────────────────────────────────────────────

    def run(self):
        _enable_windows_ansi()
        self.banner()
        while True:
            try:
                name = self.cfg.get("assistant_name", "Orion")
                prompt = _c("You: ", C.BOLD + C.BLUE, self.color)
                line = input(prompt)
            except (EOFError, KeyboardInterrupt):
                print()
                self._print("Goodbye!", C.GRAY)
                break

            if not line.strip():
                continue
            if line.strip().startswith("/"):
                if not self.handle_command(line):
                    break
                continue

            self.send_message(line)


def run():
    OrionCLI().run()
