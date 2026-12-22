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
noteweave/
├── core/               Python backend (FastAPI + SQLite + Whisper + Chroma)
│   ├── main.py         API entry point, lifespan, CORS origin guard
│   ├── routes_audio.py Recording & local transcription endpoints
│   ├── routes_notes.py Note CRUD & recording-to-note endpoints
│   ├── routes_chat.py  RAG /query endpoint
│   ├── routes_graph.py Knowledge graph & manual link endpoints
│   ├── audio.py        Microphone recording via sounddevice
│   ├── transcribe.py   Whisper speech-to-text
│   ├── notes.py        Note CRUD
│   ├── embeddings.py   Sentence embeddings + Chroma vector store
│   ├── graph.py        Knowledge graph generation
│   ├── llm.py          Local LLM (llama-cpp-python)
│   ├── links.py        Manual note links
│   ├── utils.py        App data paths & verified downloads
│   ├── db.py           SQLite schema + migrations
│   └── tests/          pytest test suite (25 tests across 10 files)
│
├── desktop/            Tauri + React desktop application (Windows/macOS/Linux)
│   ├── src/            React UI (App.jsx, index.css)
│   └── src-tauri/      Rust Tauri shell
│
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

Launch the NoteWeave desktop application from `installers\NoteWeave_1.0.0_x64-setup.exe` or run in dev mode:

```bat
cd desktop
npm ci
npm run dev
```

---

## Testing & Retrieval Verification

```bat
pytest core/tests -q
```

- **Test suite:** 25 tests across 10 files (unit, security regression, black-box HTTP contract, and RAG golden-set tests).
- **Golden-set grounding suite (`core/tests/test_rag.py`):** 10 queries over 5 seeded SQLite notes with mocked vector/LLM responses verifying citation grounding (`similarity >= 0.72`) and abstention: 9/9 grounded queries cite the exact expected note IDs and 1/1 unmatched query abstains with `confidence: "no_match"`. *(Contract/grounding check; live embedding recall depends on the installed sentence-transformers model and corpus.)*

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
