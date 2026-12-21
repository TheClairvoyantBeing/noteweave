# Security Policy

## Scope & Threat Model

NoteWeave is an **offline-first, single-user** desktop application (Tauri 2 + React 18 UI talking to a loopback FastAPI sidecar bound strictly to `127.0.0.1`). It is designed for local personal use and is not intended to be exposed to external networks.

### Built-in Controls
- **Loopback bind & origin guard:** The FastAPI core service binds exclusively to `127.0.0.1` on an ephemeral port and rejects mutating requests (`POST`, `PUT`, `PATCH`, `DELETE`) from non-loopback `Origin` headers with HTTP `403`.
- **WebView Content Security Policy:** `desktop/src-tauri/tauri.conf.json` enforces a restrictive CSP (`default-src 'self'`, `script-src 'self'`, `connect-src 'self' http://127.0.0.1:* http://localhost:*`, `object-src 'none'`, `frame-ancestors 'none'`).
- **Audio path containment:** `POST /transcribe` rejects null bytes, paths escaping `%APPDATA%/NoteWeave/audio` (via `Path.resolve().is_relative_to(audio_dir)`), and non-`.wav` extensions with HTTP `400`.
- **Verified model downloads:** Remote model downloads (`core/utils.py`, `core/llm.py`, `scripts/download_models.py`) enforce a 60-second HTTP socket timeout, support optional SHA-256 verification (`NOTEWEAVE_LLM_SHA256`), and unlink partial/mismatched files.
- **Optimization-safe validation:** Runtime validation uses explicit `ValueError` checks rather than `assert` statements so checks remain active under `python -O`.

### Known Limitations
- No user authentication or TLS is used over loopback (`127.0.0.1`).
- Initial one-time model downloads fetch weights from Hugging Face over HTTPS; pinning expected SHA-256 digests is recommended in managed environments.
- Bundled sidecar binary packaging (`externalBin: binaries/noteweave-core`) requires platform-specific builds before distributing installers.

## Reporting a Vulnerability

Please report suspected security issues privately via GitHub Security Advisories for this repository rather than opening a public issue.
