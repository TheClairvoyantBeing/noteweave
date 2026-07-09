"""FastAPI entrypoint and routing shell for the NoteWeave core service."""

import argparse
import socket
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from core.audio import AudioRecorder
from core.transcribe import AudioTranscriber
from core.utils import get_app_data_dir, get_lockfile_path
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel


class StopRecordRequest(BaseModel):
    session_id: str


class TranscribeRequest(BaseModel):
    audio_path: str


# Instantiate global audio recorder and transcriber
recorder = AudioRecorder()
transcriber = AudioTranscriber()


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


@app.post("/record/start", status_code=status.HTTP_200_OK)
def start_record() -> dict:
    """Starts a local mic recording session.

    Returns:
        dict: {"session_id": "uuid"}.
    """
    try:
        session_id = recorder.start_recording()
        return {"session_id": session_id}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "BAD_REQUEST", "message": str(e)}},
        )


@app.post("/record/stop", status_code=status.HTTP_200_OK)
def stop_record(req: StopRecordRequest) -> dict:
    """Stops the active local mic recording session and saves to a WAV file.

    Args:
        req (StopRecordRequest): Request body containing the active session_id.

    Returns:
        dict: {"audio_path": "audio/2026-07-09_....wav"}.
    """
    try:
        output_dir = get_app_data_dir() / "audio"
        file_path = recorder.stop_recording(req.session_id, output_dir)
        # Return path relative to the app data directory
        return {"audio_path": f"audio/{file_path.name}"}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": str(e)}},
        )


@app.post("/transcribe", status_code=status.HTTP_200_OK)
def transcribe_audio(req: TranscribeRequest) -> dict:
    """Transcribes local audio using faster-whisper.

    Args:
        req (TranscribeRequest): Request body containing the audio_path.

    Returns:
        dict: {"text": "full transcript", "segments": [{"start": ..., "end": ..., "text": ...}]}.
    """
    try:
        path = Path(req.audio_path)
        if not path.is_absolute():
            path = get_app_data_dir() / path

        return transcriber.transcribe(path)
    except FileNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": str(e)}},
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        )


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
