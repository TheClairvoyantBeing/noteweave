# Changelog

All notable changes to NoteWeave are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-22

### Added
- Modular FastAPI route modules: `core/routes_audio.py`, `core/routes_notes.py`, `core/routes_chat.py`, and `core/routes_graph.py` (all registered in `core/pyproject.toml` `py-modules`), slimming `core/main.py` from 708 lines to a compact entrypoint shell.
- Negative security regression tests in `core/tests/test_security.py` covering oversized `Content-Length`, oversized streamed payloads, and bad SHA-256 hash cleanup in both `core/utils.py` and `scripts/download_models.py`.

### Security
- Enforced `MAX_DOWNLOAD_BYTES` (5 GiB ceiling), `Content-Length` pre-check, and **mandatory** 64-char hex SHA-256 verification on `core/utils.py::download_file_verified`, `scripts/download_models.py::download_file`, and `core/llm.py` (`NOTEWEAVE_LLM_SHA256` / `NOTEWEAVE_WHISPER_SHA256` required; partial files unlinked on failure).
- Expanded Ruff lint rules in `core/pyproject.toml` to include `S110`.
- Replaced all 3 silent `except ...: pass` blocks (`core/main.py`, `core/utils.py`, `core/tests/test_contract.py`) with `logger.warning` / explicit error capture.

### Changed
- Fixed `mypy 2.5.0` duplicate module error by running `mypy --explicit-package-bases core --ignore-missing-imports` in `.github/workflows/ci.yml` and fixed all type annotation issues in `core/audio.py`, `core/embeddings.py`, `core/notes.py`, `core/llm.py`, and `core/tests/test_main.py`.
- Switched `.github/workflows/ci.yml` frontend installation from `npm install` to `npm ci --no-audit --no-fund`.
- Refactored oversized functions (`list_notes`, `create_note`, `_calculate_graph_edges`, `transcribe_audio`, `download_file`) into focused `<= 60`-line helpers.
- Updated `README.md` structure, test counts (`25 tests across 10 files`), and golden-set grounding suite summary.
- Bumped `core/pyproject.toml`, `desktop/package.json`, and `desktop/src-tauri/tauri.conf.json` to `1.0.0`.

## [0.1.0] - 2026-12-21

### Added
- GitHub Actions CI workflow (`.github/workflows/ci.yml`) covering Python backend (`uv 0.14.0`, `ruff 0.17.7`, `mypy 2.5.0`, `pytest 9.2.0`) and React desktop frontend build with `permissions: contents: read`.
- Security regression tests (`core/tests/test_security.py`) for path traversal, non-WAV rejection, cross-origin mutations, and SHA-256 download verification.
- `SECURITY.md` documenting loopback-only threat model, CSP, audio containment, and model download verification.
- ARIA/role landmarks and labels across `desktop/src/App.jsx`.

### Security
- Enforced `audio_path` containment (`is_relative_to(audio_dir)`) and `.wav` extension validation on `POST /transcribe`.
- Added loopback `Origin` mutation guard rejecting non-loopback cross-origin `POST`/`PUT`/`PATCH`/`DELETE` requests with HTTP `403`.
- Replaced `"csp": null` in `desktop/src-tauri/tauri.conf.json` with a restrictive local Content Security Policy.
- Added HTTP timeout (60s) and optional SHA-256 verification (`download_file_verified`, `NOTEWEAVE_LLM_SHA256`) for remote model downloads.
- Replaced all 150 non-test runtime `assert` statements across `core/` and `scripts/download_models.py` with explicit `ValueError` checks.
- Replaced silent `except Exception: pass` blocks in `core/embeddings.py` and `except OSError: pass` in `core/main.py` with `logger.warning`.

### Changed
- Fixed `core/pyproject.toml` `py-modules` to include all 10 core modules.
- Fixed `.pre-commit-config.yaml` file regex (`^(core|scripts)/.*\.py$`, `pre-commit 4.7.0`, `ruff v0.17.7`).
- Aligned `README.md` structure and test count (`23 tests across 9 files`).

### Removed
- Removed unused `desktop/src-tauri/icons/ios/` icons (18 PNGs; iOS target unused in `tauri.conf.json`).
