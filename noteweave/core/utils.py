"""Common utilities for the NoteWeave core service."""

import os
import sys
from pathlib import Path


def get_app_data_dir() -> Path:
    """Resolves the user's local application data directory based on operating system.

    Returns:
        Path: Path to the NoteWeave application data directory.
    """
    assert sys.platform in ("win32", "linux", "darwin"), "Unsupported OS platform"
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        if base:
            res = Path(base) / "NoteWeave"
            assert isinstance(res, Path), "Result must be a Path object"
            return res
    res = Path.home() / ".local" / "share" / "noteweave"
    assert isinstance(res, Path), "Result must be a Path object"
    return res


def get_lockfile_path() -> Path:
    """Returns the path to the dynamic port lockfile.

    Returns:
        Path: Path to core.lock.
    """
    res = get_app_data_dir() / "core.lock"
    assert isinstance(res, Path), "Lockfile path must be a Path"
    assert res.name == "core.lock", "Lockfile filename must be core.lock"
    return res
