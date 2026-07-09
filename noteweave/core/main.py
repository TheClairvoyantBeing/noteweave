"""FastAPI entrypoint and routing shell for the NoteWeave core service."""

import argparse
import os
import socket
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI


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


def find_free_port() -> int:
    """Finds a random free TCP port on local loopback.

    Returns:
        int: Free port number.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manages the startup and shutdown lifecycle of the FastAPI application."""
    yield
    # Cleanup lockfile on shutdown if it exists
    lock_path = get_lockfile_path()
    if lock_path.exists():
        try:
            lock_path.unlink()
        except OSError:
            pass


app = FastAPI(
    title="NoteWeave Core Service",
    description="Local service for audio recording, transcription, and notes database.",
    lifespan=lifespan,
)


@app.get("/health")
def get_health() -> dict:
    """Retrieves the health check status of the service.

    Returns:
        dict: Standard status dictionary {"status": "ok"}.
    """
    return {"status": "ok"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--port", type=int, default=0, help="Port to run the service on"
    )
    args = parser.parse_args()

    port = args.port
    if port == 0:
        port = find_free_port()

    # Ensure application directory exists and write lockfile
    app_data = get_app_data_dir()
    app_data.mkdir(parents=True, exist_ok=True)
    lock_path = get_lockfile_path()
    lock_path.write_text(str(port), encoding="utf-8")

    print(f"Starting NoteWeave core service on 127.0.0.1:{port}", flush=True)
    print(f"Lockfile written to {lock_path}", flush=True)

    try:
        uvicorn.run("main:app", host="127.0.0.1", port=port, log_level="info")
    finally:
        if lock_path.exists():
            try:
                lock_path.unlink()
            except OSError:
                pass
