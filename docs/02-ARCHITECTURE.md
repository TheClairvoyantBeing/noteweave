# 02 — Architecture

## Guiding Decision

The source plan proposed jumping straight to a Flutter UI + C++ core (whisper.cpp
+ llama.cpp) to get "write once, export everywhere." That's the right *end state*
for Android/iOS, but it's the wrong *starting point*: it means writing a C++/Rust
ML core before any working product exists, which is a large, unforgiving first step.

Instead: a **local core service** (Python, versioned API contract) behind a thin
UI client. This gets a working Windows app fast, gets Linux almost for free (same
UI toolkit), and defers the native-core question to Phase 5 — where it becomes an
informed decision instead of an upfront bet.

## Layers

```mermaid
flowchart TB
    subgraph UI["UI Layer (per platform, thin client)"]
        WinLinux["Tauri + web frontend<br/>(Windows, Linux)"]
        Android["Kotlin/Compose<br/>(Phase 6)"]
        iOS["SwiftUI / Compose MP<br/>(Phase 7, optional)"]
    end

    subgraph Core["Core Service (Phase 1-5: Python/FastAPI, local only)"]
        API["HTTP API — docs/05-API-CONTRACTS.md"]
        Audio["Audio capture"]
        Whisper["Transcription (Whisper)"]
        Notes["Notes store"]
        Embed["Embeddings"]
        LLM["Local LLM (RAG Q&A)"]
        Graph["Graph builder"]
    end

    subgraph Storage["Local Storage"]
        SQLite[("SQLite — notes, tags, links")]
        Vectors[("Vector store — embeddings")]
        Files[("Filesystem — audio, models")]
    end

    WinLinux --> API
    Android -.Phase 6.-> API
    iOS -.Phase 7.-> API
    API --> Audio & Whisper & Notes & Embed & LLM & Graph
    Audio --> Files
    Whisper --> Files
    Notes --> SQLite
    Embed --> Vectors
    Graph --> SQLite
```

On Android/iOS, "the API" isn't a remote call to the same running service — it's
the same *contract* re-implemented on-device (see Phase 6/7 gates in
`docs/08-ROADMAP-PHASES.md`), because a background Python process is impractical on
mobile. This is why the API contract is frozen in Phase 5 before mobile work starts:
it's the thing that stays constant across a language change.

## Data Flow 1 — Record → Transcribe → Store

```mermaid
sequenceDiagram
    participant U as User (UI)
    participant A as Audio module
    participant W as Whisper
    participant N as Notes store
    participant E as Embeddings

    U->>A: POST /record/start
    U->>A: POST /record/stop
    A-->>U: audio_path
    U->>W: POST /transcribe {audio_path}
    W-->>U: {text, segments}
    U->>N: POST /notes {content, audio_path, ...}
    N-->>E: on save, trigger embedding
    E-->>N: vector stored, linked by note_id
```

## Data Flow 2 — Ask a Question (RAG)

```mermaid
sequenceDiagram
    participant U as User (UI)
    participant E as Embeddings
    participant V as Vector store
    participant L as Local LLM

    U->>E: POST /query {question}
    E->>V: embed(question), top_k search
    V-->>L: matching notes (context)
    L-->>U: {answer, source_note_ids}
    Note over U,L: If no match above threshold,<br/>respond "no relevant notes found" — never hallucinate.
```

## Repo Layout

```
noteweave/
├── AGENTS.md
├── README.md
├── TASKS.md
├── docs/
├── core/                    # Python core service (Phase 1+)
│   ├── main.py              # FastAPI app entrypoint
│   ├── audio.py
│   ├── transcribe.py
│   ├── notes.py
│   ├── embeddings.py
│   ├── llm.py
│   ├── graph.py
│   └── db/
│       └── schema.sql
├── ui-desktop/               # Tauri app (Windows + Linux)
│   ├── src-tauri/            # Rust shell
│   └── src/                  # web frontend
└── scripts/
    ├── setup.sh / setup.ps1
    ├── download_models.py
    └── backfill_embeddings.py
```

`android/` and `ios/` directories are intentionally not created yet — they appear
in Phase 6/7 per `docs/08-ROADMAP-PHASES.md`, not before.

## Why not run the core service on Android directly?

Embedding a full Python interpreter on Android (e.g. Chaquopy) is possible but adds
significant APK size and startup-time overhead, and complicates using `llama.cpp`/
`whisper.cpp` at native speed. The straighter path, once mobile is actually gated in,
is calling the same C/C++ inference libraries directly via JNI, with UI-layer logic
re-implemented in Kotlin against the same API contract. This is recorded here as
the current plan, not as a promise — Phase 5's go/no-go decision may change it.
