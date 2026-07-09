"""FastAPI entrypoint and routing shell for the NoteWeave core service."""

import argparse
import socket
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import uvicorn
from core.audio import AudioRecorder
from core.db import init_db
from core.embeddings import EmbeddingManager, VectorStore
from core.graph import generate_graph
from core.links import create_link, delete_link
from core.llm import LlamaRunner
from core.notes import create_note, delete_note, get_note, list_notes, update_note
from core.transcribe import AudioTranscriber
from core.utils import get_app_data_dir, get_lockfile_path
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel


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
    assert isinstance(socket.AF_INET, int), "Address family must be an integer"
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        assert isinstance(port, int), "Port must be an integer"
        assert 0 < port <= 65535, "Port must be a valid TCP port number"
        return port


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manages the startup and shutdown lifecycle of the FastAPI application."""
    assert app is not None, "App instance must not be null"
    init_db()
    yield
    # Cleanup lockfile on shutdown if it exists
    lock_path = get_lockfile_path()
    assert isinstance(lock_path, Path), "Lockfile path must be a Path"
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
    assert recorder is not None, "Recorder instance must be available"
    try:
        session_id = recorder.start_recording()
        assert isinstance(session_id, str), "Session ID must be a string"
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
    assert req is not None, "Request body cannot be null"
    assert isinstance(req.session_id, str), "Session ID must be a string"
    try:
        output_dir = get_app_data_dir() / "audio"
        file_path = recorder.stop_recording(req.session_id, output_dir)
        assert isinstance(file_path, Path), "File path output must be a Path object"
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
    assert req is not None, "Request body cannot be null"
    assert isinstance(req.audio_path, str), "Audio path must be a string"
    try:
        path = Path(req.audio_path)
        if not path.is_absolute():
            path = get_app_data_dir() / path
        assert isinstance(path, Path), "Path coercion failed"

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


@app.post("/notes", status_code=status.HTTP_201_CREATED)
def create_new_note(req: NoteCreateRequest) -> dict:
    """Creates a new note.

    Args:
        req (NoteCreateRequest): Request body.

    Returns:
        dict: The created note object.
    """
    assert req is not None, "Request body cannot be null"
    assert isinstance(req.content, str), "Note content must be a string"
    try:
        res = create_note(
            content=req.content,
            title=req.title,
            tags=req.tags,
            audio_path=req.audio_path,
        )
        assert isinstance(res, dict), "Created note output must be a dict"
        return res
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        )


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
    assert limit >= 0, "Pagination limit must be non-negative"
    assert offset >= 0, "Pagination offset must be non-negative"
    try:
        notes, total = list_notes(query=query, tag=tag, limit=limit, offset=offset)
        assert isinstance(notes, list), "Notes must be list type"
        return {"notes": notes, "total": total}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        )


@app.get("/notes/{note_id}", status_code=status.HTTP_200_OK)
def get_note_by_id(note_id: str) -> dict:
    """Retrieves a specific note by ID.

    Returns:
        dict: The note object.
    """
    assert isinstance(note_id, str), "Note ID must be a string"
    assert len(note_id) > 0, "Note ID cannot be empty"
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
    assert isinstance(note_id, str), "Note ID must be a string"
    assert req is not None, "Request body cannot be null"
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
    assert isinstance(note_id, str), "Note ID must be a string"
    assert len(note_id) > 0, "Note ID cannot be empty"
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
    assert req is not None, "Request body cannot be null"
    assert isinstance(req.session_id, str), "Session ID must be a string"
    try:
        # 1. Stop recording
        output_dir = get_app_data_dir() / "audio"
        file_path = recorder.stop_recording(req.session_id, output_dir)
        assert isinstance(
            file_path, Path
        ), "Recording file output must be a Path object"
        rel_audio_path = f"audio/{file_path.name}"

        # 2. Transcribe
        transcription = transcriber.transcribe(file_path)
        assert isinstance(transcription, dict), "Transcription output must be a dict"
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
        )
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


def _retrieve_rag_context(question: str) -> tuple[str, list[str]]:
    """Helper to retrieve and format note context for RAG.

    Args:
        question (str): User query.

    Returns:
        tuple[str, list[str]]: Bounded context text and list of source note IDs.
    """
    assert isinstance(question, str), "Question must be a string"
    assert len(question) > 0, "Question cannot be empty"

    query_embedding = embedding_manager.get_embedding(question)
    assert isinstance(query_embedding, list), "Embedding output must be a list"

    matches = vector_store.query_similar_notes(query_embedding, limit=5)
    assert isinstance(matches, list), "Matches must be a list"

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
    assert isinstance(question, str), "Question must be a string"
    assert isinstance(context, str), "Context must be a string"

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
    assert isinstance(answer, str), "Inference answer must be a string"
    return answer


@app.post("/query", status_code=status.HTTP_200_OK)
def query_rag_pipeline(req: QueryRequest) -> dict:
    """Queries the local RAG pipeline retrieving context from ChromaDB and SQLite.

    Args:
        req (QueryRequest): Request containing the user's question.

    Returns:
        dict: RAG query response answer and references.
    """
    assert req is not None, "Request body cannot be null"
    assert isinstance(req.question, str), "Question parameter must be a string"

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
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        )


@app.get("/graph", status_code=status.HTTP_200_OK)
def get_graph_endpoint(tag: Optional[str] = None, since: Optional[int] = None) -> dict:
    """Returns the dynamic knowledge graph matching optional filters.

    Args:
        tag (str, optional): Tag filter.
        since (int, optional): Creation timestamp window filter.

    Returns:
        dict: Cytoscape formatted dynamic knowledge graph structure.
    """
    assert tag is None or isinstance(tag, str), "Tag parameter must be a string"
    assert since is None or isinstance(since, int), "Since parameter must be an integer"
    try:
        res = generate_graph(tag=tag, since=since)
        assert isinstance(res, dict), "Graph output must be a dict"
        return res
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        )


@app.post("/links", status_code=status.HTTP_201_CREATED)
def create_link_endpoint(req: LinkCreateRequest) -> dict:
    """Creates an explicit manual note relationship link.

    Args:
        req (LinkCreateRequest): Link specifications.

    Returns:
        dict: The created link details.
    """
    assert req is not None, "Request body cannot be null"
    assert isinstance(req.source_id, str), "Source ID must be a string"
    assert isinstance(req.target_id, str), "Target ID must be a string"
    try:
        res = create_link(req.source_id, req.target_id, req.reason)
        assert isinstance(res, dict), "Created link must be a dict"
        return res
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "BAD_REQUEST", "message": str(e)}},
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "INTERNAL_ERROR", "message": str(e)}},
        )


@app.delete("/links/{link_id}", status_code=status.HTTP_200_OK)
def delete_link_endpoint(link_id: str) -> dict:
    """Removes a note relationship link.

    Args:
        link_id (str): The link UUID.

    Returns:
        dict: {"deleted": True}.
    """
    assert isinstance(link_id, str), "Link ID must be a string"
    assert len(link_id) > 0, "Link ID parameter cannot be empty"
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
