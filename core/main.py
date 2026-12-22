"""FastAPI entrypoint and routing shell for the NoteWeave core service."""

import argparse
import logging
import socket
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from core.audio import AudioRecorder
from core.db import init_db
from core.embeddings import EmbeddingManager, VectorStore
from core.llm import LlamaRunner
from core.routes_audio import router as audio_router
from core.routes_chat import router as chat_router
from core.routes_graph import router as graph_router
from core.routes_notes import router as notes_router
from core.transcribe import AudioTranscriber
from core.utils import get_app_data_dir, get_lockfile_path

logger = logging.getLogger(__name__)
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "tauri.localhost"})
LOOPBACK_SCHEMES = frozenset({"http", "https", "tauri"})

# Shared service singletons (referenced by route modules and patched in tests)
recorder = AudioRecorder()
transcriber = AudioTranscriber()
embedding_manager = EmbeddingManager()
vector_store = VectorStore()
llm_runner = LlamaRunner()


def find_free_port() -> int:
    """Finds a random free TCP port on local loopback."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        if not isinstance(port, int) or not (0 < port <= 65535):
            raise ValueError("Port must be a valid TCP port number")
        return port


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manages the startup and shutdown lifecycle of the FastAPI application."""
    if app is None:
        raise ValueError("App instance must not be null")
    init_db()
    yield
    lock_path = get_lockfile_path()
    if not isinstance(lock_path, Path):
        raise ValueError("Lockfile path must be a Path")
    if lock_path.exists():
        try:
            lock_path.unlink()
        except OSError as exc:
            logger.warning("Failed to remove lockfile %s: %s", lock_path, exc)


app = FastAPI(
    title="NoteWeave Core Service",
    description="Local service for audio recording, transcription, and notes database.",
    lifespan=lifespan,
)


def _is_allowed_loopback_origin(origin: str, expected_origin: str) -> bool:
    """Return True when an Origin header matches this server or a local loopback origin."""
    normalized = origin.rstrip("/")
    if normalized == expected_origin.rstrip("/"):
        return True
    parsed = urlparse(normalized)
    return parsed.scheme in LOOPBACK_SCHEMES and parsed.hostname in LOOPBACK_HOSTS


@app.middleware("http")
async def reject_cross_origin_mutations(request: Request, call_next):
    """Reject cross-origin state-changing requests from non-loopback origins."""
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = request.headers.get("origin")
        expected_origin = str(request.base_url).rstrip("/")
        if origin is not None and not _is_allowed_loopback_origin(origin, expected_origin):
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={
                    "detail": {
                        "error": {
                            "code": "FORBIDDEN_ORIGIN",
                            "message": "Cross-origin requests are not allowed.",
                        }
                    }
                },
            )
    return await call_next(request)


@app.get("/health")
def get_health() -> dict:
    """Retrieves the health check status of the service."""
    return {"status": "ok"}


app.include_router(audio_router)
app.include_router(notes_router)
app.include_router(chat_router)
app.include_router(graph_router)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0, help="Port to run the service on")
    args = parser.parse_args()

    port = args.port or find_free_port()
    app_data = get_app_data_dir()
    app_data.mkdir(parents=True, exist_ok=True)
    lock_path = get_lockfile_path()
    lock_path.write_text(str(port), encoding="utf-8")

    print(f"Starting NoteWeave core service on 127.0.0.1:{port}", flush=True)
    print(f"Lockfile written to {lock_path}", flush=True)

    try:
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")
    finally:
        if lock_path.exists():
            try:
                lock_path.unlink()
            except OSError as exc:
                logger.warning("Failed to remove lockfile %s on exit: %s", lock_path, exc)
