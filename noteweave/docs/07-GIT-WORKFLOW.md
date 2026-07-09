# 07 — Git Workflow

## What Agents Can and Cannot Do

Agents **cannot** create a GitHub remote or hold push credentials on your behalf.
The human must:
1. Create the GitHub repo (empty, no README/license auto-init, to avoid a merge conflict).
2. Run `git remote add origin <url>` locally, once.
3. Have `git` already authenticated (SSH key or a credential helper with a PAT).

After that, an agent running in your environment can commit and `git push` like
any other local git user — it is not doing anything you couldn't do by hand,
it's just doing it after every completed task instead of you remembering to.

## Branching

- Solo-dev default: commit directly to `main`, one task per commit, pushed
  immediately (matches the "push after each success" requirement). This is a
  deliberate choice for a single-developer project — see `docs/09` OQ5. If a second
  contributor joins, switch to `feat/<phase>-<task-id>-<short-desc>` branches +
  PRs, and update this file when that happens.

## Commit Message Format

Conventional Commits, referencing the task ID:

```
<type>(<scope>): <short description> [P#-T#]

<optional body: what changed and why, not a diff restatement>
```

Types: `feat`, `fix`, `docs`, `chore`, `test`, `refactor`.

Examples:
```
feat(core): add /transcribe endpoint using faster-whisper [P1-T3]
docs(tasks): check off P1-T3, log continuity note
chore(gitignore): exclude vector store artifacts
```

## The Push-Per-Task Rule

1. Finish one task from `TASKS.md` per the loop in `AGENTS.md`.
2. Commit (format above).
3. `git push`.
4. Only then check the box and update the Continuity Log in `TASKS.md` — ideally
   in the same commit as the code, so the two never drift apart. If they must be
   separate, the `TASKS.md` update commit comes immediately after, same session.
5. Move to the next task.

Never batch multiple tasks into one push. If a push fails (conflicts, auth), stop
and surface it — don't force-push over unknown remote state.

## Tagging

- Tag the end of each phase per the version hints in `TASKS.md` (e.g.
  `v0.1.0-windows-mvp` at the end of Phase 1). Tags are checkpoints a human can
  roll back to; phases are the natural boundary for them.

## What Never Gets Committed

Enforced by `.gitignore`, restated here because it matters:
- Model weights (`models/*.gguf`, `*.bin`, `*.onnx`) — downloaded at first run.
- User data — audio, transcripts, the actual `notes.db`, vector store contents.
- Secrets, `.env` files, API keys.
- Build artifacts (`target/`, `node_modules/`, `dist/`, `__pycache__/`).

If `git status` ever shows one of these as staged, stop and fix `.gitignore` or
the accidental `git add -f` before committing — do not commit "just this once."

## Recommended `.gitignore`

Already provided at repo root — see `/.gitignore`. Do not remove entries from it
without updating this doc and `docs/09-RISKS-AND-OPEN-QUESTIONS.md` R9.
