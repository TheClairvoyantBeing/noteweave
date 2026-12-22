"""Notes CRUD and recording-to-note routes for NoteWeave."""

from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from core.notes import create_note, delete_note, get_note, list_notes, update_note
from core.utils import get_app_data_dir

router = APIRouter()


class NoteCreateRequest(BaseModel):
    content: str
    title: str = ""
    tags: list[str] = []
    audio_path: str | None = None


class NoteUpdateRequest(BaseModel):
    content: str | None = None
    title: str | None = None
    tags: list[str] | None = None


class NotesFromRecordingRequest(BaseModel):
    session_id: str


@router.post("/notes", status_code=status.HTTP_201_CREATED)
def create_new_note(req: NoteCreateRequest) -> dict:
    """Creates a new note."""
    if not isinstance(req.content, str):
        raise ValueError("Note content must be a string")
    try:
        res = create_note(
            content=req.content,
            title=req.title,
            tags=req.tags,
            audio_path=req.audio_path,
        )
        if not isinstance(res, dict):
            raise ValueError("Created note output must be a dict")
        return res
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        ) from e


@router.get("/notes", status_code=status.HTTP_200_OK)
def get_notes_list(
    query: str | None = None,
    tag: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    """Lists notes with search query, tag, and pagination parameters."""
    if limit < 0:
        raise ValueError("Pagination limit must be non-negative")
    if offset < 0:
        raise ValueError("Pagination offset must be non-negative")
    try:
        notes, total = list_notes(query=query, tag=tag, limit=limit, offset=offset)
        if not isinstance(notes, list):
            raise ValueError("Notes must be list type")
        return {"notes": notes, "total": total}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        ) from e


@router.get("/notes/{note_id}", status_code=status.HTTP_200_OK)
def get_note_by_id(note_id: str) -> dict:
    """Retrieves a specific note by ID."""
    if not isinstance(note_id, str) or not note_id:
        raise ValueError("Note ID cannot be empty")
    note = get_note(note_id)
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "NOT_FOUND",
                    "message": f"Note {note_id} not found",
                }
            },
        )
    return note


@router.patch("/notes/{note_id}", status_code=status.HTTP_200_OK)
def update_note_by_id(note_id: str, req: NoteUpdateRequest) -> dict:
    """Updates a note's content, title, or tags."""
    if not isinstance(note_id, str) or not note_id:
        raise ValueError("Note ID cannot be empty")
    note = update_note(note_id, content=req.content, title=req.title, tags=req.tags)
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "NOT_FOUND",
                    "message": f"Note {note_id} not found",
                }
            },
        )
    return note


@router.delete("/notes/{note_id}", status_code=status.HTTP_200_OK)
def delete_note_by_id_endpoint(note_id: str) -> dict:
    """Soft-deletes a note by setting its is_deleted flag."""
    if not isinstance(note_id, str) or not note_id:
        raise ValueError("Note ID cannot be empty")
    if not delete_note(note_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "NOT_FOUND",
                    "message": f"Note {note_id} not found",
                }
            },
        )
    return {"deleted": True}


@router.post("/notes/from-recording", status_code=status.HTTP_201_CREATED)
def create_note_from_recording(req: NotesFromRecordingRequest) -> dict:
    """Convenience endpoint: stop recording -> transcribe -> create note."""
    from core import main as core_main

    if not isinstance(req.session_id, str):
        raise ValueError("Session ID must be a string")
    try:
        output_dir = get_app_data_dir() / "audio"
        file_path = core_main.recorder.stop_recording(req.session_id, output_dir)
        if not isinstance(file_path, Path):
            raise ValueError("Recording file output must be a Path object")
        rel_audio_path = f"audio/{file_path.name}"

        transcription = core_main.transcriber.transcribe(file_path)
        if not isinstance(transcription, dict):
            raise ValueError("Transcription output must be a dict")
        text = transcription["text"]

        return create_note(
            content=text,
            title="",
            tags=[],
            audio_path=rel_audio_path,
            transcript_raw=text,
        )
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": str(e)}},
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        ) from e
