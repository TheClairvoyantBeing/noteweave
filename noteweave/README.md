# NoteWeave

Offline-first voice notes app: record → transcribe locally (Whisper) → ask questions
over your notes with a local small language model (RAG) → browse notes as a knowledge
graph. No cloud dependency for the core loop.

## Builds & Installers

> [!IMPORTANT]
> All built desktop installation packages (`.exe` and `.msi`) are placed in the `installers/` folder located outside the main project repository directory (`../installers/`) to keep the source workspace clean.

## Repo layout

```
noteweave/
├── LICENSE                 # GNU GPL v3.0 Copyleft License
├── README.md               # Main repository documentation
├── core/                   # Platform-agnostic engine (audio, whisper, LLM, graph, DB)
├── ui-desktop/             # Tauri desktop shell (Windows + Linux)
├── ui-android/             # Jetpack Compose mobile skeleton
└── scripts/                # setup / build / model-download scripts
```

