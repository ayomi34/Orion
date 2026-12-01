# Orion

A terminal-based AI assistant — **zero third-party dependencies**. No GUI toolkit, no
`libGL.so.1`, nothing to install beyond Python itself. Everything (AI provider calls, the
database, secure key storage, document parsing, screenshots, voice I/O) is built from the
standard library plus direct Windows API calls via `ctypes`.

## Quick start

```bash
python main.py
```

That's it — no `pip install` needed. On first run, set a key for your AI provider:

```
/key openai
```

Then just type messages and press Enter.

## Commands

```
/help                 Show this help
/new [title]          Start a new conversation
/list                 List saved conversations
/open <id>            Switch to a saved conversation
/rename <title>       Rename the current conversation
/delete <id>          Delete a conversation
/search <query>       Search conversation history
/provider <name>      Switch AI provider: openai | gemini | openrouter
/model <name>         Set the model name for the current provider
/key <provider>       Securely set an API key (openai | gemini | openrouter)
/keys                 Show which providers have a key configured
/attach <path>        Attach a document or image to your next message
/screenshot           Capture the screen and attach it to your next message
/voice                Record from your microphone, transcribe, and send it
/speak [on|off]       Toggle text-to-speech for AI replies
/clear                Clear the terminal screen
/exit, /quit          Exit Orion
```

### API Key Sources
| Provider | Get key at |
|----------|-----------|
| OpenAI   | https://platform.openai.com/api-keys |
| Gemini   | https://aistudio.google.com/app/apikey |
| OpenRouter | https://openrouter.ai/keys |

> Voice input (speech-to-text) always uses OpenAI's Whisper endpoint, so an OpenAI key is
> required for `/voice` even if your chosen chat provider is Gemini or OpenRouter.

## Run at login (optional, Windows)

```bash
python main.py --enable-startup
python main.py --disable-startup
```

## Build a standalone .exe (optional)

```bash
build_windows.bat
```

Output: `dist\Orion.exe` — a single file, no Python install required to run it.

## Project Structure

```
orion/
├── main.py               ← entry point
├── cli/
│   └── app.py            ← the terminal REPL (commands, chat loop)
├── core/
│   ├── config.py         ← settings
│   └── database.py       ← SQLite via stdlib sqlite3
├── ai/
│   ├── provider.py       ← abstract base (sync generator streaming)
│   ├── _http.py          ← shared stdlib HTTPS/SSE client
│   ├── openai_provider.py
│   ├── gemini_provider.py
│   └── openrouter_provider.py
├── features/
│   ├── documents.py      ← PDF/DOCX/CSV/XLSX/image parsing (stdlib only)
│   ├── screenshot.py     ← Win32 GDI capture + built-in PNG encoder
│   └── voice.py          ← winmm recording, Whisper STT, PowerShell TTS
└── utils/
    ├── credentials.py    ← DPAPI-encrypted key storage (ctypes)
    └── startup.py        ← Windows registry startup (winreg)
```

## Why zero dependencies

This used to be a PySide6 desktop app, which (on Linux especially) can fail to even start
with errors like `ImportError: libGL.so.1: cannot open shared object file` because Qt needs
system OpenGL/X11 libraries that aren't always present — particularly in headless or
containerized environments. Rewriting it as a terminal application removes that whole class
of problem: there's no window, no OpenGL, no system GUI libraries to be missing. `python
main.py` just works, anywhere Python runs.

## Notes & Trade-offs

- **PDF text extraction** uses a lightweight built-in parser (zlib + regex over text-showing
  operators) instead of PyMuPDF. It handles typical text-based PDFs well, but may miss
  scanned/image-only PDFs or unusual font encodings.
- **Voice input** requires an OpenAI API key (for Whisper transcription) regardless of your
  chosen chat provider, since there's no stdlib speech-to-text engine.
- **Text-to-speech** shells out to PowerShell's `System.Speech` synthesizer on Windows — no
  separate TTS engine needed. (`/voice` recording and `/speak` TTS are Windows-only; chat
  itself works on any OS.)
- **Screenshots** are captured via raw Win32 GDI calls and encoded to PNG with a small
  hand-written encoder (`struct` + `zlib`), so no Pillow is required. (Windows-only.)
- **API keys** are encrypted with the Windows Data Protection API (the same OS primitive
  Windows Credential Manager itself uses) and stored in a local file — never in source code.
  On non-Windows platforms, keys fall back to a simple local obfuscated file (fine for
  development, not a substitute for DPAPI).
- Chat, conversation history, document attachment, and provider switching all work on
  Windows, macOS, and Linux — only the Windows-specific integrations (voice, screenshots,
  startup-at-login) require Windows.
