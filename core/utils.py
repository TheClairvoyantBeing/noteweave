"""Common utilities for the NoteWeave core service."""

import hashlib
import os
import sys
import urllib.request
from pathlib import Path

DOWNLOAD_CHUNK_SIZE = 65536
DEFAULT_DOWNLOAD_TIMEOUT = 60.0


def get_app_data_dir() -> Path:
    """Resolves the user's local application data directory based on operating system.

    Returns:
        Path: Path to the NoteWeave application data directory.
    """
    if not (sys.platform in ('win32', 'linux', 'darwin')):
        raise ValueError('Unsupported OS platform')
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        if base:
            res = Path(base) / "NoteWeave"
            if not (isinstance(res, Path)):
                raise ValueError('Result must be a Path object')
            return res
    res = Path.home() / ".local" / "share" / "noteweave"
    if not (isinstance(res, Path)):
        raise ValueError('Result must be a Path object')
    return res


def get_lockfile_path() -> Path:
    """Returns the path to the dynamic port lockfile.

    Returns:
        Path: Path to core.lock.
    """
    res = get_app_data_dir() / "core.lock"
    if not (isinstance(res, Path)):
        raise ValueError('Lockfile path must be a Path')
    if not (res.name == 'core.lock'):
        raise ValueError('Lockfile filename must be core.lock')
    return res


def download_file_verified(
    url: str,
    dest: Path,
    *,
    expected_sha256: str | None = None,
    timeout: float = DEFAULT_DOWNLOAD_TIMEOUT,
) -> Path:
    """Download an HTTP(S) file with timeout and optional SHA-256 verification."""
    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        raise ValueError("Download URL must use http:// or https://")
    if timeout <= 0:
        raise ValueError("Download timeout must be positive")
    dest.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            with dest.open("wb") as target:
                while chunk := response.read(DOWNLOAD_CHUNK_SIZE):
                    digest.update(chunk)
                    target.write(chunk)
        if expected_sha256 is not None:
            actual = digest.hexdigest()
            if actual.lower() != expected_sha256.strip().lower():
                raise ValueError(
                    f"SHA-256 mismatch for {dest.name}: expected {expected_sha256}, got {actual}"
                )
        return dest
    except Exception:
        if dest.exists():
            try:
                dest.unlink()
            except OSError:
                pass
        raise
