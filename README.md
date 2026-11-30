# Orion

A premium AI-powered floating desktop assistant for Windows built with Python + PySide6.

## Features

- **Floating widget** — small circular button always on screen, draggable, remembers position
- **Animated pulse** — visual heartbeat when idle, accent-coloured online/offline dot
- **Expand to chat** — click to open a full chat panel alongside the widget
- **Multi-provider AI** — OpenAI, Google Gemini, OpenRouter (100+ models)
- **Streaming responses** — real-time token-by-token display, no freezing
- **Document analysis** — PDF, DOCX, TXT, CSV, XLSX, images
- **Screen capture** — explicit one-click capture → AI analysis (never background monitoring)
- **Voice I/O** — STT via Google Speech Recognition, TTS via pyttsx3
- **Conversation history** — SQLite-backed, searchable, rename/delete
- **Quick actions** — Ask, Write, Summarise, Code, Translate, Screenshot, Voice
- **Settings panel** — provider, model, API key, theme, always-on-top, voice, shortcuts
- **Secure keys** — stored in Windows Credential Manager via `keyring`
- **Global hotkeys** — Ctrl+Shift+Space (toggle), Ctrl+Shift+A (chat), Ctrl+Shift+V (voice)
- **System tray** — right-click tray icon for quick access
- **Start with Windows** — optional registry entry
- **Dark / light themes** — green accent, premium minimalist aesthetic

## Setup

### 1. Install Python 3.11+
Download from https://python.org

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Run
```bash
python main.py
```

### 4. Add your API key
- Click the floating widget once to open chat
- Click **⚙ Settings** in the sidebar
- Choose your AI provider (OpenAI / Gemini / OpenRouter)
- Paste your API key → Save Settings

### API Key Sources
| Provider | Get key at |
|----------|-----------|
| OpenAI   | https://platform.openai.com/api-keys |
| Gemini   | https://aistudio.google.com/app/apikey |
| OpenRouter | https://openrouter.ai/keys |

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
│   └── database.py       ← SQLite / SQLAlchemy
├── ui/
│   ├── floating_widget.py ← the circular button
│   ├── chat_window.py    ← expanded chat UI
│   ├── settings_panel.py ← settings UI
│   └── components/
│       ├── message_bubble.py
│       └── quick_actions.py
├── ai/
│   ├── provider.py       ← abstract base
│   ├── openai_provider.py
│   ├── gemini_provider.py
│   └── openrouter_provider.py
├── features/
│   ├── documents.py      ← PDF/DOCX/CSV/XLSX/image parsing
│   ├── screenshot.py     ← screen capture
│   └── voice.py          ← STT + TTS
└── utils/
    ├── credentials.py    ← secure key storage
    ├── hotkeys.py        ← global shortcuts
    └── startup.py        ← Windows registry startup
```

## Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| Ctrl+Shift+Space | Show/hide assistant |
| Ctrl+Shift+A | Open AI chat |
| Ctrl+Shift+V | Start voice input |
| Escape | Close expanded panel |
| Enter | Send message |
| Shift+Enter | New line in message |

## Notes

- Voice requires a microphone and internet (uses Google STT)
- PDF extraction requires PyMuPDF (`pip install PyMuPDF`)
- Screen capture uses Pillow's ImageGrab (Windows only)
- API keys are stored in Windows Credential Manager, never in source code
