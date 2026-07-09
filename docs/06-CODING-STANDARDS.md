# 06 — Coding Standards

Mandatory, not a style preference. Agents: verify against this checklist before
every commit.

## Minimal Code

- Write the smallest amount of code that satisfies the current task's acceptance
  criteria. Do not add configurability, abstraction layers, or "might need this
  later" code paths that no current task requires.
- No dead code. If a function isn't called, delete it — don't comment it out.
- Prefer stdlib/well-known libraries (see `docs/03-TECH-STACK.md`) over hand-rolled
  implementations, except for the app's actual core logic.
- One function, one responsibility. If a function needs a comment explaining its
  three separate jobs, split it into three functions instead.
- Flat over nested: prefer early returns over deep `if/else` nesting.

## Comments

- Comments explain **why**, not **what**. `# increment counter` above `i += 1` is
  noise — delete it. `# faster-whisper wants 16kHz mono; resample here to avoid a
  silent accuracy drop` is a real comment.
- Every module gets a one-line docstring at the top stating its single purpose.
- Every public function/endpoint gets a docstring: what it does, params, return
  shape, and any non-obvious failure mode (e.g. "raises nothing — returns
  `confidence: no_match` instead").
- No commented-out code, ever, in a committed file.

## Formatting (enforced via pre-commit, not manual review)

| Language | Formatter | Linter |
|---|---|---|
| Python | `black` | `ruff` (+ `isort` for imports) |
| Rust (Tauri shell) | `rustfmt` | `clippy` |
| TypeScript/JS (frontend) | `prettier` | `eslint` |
| Kotlin (Phase 6) | `ktlint` | — |

Pre-commit hook runs all of the above for touched file types. A commit with
formatting failures does not go in — fix, don't override.

## File & Folder Management

- One module = one responsibility (`audio.py` only does audio; it does not also
  know about the LLM).
- No file should mix unrelated concerns just for convenience — see
  `docs/02-ARCHITECTURE.md` for the intended module boundaries.
- Filenames: `snake_case.py` (Python), `kebab-case.tsx` (frontend), `PascalCase.kt`
  (Kotlin), matching each ecosystem's own convention rather than forcing one style
  everywhere.
- No file should exceed ~300 lines as a soft ceiling — if it does, that's a signal
  the module is doing more than one job; split it.
- Generated/downloaded artifacts (models, `node_modules`, `target/`, `.venv/`)
  never get committed — `.gitignore` enforces this; don't fight it with `git add -f`.
- User data (`data/`, `*.db`, audio files) never gets committed under any
  circumstance — see `docs/09-RISKS-AND-OPEN-QUESTIONS.md` R9.

## Tests

- Every task that adds a new endpoint or a new pure function gets at least one
  test. Not full coverage — a minimal test that would catch the task regressing.
- Tests live next to what they test (`core/tests/test_notes.py` for `core/notes.py`).
- No task is "done" with a failing or skipped test in the diff.

## Naming

- Names say what a thing is, not how it's implemented (`transcriber`, not
  `whisper_wrapper_v2`) — this matters because the LLM/Whisper backend may change
  (`docs/03-TECH-STACK.md`), and code shouldn't need renaming when it does.
