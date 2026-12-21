# Changelog

All notable changes to NoteWeave are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
