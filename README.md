# NoteWeave (placeholder name — rename freely)

Offline-first voice notes app: record → transcribe locally (Whisper) → ask questions
over your notes with a local small language model (RAG) → browse notes as a knowledge
graph. No cloud dependency for the core loop.

> Voice cloning / text-to-speech is **not** part of this app's current scope.
> See `docs/09-RISKS-AND-OPEN-QUESTIONS.md` (OQ1) if that's actually a requirement —
> it needs a separate model family and a separate spec.

## For humans

- Start with `docs/01-PRD.md` for what this is and isn't.
- `docs/08-ROADMAP-PHASES.md` shows the build order and platform priority
  (Windows → Linux → Android → iOS-optional).
- `TASKS.md` is the live checklist — check it to see what's actually done vs. planned.

## For AI coding agents

Read `AGENTS.md` first. It tells you which order to read everything else in, and
the loop to follow for every task (implement → verify → commit → push → log).

## Repo layout

```
noteweave/
├── AGENTS.md              # agent entry point — read first
├── TASKS.md                # live task list + continuity log
├── docs/                   # PRD, architecture, standards, workflow, risks
├── core/                   # platform-agnostic engine (audio, whisper, LLM, graph, DB)
├── ui-desktop/             # Tauri desktop shell (Windows + Linux)
└── scripts/                # setup / build / model-download scripts
```

`core/` and `ui-desktop/` are currently empty placeholders — Phase 1 in `TASKS.md`
populates them. This is intentional: the scaffold and the plan come first.
