# 01 — Product Requirements Document (PRD)

## Vision

A local-first app that turns spoken thoughts into searchable, linkable, queryable
notes — record, get a transcript, ask questions over your accumulated notes, and see
how they connect — without sending audio or note content to a cloud service.

## Problem Statement

Voice memos are easy to capture and hard to use later: they're not searchable,
not connected to each other, and answering "what did I say about X last month"
means re-listening to everything. This app closes that loop locally.

## Scope Correction (read this before anything else)

The originating request mixed two unrelated capabilities:

1. **Speech-to-text** (Whisper) — turning your voice into a transcript. ✅ In scope.
2. **"Voice transfer"** — this reads as voice cloning or voice conversion (e.g. an
   Amazon-Polly-like capability), which is a *text-to-speech / voice synthesis*
   problem. Whisper cannot do this; it is an entirely different model family and a
   separate engineering effort. ❌ Not in scope for this PRD. Tracked as Phase 8,
   gated on human clarification (`docs/09-RISKS-AND-OPEN-QUESTIONS.md`, OQ1).

If voice cloning genuinely is a requirement, it needs its own PRD — don't assume
it falls out of the Whisper work for free, because it doesn't.

## Goals (v1 / MVP)

- Record voice, get an accurate local transcript, with zero cloud round-trip.
- Store transcripts as structured, searchable notes.
- Ask natural-language questions over your own notes and get grounded answers
  (with source note references, not hallucinated ones).
- Visualize notes as a knowledge graph (nodes = notes, edges = relationships).
- Run fully offline after initial model download.
- Ship first on Windows, then Linux, with a clear (not yet executed) path to
  Android and optionally iOS.

## Non-Goals (v1)

- Voice cloning / text-to-speech / voice conversion (see above).
- Real-time streaming transcription (batch record-then-transcribe is sufficient for v1).
- Multi-device sync or cloud backup.
- Multi-user / collaboration features.
- Mobile-first UI polish (mobile ships once desktop is validated, per
  `docs/08-ROADMAP-PHASES.md`).

## Target User (v1)

A single user, personal use, technical enough to run an installer and grant mic
permissions. Not designed for non-technical mass distribution yet.

## Platform Priority

Windows (primary, full MVP) → Linux (near-free once Tauri UI exists) → Android
(gated, separate scope jump) → iOS (optional, gated on Apple dev account + macOS
availability).

## Functional Requirements

**Capture**
- FR-1: User can start/stop a voice recording from the UI.
- FR-2: Recording is saved locally as a WAV file with a timestamped filename.

**Transcription**
- FR-3: Recorded audio is transcribed locally via Whisper (no network call).
- FR-4: Transcript is editable by the user after generation (Whisper isn't perfect).

**Notes**
- FR-5: Each transcript becomes a note with: id, title, content, timestamp, tags,
  source audio path.
- FR-6: User can create/edit/delete notes manually (not just from voice).
- FR-7: Full-text search across notes.

**Retrieval / Q&A**
- FR-8: User can ask a natural-language question; system retrieves relevant notes
  by embedding similarity and generates an answer using a local LLM.
- FR-9: Every answer shows which note(s) it drew from. If no notes are relevant
  above a similarity threshold, the system says so — it does not guess.

**Knowledge Graph**
- FR-10: Notes are shown as nodes in an interactive graph.
- FR-11: Edges are drawn from shared tags and/or embedding similarity, and are
  explainable on hover/click (why are these connected?).
- FR-12: User can manually add/remove edges.

**Cross-platform**
- FR-13: Core note/transcription/query data model and API contract are
  platform-agnostic so each platform UI is a thin client (see `docs/02-ARCHITECTURE.md`).

## Non-Functional Requirements

- NFR-1 (Privacy): No note content, transcript, or audio leaves the device by
  default. Any future network feature requires an explicit opt-in.
- NFR-2 (Offline): Core loop (record/transcribe/store/query/graph) works with no
  internet connection after models are downloaded once.
- NFR-3 (Performance, Windows desktop baseline): transcription of a 1-minute clip
  completes in under 30s on a CPU-only quad-core machine using the `base` Whisper
  model. (Revisit once real hardware is confirmed — see `docs/09` OQ3.)
- NFR-4 (Resource budget): total on-disk model footprint (Whisper + LLM +
  embedding model) should target well under 5 GB for the default configuration,
  to keep first-run download and Android/iOS feasibility realistic.
- NFR-5 (Data integrity): notes and their embeddings must never silently desync —
  an embedding backfill script must exist for any schema change.

## Success Criteria (v1 exit)

- A real recording → transcript → note → graph-visible flow works end to end on
  Windows with no manual file editing.
- At least one week of real personal use with ≥20 real notes, and the Q&A feature
  correctly answers at least 8/10 hand-written test questions against them.

## Assumptions (flag if wrong)

- Single user, single device, no sync — see NFR-1.
- English-first transcription; multilingual is a later decision (`docs/09` OQ6).
- CPU-only baseline hardware; GPU acceleration is a bonus, not a requirement.
