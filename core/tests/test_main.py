"""Tests for the main entrypoint and health routes."""

import os
from collections.abc import Generator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from core.db import init_db
from core.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def test_db(tmp_path: Path) -> Generator[None, None, None]:
    """Configures a temporary SQLite database for testing API endpoints."""
    db_file = tmp_path / "test_main_notes.db"
    old_env = os.environ.get("NOTEWEAVE_DB_PATH")
    os.environ["NOTEWEAVE_DB_PATH"] = str(db_file)

    init_db()

    yield

    if old_env is not None:
        os.environ["NOTEWEAVE_DB_PATH"] = old_env
    else:
        del os.environ["NOTEWEAVE_DB_PATH"]


@pytest.fixture(autouse=True)
def mock_embeddings(monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    """Mocks embedding manager and vector store methods to keep unit tests fast and offline."""
    from unittest.mock import MagicMock

    from core import notes

    mock_manager = MagicMock()
    mock_manager.get_embedding.return_value = [0.1] * 384
    mock_store = MagicMock()

    monkeypatch.setattr(notes, "embedding_manager", mock_manager)
    monkeypatch.setattr(notes, "vector_store", mock_store)
    yield


def test_health() -> None:
    """Verifies that the /health endpoint responds successfully."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@patch("core.main.recorder")
def test_record_flow(mock_recorder: MagicMock) -> None:
    """Verifies standard start and stop recording API endpoints."""
    # 1. Test start recording endpoint
    mock_recorder.start_recording.return_value = "mocked-session-id"
    response = client.post("/record/start")
    assert response.status_code == 200
    assert response.json() == {"session_id": "mocked-session-id"}

    # 2. Test stop recording endpoint
    mock_recorder.stop_recording.return_value = Path(
        "/dummy/appdata/audio/2026-07-09_14-32-01.wav"
    )
    response = client.post("/record/stop", json={"session_id": "mocked-session-id"})
    assert response.status_code == 200
    assert response.json() == {"audio_path": "audio/2026-07-09_14-32-01.wav"}


@patch("core.main.transcriber")
def test_transcribe_flow(mock_transcriber: MagicMock) -> None:
    """Verifies the transcribe API endpoint with mocked output."""
    mock_transcriber.transcribe.return_value = {
        "text": "Hello world",
        "segments": [{"start": 0.0, "end": 2.5, "text": "Hello world"}],
    }
    response = client.post("/transcribe", json={"audio_path": "audio/dummy.wav"})
    assert response.status_code == 200
    assert response.json() == {
        "text": "Hello world",
        "segments": [{"start": 0.0, "end": 2.5, "text": "Hello world"}],
    }


def test_api_notes_crud() -> None:
    """Verifies notes API endpoints: POST, GET, PATCH, DELETE."""
    # 1. Create a note (POST /notes)
    response = client.post(
        "/notes",
        json={
            "content": "API Integration Test content",
            "title": "API Test",
            "tags": ["api", "test"],
            "audio_path": "audio/test.wav",
        },
    )
    assert response.status_code == 201
    payload = response.json()
    note_id = payload["id"]
    assert note_id is not None
    assert payload["content"] == "API Integration Test content"
    assert payload["title"] == "API Test"
    assert payload["tags"] == ["api", "test"]

    # 2. Get specific note (GET /notes/{id})
    response_get = client.get(f"/notes/{note_id}")
    assert response_get.status_code == 200
    assert response_get.json()["content"] == "API Integration Test content"

    # 3. List notes (GET /notes)
    response_list = client.get("/notes?query=API")
    assert response_list.status_code == 200
    assert response_list.json()["total"] == 1
    assert len(response_list.json()["notes"]) == 1
    assert response_list.json()["notes"][0]["id"] == note_id

    # 4. Update note (PATCH /notes/{id})
    response_patch = client.patch(
        f"/notes/{note_id}",
        json={"content": "Updated content via API", "tags": ["api"]},
    )
    assert response_patch.status_code == 200
    assert response_patch.json()["content"] == "Updated content via API"
    assert response_patch.json()["tags"] == ["api"]
    assert response_patch.json()["title"] == "API Test"  # Remains unchanged

    # 5. Delete note (DELETE /notes/{id})
    response_delete = client.delete(f"/notes/{note_id}")
    assert response_delete.status_code == 200
    assert response_delete.json() == {"deleted": True}

    # 6. Retrieve deleted note (GET /notes/{id}) should return 404
    response_deleted_get = client.get(f"/notes/{note_id}")
    assert response_deleted_get.status_code == 404


@patch("core.main.recorder")
@patch("core.main.transcriber")
def test_notes_from_recording(mock_transcriber: MagicMock, mock_recorder: MagicMock) -> None:
    """Verifies the stop -> transcribe -> create note chained API endpoint."""
    mock_recorder.stop_recording.return_value = Path("/dummy/appdata/audio/rec.wav")
    mock_transcriber.transcribe.return_value = {
        "text": "Hello from mic recording",
        "segments": [{"start": 0.0, "end": 2.0, "text": "Hello from mic recording"}],
    }

    response = client.post(
        "/notes/from-recording", json={"session_id": "active-session-id"}
    )
    assert response.status_code == 201
    payload = response.json()
    assert payload["id"] is not None
    assert payload["content"] == "Hello from mic recording"
    assert payload["audio_path"] == "audio/rec.wav"
    assert payload["transcript_raw"] == "Hello from mic recording"


@patch("core.main.embedding_manager")
@patch("core.main.vector_store")
@patch("core.main.llm_runner")
def test_query_rag_endpoint(
    mock_llm_runner: MagicMock, mock_vector_store: MagicMock, mock_embedding_manager: MagicMock
) -> None:
    """Verifies the /query RAG endpoint logic with mocked model executions."""
    # 1. Create a note via API
    res_create = client.post(
        "/notes",
        json={
            "content": "RAG architecture discussion",
            "title": "Architecture",
            "tags": ["rag"],
        },
    )
    assert res_create.status_code == 201
    note_id = res_create.json()["id"]

    # 2. Configure mock outputs
    mock_embedding_manager.get_embedding.return_value = [0.1] * 384
    mock_vector_store.query_similar_notes.return_value = [
        {"id": note_id, "distance": 0.1, "content": "RAG architecture discussion"}
    ]
    mock_llm_runner.generate_chat_response.return_value = (
        "The architecture uses ChromaDB."
    )

    # 3. Request search/grounding
    response = client.post("/query", json={"question": "What database is used?"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["answer"] == "The architecture uses ChromaDB."
    assert payload["source_note_ids"] == [note_id]
    assert payload["confidence"] == "grounded"


@patch("core.main.embedding_manager")
@patch("core.main.vector_store")
def test_links_and_graph_endpoints(
    mock_vector_store: MagicMock, mock_embedding_manager: MagicMock
) -> None:
    """Verifies SQLite links CRUD endpoints and GET /graph dynamic serialization."""
    # 1. Seed two notes via API
    n1 = client.post("/notes", json={"content": "Note One", "title": "Title One"})
    n2 = client.post("/notes", json={"content": "Note Two", "title": "Title Two"})
    assert n1.status_code == 201
    assert n2.status_code == 201
    id1 = n1.json()["id"]
    id2 = n2.json()["id"]

    # Mock embeddings returned for cosine similarity
    mock_embedding_manager.get_embedding.return_value = [0.0] * 384
    mock_vector_store.get_all_embeddings.return_value = {
        id1: [0.1] * 384,
        id2: [0.9] * 384,
    }

    # 2. Get graph (initially empty edges)
    res_graph = client.get("/graph")
    assert res_graph.status_code == 200
    assert len(res_graph.json()["nodes"]) >= 2
    assert len(res_graph.json()["edges"]) == 0

    # 3. Create a manual link between the two notes
    res_link = client.post(
        "/links",
        json={"source_id": id1, "target_id": id2, "reason": "manual"},
    )
    assert res_link.status_code == 201
    link_id = res_link.json()["id"]
    assert res_link.json()["source_id"] == id1
    assert res_link.json()["target_id"] == id2

    # 4. Get graph again (should contain the manual link edge)
    res_graph_linked = client.get("/graph")
    assert res_graph_linked.status_code == 200
    assert len(res_graph_linked.json()["edges"]) == 1
    assert res_graph_linked.json()["edges"][0]["source"] == min(id1, id2)
    assert res_graph_linked.json()["edges"][0]["target"] == max(id1, id2)
    assert res_graph_linked.json()["edges"][0]["reason"] == "manual"

    # 5. Delete link
    res_delete = client.delete(f"/links/{link_id}")
    assert res_delete.status_code == 200
    assert res_delete.json() == {"deleted": True}

    # 6. Verify link deleted from graph
    res_graph_deleted = client.get("/graph")
    assert len(res_graph_deleted.json()["edges"]) == 0
