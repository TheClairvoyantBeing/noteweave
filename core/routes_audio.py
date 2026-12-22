"""Audio recording and local transcription routes for NoteWeave."""

from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from core.utils import get_app_data_dir

router = APIRouter()
ALLOWED_AUDIO_EXTENSIONS = {".wav"}


class StopRecordRequest(BaseModel):
    session_id: str


class TranscribeRequest(BaseModel):
    audio_path: str


def _validate_audio_path(raw_input: str) -> Path:
    """Resolve and validate that an audio path stays inside the app audio dir."""
    raw_path = raw_input.strip()
    if not raw_path or "\x00" in raw_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "INVALID_AUDIO_PATH",
                    "message": "Invalid audio path.",
                }
            },
        )
    audio_dir = (get_app_data_dir() / "audio").resolve()
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = get_app_data_dir() / candidate
    path = candidate.resolve()
    if not path.is_relative_to(audio_dir):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "INVALID_AUDIO_PATH",
                    "message": "Audio path must reside within the application audio directory.",
                }
            },
        )
    if path.suffix.lower() not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "UNSUPPORTED_AUDIO_FORMAT",
                    "message": "Only .wav audio files are supported.",
                }
            },
        )
    return path


@router.post("/record/start", status_code=status.HTTP_200_OK)
def start_record() -> dict:
    """Starts a local mic recording session."""
    from core import main as core_main

    if core_main.recorder is None:
        raise ValueError("Recorder instance must be available")
    try:
        session_id = core_main.recorder.start_recording()
        if not isinstance(session_id, str):
            raise ValueError("Session ID must be a string")
        return {"session_id": session_id}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "BAD_REQUEST", "message": str(e)}},
        ) from e


@router.post("/record/stop", status_code=status.HTTP_200_OK)
def stop_record(req: StopRecordRequest) -> dict:
    """Stops the active local mic recording session and saves to a WAV file."""
    from core import main as core_main

    if not isinstance(req.session_id, str):
        raise ValueError("Session ID must be a string")
    try:
        output_dir = get_app_data_dir() / "audio"
        file_path = core_main.recorder.stop_recording(req.session_id, output_dir)
        if not isinstance(file_path, Path):
            raise ValueError("File path output must be a Path object")
        return {"audio_path": f"audio/{file_path.name}"}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": str(e)}},
        ) from e


@router.post("/transcribe", status_code=status.HTTP_200_OK)
def transcribe_audio(req: TranscribeRequest) -> dict:
    """Transcribes local audio using faster-whisper."""
    from core import main as core_main

    if not isinstance(req.audio_path, str):
        raise ValueError("Audio path must be a string")
    try:
        path = _validate_audio_path(req.audio_path)
        return core_main.transcriber.transcribe(path)
    except HTTPException:
        raise
    except FileNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": str(e)}},
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        ) from e
