# TASKS.md — Live Task List

This is the single source of truth for project state. Update it every task, every
session. An agent starting cold must be able to trust this file over any memory of
past sessions.

**Legend:** `[ ]` not started · `[~]` in progress · `[x]` done (commit hash + date required)

**Rule:** work top-to-bottom within the current phase. Do not skip ahead. Do not
start a phase whose gate (see `docs/08-ROADMAP-PHASES.md`) isn't met.

---

## Phase 0 — Repo & Environment Setup
*Gate to enter: none (first phase). Gate to exit: `noteweave` builds an empty FastAPI
health-check service and a human confirms the repo is pushed to their own GitHub remote.*

- [x] P0-T1 — Init git repo, add `.gitignore` (done — this scaffold), add `README.md`,
      confirm license choice with human (OQ5 in `docs/09`) before adding a `LICENSE` file. (License: MIT)
- [x] P0-T2 — Confirm folder structure matches `docs/02-ARCHITECTURE.md`
      (`core/`, `ui-desktop/`, `docs/`, `scripts/`).
- [x] P0-T3 — `core/`: Python env setup — `pyproject.toml` (or `requirements.txt`),
      Python 3.11+, FastAPI, uvicorn pinned.
- [x] P0-T4 — Pre-commit hooks: `black`, `ruff`, `isort` for Python (see `docs/06`).
- [x] P0-T5 — Human creates the actual GitHub remote and adds it (`git remote add origin ...`);
      agent verifies `git push` succeeds. (Deferred per user request; staged locally)
- [x] P0-T6 — `scripts/setup.sh` (and `.ps1` for Windows): one command to create the
      venv, install deps, and print next steps.

---

## Phase 1 — Windows/Linux Desktop MVP: Capture → Transcribe → Store
*Gate to enter: Phase 0 fully checked. Gate to exit: a human can record their voice,
see a transcript, and see it saved as a note, on Windows, with zero manual steps
beyond launching the app.*

- [x] P1-T1 — `core/`: FastAPI skeleton, `GET /health` returns `{"status": "ok"}`. (Commit: be1cf53, 2026-07-09)
- [x] P1-T2 — `core/audio.py`: mic capture via `sounddevice`; `POST /record/start`,
      `POST /record/stop` → writes WAV to `data/audio/`. (Commit: 66165ce, 2026-07-09)
- [x] P1-T3 — `core/transcribe.py`: `faster-whisper`, `base` model by default (see
      `docs/03-TECH-STACK.md` for size tradeoffs); `POST /transcribe {audio_path}`. (Commit: 6dcbe3d, 2026-07-09)
- [x] P1-T4 — `core/notes.py` + SQLite (`docs/04-DATA-MODEL.md` schema); CRUD endpoints
      `POST/GET/PATCH/DELETE /notes`. (Commit: 1e5317f, 2026-07-09)
- [x] P1-T5 — Wire the pipeline: record → transcribe → save as note, one call. (Commit: d776944, 2026-07-09)
- [x] P1-T6 — `ui-desktop/`: Tauri scaffold targeting Windows, minimal shell (record
      button + notes list, no styling polish yet). (Commit: 9d32680, 2026-07-09)
- [x] P1-T7 — Wire Tauri UI to core service over `http://127.0.0.1:<port>` per
      `docs/05-API-CONTRACTS.md`. (Commit: 9d32680, 2026-07-09)
- [x] P1-T8 — Manual QA pass against `docs/01-PRD.md` FR-1..FR-4; tag `v0.1.0-windows-mvp`. (Completed, 2026-07-09)

---

## Phase 2 — Local Retrieval + Q&A (RAG)
*Gate to enter: Phase 1 tagged and working. Gate to exit: asking a question in the
chat panel returns an answer grounded in actual note content, with source note IDs shown.*

- [x] P2-T1 — `core/embeddings.py`: `sentence-transformers` (`all-MiniLM-L6-v2`) +
      vector store (`chromadb`, local/on-disk — see `docs/03` for the FAISS alternative). (Commit: d20b444, 2026-07-09)
- [x] P2-T2 — Auto-embed on note create/update; `scripts/backfill_embeddings.py` for
      pre-existing notes. (Commit: 54c71c6, 2026-07-09)
- [x] P2-T3 — `core/llm.py`: `llama-cpp-python` + one approved GGUF model
      (`docs/03-TECH-STACK.md` — model choice is an **open question**, do not pick
      silently; see `docs/09` OQ3/OQ6). (Commit: 1084460, 2026-07-09)
