"""Common utilities for the NoteWeave core service."""

import hashlib
import logging
import os
import re
import sys
import urllib.request
from pathlib import Path

logger = logging.getLogger(__name__)
DOWNLOAD_CHUNK_SIZE = 65536
DEFAULT_DOWNLOAD_TIMEOUT = 60.0
MAX_DOWNLOAD_BYTES = 5 * 1024 * 1024 * 1024  # 5 GiB ceiling
_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def get_app_data_dir() -> Path:
    """Resolves the user's local application data directory based on operating system.

    Returns:
        Path: Path to the NoteWeave application data directory.
    """
    if sys.platform not in ('win32', 'linux', 'darwin'):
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


def _validate_sha256_hex(expected_sha256: str) -> str:
    if not isinstance(expected_sha256, str):
        raise ValueError("expected_sha256 must be a 64-character hex SHA-256 string")
    normalized = expected_sha256.strip().lower()
    if not _SHA256_RE.match(normalized):
        raise ValueError("expected_sha256 must be a valid 64-character hex SHA-256 digest")
    return normalized


def _stream_verified_download(
    response, dest: Path, max_bytes: int
) -> str:
    total_header = response.headers.get("Content-Length") if getattr(response, "headers", None) else None
    if total_header and str(total_header).isdigit() and int(total_header) > max_bytes:
        raise ValueError(
            f"Download Content-Length {total_header} exceeds maximum allowed size ({max_bytes} bytes)"
        )

    digest = hashlib.sha256()
    bytes_written = 0
    with dest.open("wb") as target:
        while chunk := response.read(DOWNLOAD_CHUNK_SIZE):
            bytes_written += len(chunk)
            if bytes_written > max_bytes:
                raise ValueError(
                    f"Download stream exceeded maximum allowed size ({max_bytes} bytes)"
                )
            digest.update(chunk)
            target.write(chunk)
    return digest.hexdigest()


def download_file_verified(
    url: str,
    dest: Path,
    *,
    expected_sha256: str,
    timeout: float = DEFAULT_DOWNLOAD_TIMEOUT,
    max_bytes: int = MAX_DOWNLOAD_BYTES,
) -> Path:
    """Download an HTTP(S) file with size cap, timeout, and mandatory SHA-256 verification."""
    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        raise ValueError("Download URL must use http:// or https://")
    if timeout <= 0:
        raise ValueError("Download timeout must be positive")
    if max_bytes <= 0 or max_bytes > MAX_DOWNLOAD_BYTES:
        raise ValueError(f"max_bytes must be between 1 and {MAX_DOWNLOAD_BYTES}")
    normalized_expected = _validate_sha256_hex(expected_sha256)

    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            actual = _stream_verified_download(response, dest, max_bytes)
        if actual.lower() != normalized_expected:
            raise ValueError(
                f"SHA-256 mismatch for {dest.name}: expected {normalized_expected}, got {actual}"
            )
        return dest
    except Exception:
        if dest.exists():
            try:
                dest.unlink()
            except OSError as exc:
                logger.warning("Failed to remove partial download %s: %s", dest, exc)
        raise
