# Orion

A premium AI-powered floating desktop assistant for Windows, built with Python + PySide6 —
**pure Python**: PySide6 is the only third-party dependency. Every other feature (AI calls,
secure key storage, document parsing, screenshots, voice I/O, the database, global hotkeys)
is implemented with the standard library plus direct Windows API calls via `ctypes`.

## Features

- **Floating widget** — small circular button always on screen, draggable, remembers position
- **Animated pulse** — visual heartbeat when idle, accent-coloured online/offline dot
- **Expand to dashboard** — click to open the full dashboard/chat UI alongside the widget
- **Multi-provider AI** — OpenAI, Google Gemini, OpenRouter (100+ models), via direct HTTPS
  calls (no SDKs)
- **Streaming responses** — real-time token-by-token display, no freezing
- **Document analysis** — PDF, DOCX, TXT, CSV, XLSX, images — parsed with stdlib `zipfile`,
  `xml.etree`, `csv`, and `zlib` (no PyMuPDF/python-docx/pandas/openpyxl)
- **Screen capture** — explicit one-click capture → AI analysis, via raw Win32 GDI + a
  built-in PNG encoder (no Pillow)
- **Voice I/O** — recording via native Windows `winmm`, transcription via OpenAI Whisper over
  plain HTTPS, speech via PowerShell's built-in `System.Speech` synthesizer (no
  SpeechRecognition/pyttsx3)
- **Conversation history** — SQLite-backed (stdlib `sqlite3`, no SQLAlchemy), searchable,
  rename/delete
- **Quick actions** — Ask, Write, Summarise, Code, Translate, Screenshot, Voice
- **Settings panel** — provider, model, API key, theme, always-on-top, voice, shortcuts
- **Secure keys** — encrypted at rest with the Windows Data Protection API (`ctypes` +
  `CryptProtectData`, no `keyring` dependency)
- **Global hotkeys** — Ctrl+Shift+Space (toggle), Ctrl+Shift+A (chat), Ctrl+Shift+V (voice),
  via native `RegisterHotKey` (no `pynput`)
- **System tray** — right-click tray icon for quick access
- **Start with Windows** — optional registry entry (stdlib `winreg`)
- **Dark / light themes** — green accent, premium minimalist aesthetic

## Setup

### 1. Install Python 3.11+
Download from https://python.org

### 2. Install dependencies
```bash
pip install -r requirements.txt
```
This installs exactly one package: PySide6.

### 3. Run
```bash
python main.py
```

### 4. Add your API key
- Click the floating widget once to open the dashboard
- Click **⚙ Settings** in the sidebar
- Choose your AI provider (OpenAI / Gemini / OpenRouter)
- Paste your API key → Save Settings

### API Key Sources
| Provider | Get key at |
|----------|-----------|
| OpenAI   | https://platform.openai.com/api-keys |
| Gemini   | https://aistudio.google.com/app/apikey |
| OpenRouter | https://openrouter.ai/keys |

> Voice input (speech-to-text) always uses OpenAI's Whisper endpoint, so an OpenAI key is
> required for that feature even if your chosen chat provider is Gemini or OpenRouter.

## Build Windows .exe

```bash
build_windows.bat
```

Output: `dist\Orion\Orion.exe`

## Project Structure

```
orion/
├── main.py               ← entry point
├── core/
│   ├── app.py            ← orchestrator
│   ├── config.py         ← settings + themes
│   └── database.py       ← SQLite via stdlib sqlite3
├── ui/
│   ├── floating_widget.py ← the circular button
│   ├── chat_window.py    ← dashboard + chat UI
│   ├── settings_panel.py ← settings UI
│   └── components/
│       ├── message_bubble.py
│       └── quick_actions.py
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
    ├── hotkeys.py        ← native RegisterHotKey (ctypes)
    └── startup.py        ← Windows registry startup (winreg)
```

## Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| Ctrl+Shift+Space | Show/hide assistant |
| Ctrl+Shift+A | Open AI dashboard/chat |
| Ctrl+Shift+V | Start voice input |
| Escape | Close expanded panel |
| Enter | Send message |
| Shift+Enter | New line in message |

## Notes & Trade-offs of the pure-Python approach

- **PDF text extraction** uses a lightweight built-in parser (zlib + regex over text-showing
  operators) instead of PyMuPDF. It handles typical text-based PDFs well, but may miss
  scanned/image-only PDFs or unusual font encodings.
- **Voice input** requires an OpenAI API key (for Whisper transcription) regardless of your
  chosen chat provider, since there's no stdlib speech-to-text engine.
- **Text-to-speech** shells out to PowerShell's `System.Speech` synthesizer, which ships with
  every modern Windows install — no separate TTS engine needed, but it can't be interrupted
  mid-sentence the way a persistent engine object could.
- **Screenshots** are captured via raw Win32 GDI calls and encoded to PNG with a small
  hand-written encoder (`struct` + `zlib`), so no Pillow is required.
- **API keys** are encrypted with the Windows Data Protection API (the same OS primitive
  Windows Credential Manager itself uses) and stored in a local file — never in source code.
- All of the above are Windows-only by design (DPAPI, GDI, winmm, RegisterHotKey, winreg),
  matching the app's target platform.