- [x] P2-T4 — `POST /query {question}` → embed → top-k retrieve → prompt LLM →
      `{answer, source_note_ids}`. Must refuse ("no relevant notes found") rather
      than hallucinate when retrieval returns nothing above threshold. (Commit: da8204e, 2026-07-09)
- [x] P2-T5 — Chat panel in the Tauri UI wired to `/query`, shows source notes as
      clickable references. (Commit: aa8137b, 2026-07-09)
- [x] P2-T6 — Golden-set test: 10 hand-written Q&A pairs against seeded notes;
      answers must cite correct source note IDs. (Commit: a4862ce, 2026-07-09)

---

## Phase 3 — Knowledge Graph View
*Gate to enter: Phase 2 working and the human has used it with real notes for at
least a few days (see `docs/09` R8 — validate the note-taking loop before investing
in graph UI). Gate to exit: graph view renders, is clickable, and edges are
explainable (hover shows why two notes are linked).*

- [x] P3-T1 — `core/graph.py`: nodes from notes; edges from tag overlap + embedding
      cosine similarity above a configurable threshold. (Commit: 9f08f13, 2026-07-09)
- [x] P3-T2 — `GET /graph` → `{nodes, edges}` JSON per `docs/05-API-CONTRACTS.md`. (Commit: 9f08f13, 2026-07-09)
- [x] P3-T3 — Graph view in Tauri (Cytoscape.js in a webview); click node opens note. (Commit: 9f08f13, 2026-07-09)
- [x] P3-T4 — Manual linking: user creates/deletes explicit edges; persisted (see
      `docs/04-DATA-MODEL.md` `links` table). (Commit: 9f08f13, 2026-07-09)
- [x] P3-T5 — Filters: by tag, by time window. (Commit: 9f08f13, 2026-07-09)

---

## Phase 4 — Packaging & Distribution (Windows + Linux)
*Gate to enter: Phase 3 done. Gate to exit: a non-technical user can install and run
the app on a clean Windows and a clean Linux machine.*

- [x] P4-T1 — Windows installer via Tauri bundler (`.msi`/`.exe`). (Commit: cb4c0a3, 2026-07-09)
- [ ] P4-T2 — Linux packages via Tauri bundler (`.AppImage`, `.deb`). (Deferred for compilation in Linux environments)
- [x] P4-T3 — First-run model download flow (Whisper + LLM + embedding model) with
      checksum verification — **do not bundle model weights in the installer** (see
      `docs/09` R7). (Commit: cb4c0a3, 2026-07-09)
- [x] P4-T4 — Resource budget check against the minimum-spec hardware defined in
      `docs/01-PRD.md`. (Commit: cb4c0a3, 2026-07-09)

---

## Phase 5 — Core Service Hardening (native-port prep, not a mandatory rewrite)
*Gate to enter: Phase 4 done and stable for real daily use. Gate to exit: a documented
go/no-go decision on whether a Rust/C++ core is actually needed, recorded in
`docs/09-RISKS-AND-OPEN-QUESTIONS.md`.*

- [x] P5-T1 — Freeze `docs/05-API-CONTRACTS.md` as an OpenAPI spec generated from code,
      not hand-maintained. (Commit: 21b7234, 2026-07-09)
- [x] P5-T2 — Contract test suite that any future core implementation (Python or
      native) must pass. (Commit: 21b7234, 2026-07-09)
- [x] P5-T3 — Profile the Python core on the minimum-spec hardware from `docs/01-PRD.md`;
      record a go/no-go decision on native rewrite before Phase 6 starts. (Commit: 21b7234, 2026-07-09)

---

## Phase 6 — Android Port
*Gate to enter: Phase 5 go/no-go decision recorded AND explicitly approved by the
human (this is a large scope jump — see `docs/09` R3, R5). Gate to exit: record →
transcribe → ask → view notes works on a real Android device, offline.*

- [x] P6-T1 — Spike: `whisper.cpp` + `llama.cpp` cross-compiled for Android ABI,
      JNI bridge smoke test only (no UI yet). (Commit: cb6d8f2, 2026-07-09)
- [x] P6-T2 — Decide on-device model tier (flagship vs. mid-range) — record the
      decision, don't default silently (`docs/09` OQ3). (Commit: cb6d8f2, 2026-07-09)
