"""Common utilities for the NoteWeave core service."""

import os
import sys
from pathlib import Path


def get_app_data_dir() -> Path:
    """Resolves the user's local application data directory based on operating system.

    Returns:
        Path: Path to the NoteWeave application data directory.
    """
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        if base:
            return Path(base) / "NoteWeave"
    return Path.home() / ".local" / "share" / "noteweave"


def get_lockfile_path() -> Path:
    """Returns the path to the dynamic port lockfile.

    Returns:
        Path: Path to core.lock.
    """
    return get_app_data_dir() / "core.lock"
