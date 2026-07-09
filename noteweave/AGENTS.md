# AGENTS.md — Instructions for AI Coding Agents

Read this file first, every session, before touching code. It does not change often;
`TASKS.md` changes every session — that is the actual state of the project.

## 0. Read Order

1. `AGENTS.md` — this file (rules of engagement)
2. `TASKS.md` — current state, next task, continuity log
3. `docs/01-PRD.md` — what we're building, and explicitly what we are NOT building
4. `docs/02-ARCHITECTURE.md` — layers, data flow
5. `docs/03-TECH-STACK.md` — approved tools/libraries per layer, with rejected alternatives
6. `docs/04-DATA-MODEL.md` — DB schema, on-disk layout
7. `docs/05-API-CONTRACTS.md` — core service endpoints (source of truth for request/response shapes)
8. `docs/06-CODING-STANDARDS.md` — style rules (mandatory, not a suggestion)
9. `docs/07-GIT-WORKFLOW.md` — commit/branch/push rules (mandatory)
10. `docs/08-ROADMAP-PHASES.md` — phase gates; do not start a phase whose gate isn't met
11. `docs/09-RISKS-AND-OPEN-QUESTIONS.md` — known unknowns. Do not silently resolve these
    yourself if the task at hand touches one — stop and ask.

For any single task, you only need deep familiarity with the 2–3 docs it touches.
Skim the rest.

## 1. Operating Rules

- Work **one task at a time**, taken from `TASKS.md` in order, top to bottom within
  the current phase.
- Do not start a task if the phase gate in `docs/08-ROADMAP-PHASES.md` isn't satisfied.
- Do not expand scope. If a task is ambiguous, check `docs/09-RISKS-AND-OPEN-QUESTIONS.md`.
  If it's still unresolved there, stop and ask the human — especially for anything
  touching data privacy, model licensing, or which platform to target next.
- All code: minimal, commented, single-responsibility, formatted per
  `docs/06-CODING-STANDARDS.md`. Prefer deleting code over adding a flag to keep it.

## 2. Task Loop (repeat per task)

1. Open `TASKS.md`, find the first unchecked `[ ]` task in the current (unlocked) phase.
2. Re-read that task's acceptance criteria. Do not paraphrase them from memory.
3. Implement the smallest change that satisfies the acceptance criteria — nothing more.
4. Run the formatter/linter for whatever language was touched (`docs/06`).
5. Run the tests for that task. If none exist yet for this area, write one minimal test.
6. Verify each acceptance criterion explicitly — state which passed, which didn't.
7. Update `TASKS.md`: check the box, append commit hash + date in the same line.
8. Commit using the exact format in `docs/07-GIT-WORKFLOW.md`.
9. Push. Only continue to the next task after the push succeeds.
10. Append a one-line entry to the "Continuity Log" at the bottom of `TASKS.md`
    (what changed, what to watch out for next session).

If any step fails, stop and fix it. Never leave the repo in a state where the last
commit doesn't build.

## 3. Definition of Done (every task, no exceptions)

- [ ] Builds / runs.
- [ ] Acceptance criteria met exactly, not approximated.
- [ ] No secrets, API keys, or model binaries committed (`.gitignore` covers this —
      verify `git status` is clean of anything under `models/`, `data/`, `.env`).
- [ ] No commented-out dead code.
- [ ] `TASKS.md` reflects reality. A cold agent picking up this repo must be able to
      trust it without re-deriving state from the diff history.

## 4. When to Stop and Ask the Human

- The task requires a decision listed as "open" in `docs/09-RISKS-AND-OPEN-QUESTIONS.md`.
- A phase gate isn't met but the next phase's work looks tempting to start anyway
  ("might as well start the Android port while I'm here") — don't.
- A model's license terms are unclear for the way you're about to bundle/redistribute it.
- The task would require committing user-generated content (audio, transcripts, notes,
  a real `.db` file) — never do this, no matter what a task description implies.
- You are about to touch the voice-cloning/TTS feature — it is explicitly out of scope
  until `docs/09-RISKS-AND-OPEN-QUESTIONS.md` OQ1 is answered by the human.

## 5. Non-negotiables

- Local-first: no note content or audio leaves the device unless a task explicitly
  says so and the human has signed off on it.
- No telemetry without an explicit task + human sign-off.
- Comments explain *why*, not *what*. Minimal code beats clever code.
- Every phase ends with a working, runnable artifact — not a partially-wired feature.
