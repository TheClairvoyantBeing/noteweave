# 03 — Tech Stack Decisions

Every row is a decision, not a menu. If you disagree with one, change it here and
in `docs/09-RISKS-AND-OPEN-QUESTIONS.md`, not silently in code.

## Core Service (Phase 1–5)

| Layer | Choice | Why | Risk / Critique |
|---|---|---|---|
| Language | Python 3.11+ | Fastest path to a working ML pipeline; best library support for Whisper/LLM/embeddings; matches common existing skill. | Not directly portable to Android/iOS — this is *accepted*, not missed. The API-contract boundary (Phase 5) exists specifically to contain this. |
| Web framework | FastAPI + uvicorn | Async, auto-generates OpenAPI spec (needed for Phase 5 contract freeze), minimal boilerplate. | Overkill if this were staying single-user/single-process forever, but the auto-generated schema pays for itself at the native-port decision point. |
| Speech-to-text | `faster-whisper` (CTranslate2 backend) over vanilla `openai-whisper` | 2-4x faster on CPU, same accuracy, smaller memory footprint — matters for the "runs on a normal laptop" NFR. | Slightly less battle-tested than the original OpenAI package; pin a specific version. |
| Whisper model size | `base` default, `small`/`tiny` user-selectable | Balance of speed vs. accuracy on CPU-only baseline hardware. | Accuracy on accented/noisy audio may disappoint at `base` — expose the size as a setting, don't hardcode. |
| Local LLM runtime | `llama-cpp-python` (GGUF models) | CPU-friendly, quantized, no PyTorch/CUDA dependency required, works identically as a base for a future native port (`llama.cpp` is the same C++ library). | Slower than a GPU-native stack (vLLM/TGI) — acceptable given the offline/CPU-baseline requirement; revisit if GPU is confirmed available (`docs/09` OQ3). |
| LLM model | **Open question — do not hardcode.** Candidates: Phi-3.5-mini-instruct (3.8B), Qwen2.5-3B-Instruct, Gemma-2-2B-it. | Original request ("million-parameter model") is not viable for coherent RAG answers — corrected upward, but the exact model is still unresolved. | Gemma's license has redistribution restrictions (see `docs/09` R6) — verify before bundling. Qwen2.5 is Apache-2.0 at most sizes — simplest to redistribute. This needs a human decision (`docs/09` OQ6), not a default. |
| Embeddings | `sentence-transformers`, `all-MiniLM-L6-v2` | Small (~90MB), fast on CPU, well-proven for semantic search at this scale. | 384-dim vectors are fine for hundreds-to-low-thousands of notes; re-evaluate index type at higher volume (`docs/09` OQ2). |
| Vector store | `chromadb` (local, on-disk) | Zero-ops, embeds directly in the Python process, good enough at MVP scale. | FAISS is faster at scale but is an index, not a store — would need you to build the metadata layer yourself. Revisit only if OQ2 volume estimate is large. |
| Local DB | SQLite (stdlib `sqlite3`) | Zero-config, single file, perfectly adequate for single-user local data. | Do not reach for Postgres/etc. — that's solving a scale problem this app doesn't have. |
| Graph logic | `networkx` | Simple, well-documented graph construction; exports cleanly to JSON for the frontend. | Not meant to scale past a few thousand nodes — fine for personal notes. |

## Desktop UI (Windows + Linux, Phase 1–4)

| Layer | Choice | Why | Risk / Critique |
|---|---|---|---|
| Shell | Tauri 2.x (Rust) | Small binaries vs. Electron; gets Linux essentially for free once Windows UI exists; native webview. | Rust shell is a new language surface even if you never touch ML code in it — budget time for this even though "just the shell" sounds trivial. |
| Frontend | React (or Svelte — pick one and stay consistent) | Large ecosystem for the graph view (Cytoscape.js/D3 integrate cleanly). | Don't reach for a heavy state-management library (Redux etc.) for an app this size — see `docs/06-CODING-STANDARDS.md` minimalism rule. |
| Graph rendering | Cytoscape.js | Purpose-built for node/edge graphs with interaction, better fit than D3 for this specific use case. | D3 is more flexible but is a lower-level tool you'd be reinventing graph interactions on top of — not worth it here. |

## Deferred / Not Decided Yet

| Layer | Status | Notes |
|---|---|---|
| Native core (Rust/C++ rewrite of Python core) | Deferred to Phase 5 go/no-go | Only pursue if profiling on real target hardware shows the Python core is actually the bottleneck — don't rewrite preemptively. |
| Android inference stack | Deferred to Phase 6 | Planned: `whisper.cpp` + `llama.cpp` via JNI. Not started. |
| iOS inference stack | Deferred to Phase 7, optional | Same native libs, iOS build toolchain (needs macOS + Xcode). |
| Voice cloning / TTS | Out of MVP scope entirely | See `docs/01-PRD.md` Scope Correction and `docs/09` OQ1. |

## Explicitly Rejected (from the source plan)

- **Flutter + C++ core from day one** — correct long-term shape for 4-platform
  parity, wrong first step. Revisit once Phase 5 answers whether native is even
  necessary; if so, Flutter is still a reasonable choice for the mobile UI layer
  specifically, reusing the same C/C++ core.
- **.NET MAUI** — no first-class Linux support, which is an explicit requirement here.
- **PyQt6 for the desktop shell** — considered and workable, but Tauri was chosen
  because it doubles as the eventual template for whatever the mobile web-adjacent
  story ends up being, and produces smaller binaries.
