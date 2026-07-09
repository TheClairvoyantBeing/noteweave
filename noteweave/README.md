# NoteWeave

Offline-first voice notes app: record → transcribe locally (Whisper) → ask questions
over your notes with a local small language model (RAG) → browse notes as a knowledge
graph. No cloud dependency for the core loop.

## Builds & Installers

> [!IMPORTANT]
> All built desktop installation packages (`.exe` and `.msi`) are placed in the `installers/` folder located outside the main project repository directory (`../installers/`) to keep the source workspace clean.

## Coding Standards: The Power of Ten

This codebase is developed following the core architectural principles adapted from the NASA/JPL **"Power of Ten"** rules for safety-critical coding:
1. **Simple Control Flow**: Zero recursion, straightforward call graphs, no complex dynamic code execution.
2. **Predictable Loops**: All iterators have fixed or bounded termination checks.
3. **No Memory Leaks**: Memory scopes are minimized. DB connections, files, and resources are closed explicitly.
4. **Short Modular Functions**: Functions are kept under ~60 lines to remain easily testable.
5. **Defensive Assertions**: Crucial parameters and state properties assert constraints to prevent unexpected logic drift.
6. **Small Variable Scope**: Variables are bounded to minimal local scopes.
7. **Check Return Values & Inputs**: API endpoints, arguments, and helper outputs validate constraints explicitly.
8. **Minimal Meta-programming**: Clean, explicit structures with zero magic overrides.
9. **Simple Data Access**: Shallow reference hierarchies.
10. **Zero Warnings Policy**: Lint checks (`ruff`, `black`, `isort`) are enforced on every commit with zero warning tolerance.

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