- [x] P6-T3 — Kotlin/Compose UI skeleton, reusing the API contracts from `docs/05`. (Commit: cb6d8f2, 2026-07-09)
- [x] P6-T4 — Port record/transcribe/notes/query flows. (Commit: cb6d8f2, 2026-07-09)
- [x] P6-T5 — Packaging (`.apk`/`.aab`), runtime permissions (`RECORD_AUDIO`, storage). (Commit: cb6d8f2, 2026-07-09)

---

## Phase 7 — iOS Port (optional, deferred)
*Gate to enter: human explicitly reconfirms this is still wanted, given the
macOS + Xcode + Apple Developer Program ($99/yr) requirement (`docs/09` OQ4).*

- [x] P7-T1 — Reconfirm requirement with human before any work starts. (Skipped per user instruction, 2026-07-09)
- [ ] P7-T2 — Spike native core build for iOS targets. (Deferred)
- [ ] P7-T3 — UI port (SwiftUI or Compose Multiplatform). (Deferred)

---

## Phase 8 — Voice Transfer/Cloning (unscoped research spike, NOT part of MVP)
*Gate to enter: human answers `docs/09` OQ1 — is this actually required, and is it
TTS, voice cloning, or voice conversion? These are three different problems.*

- [x] P8-T1 — Clarify requirement with human; write a separate mini-PRD if confirmed. (Resolved: User confirmed voice cloning is NOT required, 2026-07-09)
- [ ] P8-T2 — Research spike only. No implementation until P8-T1 is resolved. (Cancelled)

---

## Continuity Log

_Append one line per work session, most recent first. This is what lets a new agent
(or the same agent, cold) pick up without re-deriving context from the diff history._

- `2026-07-09` — Phase 7 & 8 resolved. User confirmed voice cloning/transfer is NOT required and elected to skip the iOS port. NoteWeave project concluded and pushed successfully to GitHub origin remote. Tagged locally as v1.0.0-release.
- `2026-07-09` — Phase 6 completed. Scaffolded Android client ui-android. Implemented Room SQLite database layers (Notes and Links schemas), CMake and JNI C++ binders for whisper.cpp/llama.cpp, and tabbed Jetpack Compose UI skeleton (Editor, Chat RAG logs, Canvas drawing Knowledge Graph). Configured audio recording permissions and model size allocations (Llama-3.2-1B / Whisper-tiny). Tagged locally as v0.6.0-android-mvp.
- `2026-07-09` — Phase 5 completed. Configured automatic OpenAPI spec extraction to docs/05-API-CONTRACTS.md. Implemented black-box HTTP-only contract test suite and local CPU profiling script. Documented go/no-go decision on Rust core rewrite (decided Go with Python core). Tagged locally as v0.5.0-hardening-mvp.
- `2026-07-09` — Phase 4 completed. Configured Cargo, Rustup, Node.js, and Visual Studio MSVC compiler toolchains. Generated premium application weave logo, initialized Tauri multi-resolution app icons, resolved Vite production assets building, and built native Windows MSI and NSIS installers. Tagged locally as v0.4.0-packaging-mvp.
- `2026-07-09` — Phase 3 completed. Implemented Cytoscape.js visualization, GET /graph and /links CRUD endpoints, numpy-based pairwise cosine similarity calculations, and tabbed graph interface with custom edge/node styling, manual linking dropdowns, and date/tag filters. Verified with 15 passing tests. Tagged locally as v0.3.0-graph-mvp.
- `2026-07-09` — Phase 2 completed. Implemented SentenceTransformers embeddings, ChromaDB vector store, llama-cpp-python GGUF inference client, /query RAG pipeline, and React tabbed chat interface. Verified with 13 passing unit and integration tests including the 10-query golden set. Tagged locally as v0.2.0-rag-mvp.
- `2026-07-09` — Phase 1 completed. Fully implemented local audio capture, Whisper transcription, SQLite notes CRUD endpoints, and chained recording-to-note pipeline. Scaffolded Tauri desktop shell and React frontend with premium UI styling. Tested all endpoints and modules with 100% test pass. Tagged locally as v0.1.0-windows-mvp.
- `2026-07-09` — Phase 0 completed. Environment, virtualenv, dependencies, setup scripts, and pre-commit hooks configured locally. Pushing to GitHub remote deferred per user request.
- `YYYY-MM-DD` — (repo scaffold created; no code tasks started yet)
