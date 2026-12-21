"""FastAPI entrypoint and routing shell for the NoteWeave core service."""

import argparse
import logging
import socket
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlparse

import uvicorn
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from core.audio import AudioRecorder
from core.db import init_db
from core.embeddings import EmbeddingManager, VectorStore
from core.graph import generate_graph
from core.links import create_link, delete_link
from core.llm import LlamaRunner
from core.notes import create_note, delete_note, get_note, list_notes, update_note
from core.transcribe import AudioTranscriber
from core.utils import get_app_data_dir, get_lockfile_path

logger = logging.getLogger(__name__)
ALLOWED_AUDIO_EXTENSIONS = {".wav"}
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "tauri.localhost"})
LOOPBACK_SCHEMES = frozenset({"http", "https", "tauri"})


class LinkCreateRequest(BaseModel):
    source_id: str
    target_id: str
    reason: str = "manual"


class QueryRequest(BaseModel):
    question: str


class StopRecordRequest(BaseModel):
    session_id: str


class TranscribeRequest(BaseModel):
    audio_path: str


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


# Instantiate global audio recorder and transcriber
recorder = AudioRecorder()
transcriber = AudioTranscriber()
embedding_manager = EmbeddingManager()
vector_store = VectorStore()
llm_runner = LlamaRunner()


