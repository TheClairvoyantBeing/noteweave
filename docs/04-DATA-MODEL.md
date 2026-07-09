# 04 — Data Model

## On-Disk Layout

```
<app_data_dir>/                    # Windows: %APPDATA%\NoteWeave\  Linux: ~/.local/share/noteweave/
├── db/
│   └── notes.db                   # SQLite — notes, tags, links
├── vectors/
│   └── chroma/                    # chromadb persistent store
├── audio/
│   └── 2026-07-09_14-32-01.wav    # raw recordings, timestamped filenames
├── models/                        # downloaded at first run, NEVER committed to git
│   ├── whisper-base/
│   ├── <llm-model>.gguf
│   └── all-MiniLM-L6-v2/
└── config.json                    # user settings: model sizes, thresholds, etc.
```

All of this is user data. `docs/07-GIT-WORKFLOW.md` and `.gitignore` both exclude
it — this is not optional, it's the privacy NFR from `docs/01-PRD.md`.

## SQLite Schema (`db/schema.sql`)

```sql
CREATE TABLE notes (
    id              TEXT PRIMARY KEY,       -- uuid4
    title           TEXT NOT NULL DEFAULT '',
    content         TEXT NOT NULL,
    created_at      INTEGER NOT NULL,        -- unix timestamp
    updated_at      INTEGER NOT NULL,
    tags            TEXT NOT NULL DEFAULT '[]',  -- JSON array of strings
    audio_path      TEXT,                    -- nullable: manual notes have none
    transcript_raw  TEXT,                    -- unedited Whisper output, kept for reference
    is_deleted      INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE links (
    id          TEXT PRIMARY KEY,
    source_id   TEXT NOT NULL REFERENCES notes(id),
    target_id   TEXT NOT NULL REFERENCES notes(id),
    reason      TEXT NOT NULL,               -- 'manual' | 'tag_overlap' | 'embedding_similarity'
    weight      REAL NOT NULL DEFAULT 1.0,
    created_at  INTEGER NOT NULL
);

CREATE INDEX idx_notes_created_at ON notes(created_at);
CREATE INDEX idx_links_source ON links(source_id);
CREATE INDEX idx_links_target ON links(target_id);
```

Notes:
- `tags` is a JSON array in a TEXT column rather than a separate `tags` table —
  deliberate minimalism per `docs/06-CODING-STANDARDS.md`; revisit only if tag-level
  querying (not just filtering) becomes a real requirement.
- `is_deleted` is a soft-delete flag — audio files and embeddings should be cleaned
  up by a scheduled/manual purge, not on every delete, to keep delete fast and undo-able.

## Vector Store (chromadb)

- One collection: `notes`.
- Each entry: `id = note.id`, `embedding = MiniLM(note.content)`, metadata
  `{created_at, tags}` for pre-filtering before similarity search.
- Re-embed on note content update (not on tag-only or title-only edits, to avoid
  unnecessary recompute).

## Config (`config.json`)

```json
{
  "whisper_model_size": "base",
  "llm_model_path": "models/<chosen>.gguf",
  "embedding_model": "all-MiniLM-L6-v2",
  "graph_similarity_threshold": 0.72,
  "language": "en"
}
```

`llm_model_path` is deliberately not hardcoded anywhere else — it's the one place
that changes if `docs/09` OQ6 (which model) resolves differently than the current
placeholder.
