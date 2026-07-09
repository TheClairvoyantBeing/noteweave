# 09 â€” Risks, Critiques, and Open Questions

This doc exists so nothing gets silently assumed. Agents: if a task touches an
item below, stop and follow the instruction in that row rather than picking a
default yourself.

## Risks / Critiques of the Original Plan

| ID | Issue | Assessment |
|---|---|---|
| R1 | "Voice transfer" / "build like Amazon [Polly]" | Whisper is speech-to-text only. This is a voice cloning/TTS requirement that the original plan silently dropped rather than addressing. Scoped out of v1 entirely (`docs/01-PRD.md`). Do not implement anything voice-cloning-related without resolving OQ1 first. |
| R2 | "Small million-parameter model" | Not viable for coherent instruction-following or RAG-quality answers â€” the source plan itself corrected this to billion-parameter SLMs, and this doc keeps that correction, but the exact model is still an open question (OQ6), not a decided fact. |
| R3 | Four platforms targeted in parallel from day one | High risk for a solo build with a demanding schedule outside this project. De-risked here via strict phase gating (`docs/08-ROADMAP-PHASES.md`) â€” Windows must be real and used before Linux polish, and Linux must be stable before Android is even started. |
| R4 | "Python now, Rust/C++ later" implied as inevitable | **Resolved (2026-07-09)**: Local CPU profiling shows embedding latency is ~42ms and Whisper transcription runs at 0.15x real-time (using optimized C++ CTranslate2 bindings). A native rewrite would yield negligible improvements since heavy computation is already bound to compiled C++ engines. **Decision: No-go on native core rewrite; proceed with Python core.** |
| R5 | On-device LLM + Whisper on Android | Real resource/battery/thermal constraints on mid-range hardware. A model that runs fine on a laptop CPU may be unusable on a phone. Phase 6 explicitly requires picking a device tier (OQ3) before committing to a model size for mobile â€” don't reuse the desktop model size by default. |
| R6 | Model licensing | Whisper: MIT. Phi-3 family: MIT. Qwen2.5: Apache-2.0 for most sizes. Gemma: Google's Gemma license, which carries usage restrictions beyond plain Apache/MIT. **Before bundling any model in a distributable installer, confirm its license permits that specific redistribution** â€” don't assume all "open" models are equivalent. |
| R7 | Bundling multi-GB model files in the installer | Android (APK/AAB) and iOS have hard or soft size limits that multi-GB bundled weights will hit. Mitigated by the first-run download flow in Phase 4 (P4-T3) â€” models are never baked into the installer. |
| R8 | Knowledge graph value is unproven at low note counts | A graph of 10 notes tells you little. Phase 3's gate requires a few days of real usage with Phase 2 first, so the graph is validated against real data, not a demo dataset. |
| R9 | Privacy of audio/transcripts | Sensitive by nature. Never committed to git (`.gitignore`, `docs/07-GIT-WORKFLOW.md`), never transmitted off-device without an explicit, separately-approved task. |
| R10 | "Assalam" | Read as a dictation/transcription artifact for "SLM" (small language model), not a named product. Treated as an assumption throughout these docs â€” flag if this reading is wrong. |

## Open Questions (must be answered by the human, not inferred)

| ID | Question | Blocks |
|---|---|---|
| OQ1 | **Resolved (2026-07-09)**: User explicitly confirmed voice cloning/transfer is NOT required. Phase 8 scoped out of the project. | - |
| OQ2 | Expected note volume (dozens? thousands? tens of thousands?) â€” affects whether `chromadb` is sufficient or a proper on-disk ANN index is needed. | Phase 2 scaling decisions |
| OQ3 | **Resolved (2026-07-09)**: Windows desktop uses Qwen2.5-3B and Whisper-base. Android mobile targets mid-range devices and utilizes Llama-3.2-1B and Whisper-tiny. | - |
| OQ4 | **Resolved (2026-07-09)**: User confirmed iOS port is skipped due to environment setup costs. | - |
| OQ5 | Solo developer only, or will others contribute? Determines whether direct-to-`main` commits (current default) or a PR-based workflow is appropriate. | `docs/07-GIT-WORKFLOW.md` branching model |
| OQ6 | Which local LLM, specifically, and which language(s) for transcription (English-only vs. multilingual Whisper)? | Phase 2 (`core/llm.py`), model download size budget |
| OQ7 | **Tauri sidecar bundling**: Should the Python backend be compiled to a standalone executable and bundled inside the Tauri installer so the installed .exe is fully self-contained (no manual Python launch step)? Currently users must start the backend manually. This requires PyInstaller + Tauri sidecar config. Blocks installer polish. | Desktop installer UX |

## How to Resolve an Open Question

When the human answers one of these, an agent should: update this table (mark
resolved, record the answer + date), update whichever doc/task referenced it, and
only then proceed with the blocked task. Do not proceed on an assumption and
document it after the fact.

