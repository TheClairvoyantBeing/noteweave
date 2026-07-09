# 05 — Core Service API Contracts

Local HTTP only (`127.0.0.1`, random free port on launch, written to a lockfile the
UI reads on startup — never hardcode a port). This is the boundary every UI client
(Tauri now, Kotlin/Swift later) talks across. From Phase 5 onward this file is
generated from the FastAPI OpenAPI schema, not hand-maintained — treat this version
as the initial spec to build against.

## Health

`GET /health` → `{"status": "ok"}`

## Recording

`POST /record/start` → `{"session_id": "uuid"}`

`POST /record/stop {"session_id": "uuid"}` → `{"audio_path": "audio/2026-07-09_....wav"}`

## Transcription

`POST /transcribe {"audio_path": "..."}` →
```json
{"text": "full transcript", "segments": [{"start": 0.0, "end": 3.2, "text": "..."}]}
```

## Notes (CRUD)

`POST /notes {"content": "...", "title": "", "tags": [], "audio_path": null}` → note object

`GET /notes?query=&tag=&limit=&offset=` → `{"notes": [...], "total": N}`

`GET /notes/{id}` → note object

`PATCH /notes/{id} {"content"?, "title"?, "tags"?}` → updated note object
(re-triggers embedding if `content` changed)

`DELETE /notes/{id}` → `{"deleted": true}` (soft delete — sets `is_deleted`)

`POST /notes/from-recording {"session_id": "uuid"}` — convenience endpoint chaining
stop → transcribe → create note in one call (Phase 1, P1-T5).

## Query (RAG)

`POST /query {"question": "..."}` →
```json
{
  "answer": "...",
  "source_note_ids": ["id1", "id2"],
  "confidence": "grounded"
}
```
If no note scores above the similarity threshold: `"confidence": "no_match"` and
`"answer"` explicitly states nothing relevant was found — the client must not
present this as a normal answer.

## Graph

`GET /graph?tag=&since=` →
```json
{
  "nodes": [{"id": "...", "title": "...", "tags": [...]}],
  "edges": [{"source": "...", "target": "...", "reason": "embedding_similarity", "weight": 0.81}]
}
```

`POST /links {"source_id", "target_id", "reason": "manual"}` → link object

`DELETE /links/{id}` → `{"deleted": true}`

## Error Shape (all endpoints)

```json
{"error": {"code": "NOT_FOUND", "message": "human-readable, no stack traces"}}
```

Never leak file paths, stack traces, or model internals in error responses —
this becomes user-facing surface even in a local-only app.
