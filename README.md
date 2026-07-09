# NoteWeave

A local-first, privacy-respecting voice and text note-taking application with offline AI features.
All your notes, audio, and AI processing stay on your device — nothing is sent to any cloud service.

## Features

- **Voice Recording** — Capture spoken notes directly from your microphone
- **Offline Transcription** — Powered by Whisper (runs entirely on your CPU)
- **Local AI Chat** — Ask questions about your notes using a local LLM (Qwen2.5-3B, no internet required)
- **Knowledge Graph** — Visual map of how your notes relate to each other by tags, content similarity, and manual links
- **Light / Dark Theme** — Absolute black dark mode and absolute white light mode, toggled from the top bar

## Project Structure

```
notebook/
├── core/               Python backend (FastAPI + SQLite + Whisper + Chroma)
│   ├── main.py         API entry point
│   ├── audio.py        Microphone recording via sounddevice
│   ├── transcribe.py   Whisper speech-to-text
│   ├── notes.py        Note CRUD
│   ├── embeddings.py   Sentence embeddings + Chroma vector store
│   ├── graph.py        Knowledge graph generation
│   ├── llm.py          Local LLM (llama-cpp-python)
│   ├── links.py        Manual note links
│   ├── db.py           SQLite schema + migrations
│   └── tests/          pytest test suite (18 tests, all passing)
│
├── desktop/            Tauri + React desktop application (Windows/macOS/Linux)
│   ├── src/            React UI (App.jsx, index.css)
│   └── src-tauri/      Rust Tauri shell
│
├── android/            Android application (Phase 6, not yet active)
├── scripts/            Setup and utility scripts
│   ├── install_windows.bat   One-click Python backend setup
│   └── download_models.py    Download AI model weights
│
└── docs/               Architecture and design documents
```

## Getting Started

### 1. Install Python dependencies

Run the provided setup script from the project root:

```bat
scripts\install_windows.bat
```

This creates a virtual environment at `core\.venv` and installs all Python packages, including `sounddevice` (which bundles PortAudio on Windows automatically).

### 2. Download AI model weights

Model files are large and never committed to Git. Download them once:

```bat
python scripts\download_models.py
```

This downloads to `%APPDATA%\NoteWeave\models\` (~2.2 GB total, runs once, skips already-downloaded files).

### 3. Start the backend

```bat
core\.venv\Scripts\python.exe -m core.main
```

The backend finds a free port and writes a lockfile so the desktop app can discover it automatically.

### 4. Open the desktop app

Launch the NoteWeave desktop application from `installers\NoteWeave_0.1.0_x64-setup.exe` or run in dev mode:

```bat
cd desktop
npm install
npm run dev
```

---

## Recording Not Working?

The most common cause is that the Python backend is not running when you open the desktop app.
The desktop app (installed via `.msi` or `.exe`) is only the UI — it connects to the Python backend running locally on your machine.

**Fix**: Run steps 1–3 above, then relaunch the desktop app.

If you see a microphone permission error, make sure Windows has granted microphone access to the application.

---

## License

NoteWeave is licensed under the **GNU General Public License v3.0 (GPL-3.0)**.

You may freely use, modify, and distribute this software. Any distributed modifications must also be made available as open source under the same license. Credit must be given to the original author — **TheClairvoyantBeing** (https://github.com/TheClairvoyantBeing).

See the `LICENSE` file for full terms.