def find_free_port() -> int:
    """Finds a random free TCP port on local loopback.

    Returns:
        int: Free port number.
    """
    if not (isinstance(socket.AF_INET, int)):
        raise ValueError('Address family must be an integer')
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        if not (isinstance(port, int)):
            raise ValueError('Port must be an integer')
        if not (0 < port <= 65535):
            raise ValueError('Port must be a valid TCP port number')
        return port


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manages the startup and shutdown lifecycle of the FastAPI application."""
    if not (app is not None):
        raise ValueError('App instance must not be null')
    init_db()
    yield
    # Cleanup lockfile on shutdown if it exists
    lock_path = get_lockfile_path()
    if not (isinstance(lock_path, Path)):
        raise ValueError('Lockfile path must be a Path')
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
    if not (recorder is not None):
        raise ValueError('Recorder instance must be available')
    try:
        session_id = recorder.start_recording()
        if not (isinstance(session_id, str)):
            raise ValueError('Session ID must be a string')
        return {"session_id": session_id}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "BAD_REQUEST", "message": str(e)}},
        ) from e


@app.post("/record/stop", status_code=status.HTTP_200_OK)
def stop_record(req: StopRecordRequest) -> dict:
    """Stops the active local mic recording session and saves to a WAV file.

    Args:
        req (StopRecordRequest): Request body containing the active session_id.

    Returns:
        dict: {"audio_path": "audio/2026-07-09_....wav"}.
    """
    if not (req is not None):
        raise ValueError('Request body cannot be null')
    if not (isinstance(req.session_id, str)):
        raise ValueError('Session ID must be a string')
    try:
        output_dir = get_app_data_dir() / "audio"
        file_path = recorder.stop_recording(req.session_id, output_dir)
        if not (isinstance(file_path, Path)):
            raise ValueError('File path output must be a Path object')
        return {"audio_path": f"audio/{file_path.name}"}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": str(e)}},
        ) from e


@app.post("/transcribe", status_code=status.HTTP_200_OK)
def transcribe_audio(req: TranscribeRequest) -> dict:
    """Transcribes local audio using faster-whisper.

    Args:
        req (TranscribeRequest): Request body containing the audio_path.

    Returns:
        dict: {"text": "full transcript", "segments": [{"start": ..., "end": ..., "text": ...}]}.
    """
    if not (req is not None):
        raise ValueError('Request body cannot be null')
    if not (isinstance(req.audio_path, str)):
        raise ValueError('Audio path must be a string')
    try:
        raw_path = req.audio_path.strip()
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

        return transcriber.transcribe(path)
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


@app.post("/notes", status_code=status.HTTP_201_CREATED)
def create_new_note(req: NoteCreateRequest) -> dict:
    """Creates a new note.

    Args:
        req (NoteCreateRequest): Request body.

    Returns:
        dict: The created note object.
    """
    if not (req is not None):
        raise ValueError('Request body cannot be null')
    if not (isinstance(req.content, str)):
        raise ValueError('Note content must be a string')
    try:
        res = create_note(
            content=req.content,
            title=req.title,
            tags=req.tags,
            audio_path=req.audio_path,
        )
        if not (isinstance(res, dict)):
            raise ValueError('Created note output must be a dict')
        return res
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        ) from e


@app.get("/notes", status_code=status.HTTP_200_OK)
def get_notes_list(
    query: str | None = None,
    tag: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> dict:
    """Lists notes with search query, tag, and pagination parameters.

    Returns:
        dict: {"notes": [...], "total": N}.
    """
    if not (limit >= 0):
        raise ValueError('Pagination limit must be non-negative')
    if not (offset >= 0):
        raise ValueError('Pagination offset must be non-negative')
    try:
        notes, total = list_notes(query=query, tag=tag, limit=limit, offset=offset)
        if not (isinstance(notes, list)):
            raise ValueError('Notes must be list type')
        return {"notes": notes, "total": total}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        ) from e


@app.get("/notes/{note_id}", status_code=status.HTTP_200_OK)
def get_note_by_id(note_id: str) -> dict:
    """Retrieves a specific note by ID.

    Returns:
        dict: The note object.
    """
    if not (isinstance(note_id, str)):
        raise ValueError('Note ID must be a string')
    if not (len(note_id) > 0):
        raise ValueError('Note ID cannot be empty')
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


@app.patch("/notes/{note_id}", status_code=status.HTTP_200_OK)
def update_note_by_id(note_id: str, req: NoteUpdateRequest) -> dict:
    """Updates a note's content, title, or tags.

    Returns:
        dict: The updated note object.
    """
    if not (isinstance(note_id, str)):
        raise ValueError('Note ID must be a string')
    if not (req is not None):
        raise ValueError('Request body cannot be null')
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


@app.delete("/notes/{note_id}", status_code=status.HTTP_200_OK)
def delete_note_by_id_endpoint(note_id: str) -> dict:
    """Soft-deletes a note by setting its is_deleted flag.

    Returns:
        dict: {"deleted": True}.
    """
    if not (isinstance(note_id, str)):
        raise ValueError('Note ID must be a string')
    if not (len(note_id) > 0):
        raise ValueError('Note ID cannot be empty')
    success = delete_note(note_id)
    if not success:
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


@app.post("/notes/from-recording", status_code=status.HTTP_201_CREATED)
def create_note_from_recording(req: NotesFromRecordingRequest) -> dict:
    """Convenience endpoint stop -> transcribe -> create note in one call.

    Args:
        req (NotesFromRecordingRequest): Request body containing the recording session_id.

    Returns:
        dict: The created note object.
    """
    if not (req is not None):
        raise ValueError('Request body cannot be null')
    if not (isinstance(req.session_id, str)):
        raise ValueError('Session ID must be a string')
    try:
        # 1. Stop recording
        output_dir = get_app_data_dir() / "audio"
        file_path = recorder.stop_recording(req.session_id, output_dir)
        if not (isinstance(file_path, Path)):
            raise ValueError('Recording file output must be a Path object')
        rel_audio_path = f"audio/{file_path.name}"

        # 2. Transcribe
        transcription = transcriber.transcribe(file_path)
        if not (isinstance(transcription, dict)):
            raise ValueError('Transcription output must be a dict')
        text = transcription["text"]

        # 3. Create note
        return create_note(
            content=text,
            title="",
            tags=[],
            audio_path=rel_audio_path,
            transcript_raw=text,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": str(e)}},
        ) from e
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


def _retrieve_rag_context(question: str) -> tuple[str, list[str]]:
    """Helper to retrieve and format note context for RAG.

    Args:
        question (str): User query.

    Returns:
        tuple[str, list[str]]: Bounded context text and list of source note IDs.
    """
    if not (isinstance(question, str)):
        raise ValueError('Question must be a string')
    if not (len(question) > 0):
        raise ValueError('Question cannot be empty')

    query_embedding = embedding_manager.get_embedding(question)
    if not (isinstance(query_embedding, list)):
        raise ValueError('Embedding output must be a list')

    matches = vector_store.query_similar_notes(query_embedding, limit=5)
    if not (isinstance(matches, list)):
        raise ValueError('Matches must be a list')

    THRESHOLD = 0.72
    filtered_matches = [m for m in matches if (1.0 - m["distance"]) >= THRESHOLD]

    context_blocks = []
    source_note_ids = []

    for match in filtered_matches:
        note_id = match["id"]
        note = get_note(note_id)
        if note and not note.get("is_deleted", 0):
            title = note.get("title") or "Untitled Note"
            content = note.get("content", "")
            context_blocks.append(f"Note (Title: {title}):\n{content}")
            source_note_ids.append(note_id)

    return "\n\n".join(context_blocks), source_note_ids


def _generate_rag_answer(question: str, context: str) -> str:
    """Helper to query the local LLM with retrieved context.

    Args:
        question (str): User query.
        context (str): Bounded notes context.

    Returns:
        str: Generated chat answer.
    """
    if not (isinstance(question, str)):
        raise ValueError('Question must be a string')
    if not (isinstance(context, str)):
        raise ValueError('Context must be a string')

    messages = [
        {
            "role": "system",
            "content": (
                "You are NoteWeave, a helpful personal notes assistant. "
                "Answer the user's question using ONLY the provided notes context. "
                "Ensure your answer is directly supported by the notes context, and do not use outside knowledge. "
                "If the notes context does not contain the answer, say 'No relevant notes found.'"
            ),
        },
        {
            "role": "user",
            "content": f"Notes Context:\n{context}\n\nQuestion: {question}\nAnswer:",
        },
    ]

    answer = llm_runner.generate_chat_response(messages)
    if not (isinstance(answer, str)):
        raise ValueError('Inference answer must be a string')
    return answer


@app.post("/query", status_code=status.HTTP_200_OK)
def query_rag_pipeline(req: QueryRequest) -> dict:
    """Queries the local RAG pipeline retrieving context from ChromaDB and SQLite.

    Args:
        req (QueryRequest): Request containing the user's question.

    Returns:
        dict: RAG query response answer and references.
    """
    if not (req is not None):
        raise ValueError('Request body cannot be null')
    if not (isinstance(req.question, str)):
        raise ValueError('Question parameter must be a string')

    try:
        context_text, source_note_ids = _retrieve_rag_context(req.question)

        if not context_text:
            return {
                "answer": "No relevant notes found.",
                "source_note_ids": [],
                "confidence": "no_match",
            }

        answer = _generate_rag_answer(req.question, context_text)

        if "no relevant notes found" in answer.lower():
            return {
                "answer": "No relevant notes found.",
                "source_note_ids": [],
                "confidence": "no_match",
            }

        return {
            "answer": answer,
            "source_note_ids": source_note_ids,
            "confidence": "grounded",
        }

    except FileNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": {
                    "code": "MODEL_NOT_FOUND",
                    "message": str(e),
                }
            },
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        ) from e


@app.get("/graph", status_code=status.HTTP_200_OK)
def get_graph_endpoint(tag: str | None = None, since: int | None = None) -> dict:
    """Returns the dynamic knowledge graph matching optional filters.

    Args:
        tag (str, optional): Tag filter.
        since (int, optional): Creation timestamp window filter.

    Returns:
        dict: Cytoscape formatted dynamic knowledge graph structure.
    """
    if not (tag is None or isinstance(tag, str)):
        raise ValueError('Tag parameter must be a string')
    if not (since is None or isinstance(since, int)):
        raise ValueError('Since parameter must be an integer')
    try:
        res = generate_graph(tag=tag, since=since)
        if not (isinstance(res, dict)):
            raise ValueError('Graph output must be a dict')
        return res
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        ) from e


@app.post("/links", status_code=status.HTTP_201_CREATED)
def create_link_endpoint(req: LinkCreateRequest) -> dict:
    """Creates an explicit manual note relationship link.

    Args:
        req (LinkCreateRequest): Link specifications.

    Returns:
        dict: The created link details.
    """
    if not (req is not None):
        raise ValueError('Request body cannot be null')
    if not (isinstance(req.source_id, str)):
        raise ValueError('Source ID must be a string')
    if not (isinstance(req.target_id, str)):
        raise ValueError('Target ID must be a string')
    try:
        res = create_link(req.source_id, req.target_id, req.reason)
        if not (isinstance(res, dict)):
            raise ValueError('Created link must be a dict')
        return res
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "BAD_REQUEST", "message": str(e)}},
        ) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        ) from e


@app.delete("/links/{link_id}", status_code=status.HTTP_200_OK)
def delete_link_endpoint(link_id: str) -> dict:
    """Removes a note relationship link.

    Args:
        link_id (str): The link UUID.

    Returns:
        dict: {"deleted": True}.
    """
    if not (isinstance(link_id, str)):
        raise ValueError('Link ID must be a string')
    if not (len(link_id) > 0):
        raise ValueError('Link ID parameter cannot be empty')
    success = delete_link(link_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "NOT_FOUND",
                    "message": f"Link {link_id} not found",
                }
            },
        )
    return {"deleted": True}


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
        uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")
    finally:
        if lock_path.exists():
            try:
                lock_path.unlink()
            except OSError:
                pass
