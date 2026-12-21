"""RAG Golden-Set integration tests verifying grounding QA behaviors."""

import os
from collections.abc import Generator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from core.db import init_db
from core.main import app
from core.notes import create_note

client = TestClient(app)


@pytest.fixture(autouse=True)
def test_db(tmp_path: Path) -> Generator[None, None, None]:
    """Configures temporary SQLite database for RAG golden set tests."""
    db_file = tmp_path / "test_rag_golden.db"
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
    """Mocks notes module embedding calls to isolate RAG tests from actual CPU runs."""
    from core import notes

    mock_manager = MagicMock()
    mock_manager.get_embedding.return_value = [0.1] * 384
    mock_store = MagicMock()
    monkeypatch.setattr(notes, "embedding_manager", mock_manager)
    monkeypatch.setattr(notes, "vector_store", mock_store)
    yield


@patch("core.main.embedding_manager")
@patch("core.main.vector_store")
@patch("core.main.llm_runner")
def test_rag_golden_set(
    mock_llm_runner: MagicMock,
    mock_vector_store: MagicMock,
    mock_embedding_manager: MagicMock,
) -> None:
    """Golden-Set: Verifies 10 standard RAG queries return proper grounding and citations."""

    # Seed 5 sample notes in SQLite
    notes_data = [
        (
            "N1",
            "Meeting Sync on July 9th discussed UI redesign choices.",
            "UI Redesign Sync",
            ["work", "meeting"],
        ),
        (
            "N2",
            "Remember to buy eggs, milk, and bread for the breakfast prep.",
            "Shopping List",
            ["personal"],
        ),
        (
            "N3",
            "NoteWeave dynamic backend port is written to AppData/core.lock.",
            "Port Specs",
            ["tech", "specs"],
        ),
        (
            "N4",
            "Project deadline is scheduled for September 30th, 2026.",
            "Deadlines",
            ["work"],
        ),
        (
            "N5",
            "Secret API Key is configured inside environment configs.",
            "Secrets",
            ["security"],
        ),
    ]

    sqlite_notes = {}
    for code, content, title, tags in notes_data:
        note = create_note(content=content, title=title, tags=tags)
        sqlite_notes[code] = note["id"]

    # 10 Hand-written Q&A pairs (Question, Mocked Vector Matches, Mocked LLM Output, Expected Citations)
    golden_set = [
        (
            "What did we discuss in UI redesign?",
            [{"id": sqlite_notes["N1"], "distance": 0.1}],
            "Redesign sync on July 9th discussed UI choices.",
            [sqlite_notes["N1"]],
        ),
        (
            "What groceries do I need to buy?",
            [{"id": sqlite_notes["N2"], "distance": 0.05}],
            "Eggs, milk, and bread.",
            [sqlite_notes["N2"]],
        ),
        (
            "Where is the backend port stored?",
            [{"id": sqlite_notes["N3"], "distance": 0.15}],
            "In AppData/core.lock file.",
            [sqlite_notes["N3"]],
        ),
        (
            "When is the project deadline?",
            [{"id": sqlite_notes["N4"], "distance": 0.08}],
            "September 30th, 2026.",
            [sqlite_notes["N4"]],
        ),
        (
            "Where is the Secret API key?",
            [{"id": sqlite_notes["N5"], "distance": 0.2}],
            "Inside environment configurations.",
            [sqlite_notes["N5"]],
        ),
        (
            "What did UI sync and deadline have in common?",
            [
                {"id": sqlite_notes["N1"], "distance": 0.15},
                {"id": sqlite_notes["N4"], "distance": 0.18},
            ],
            "Both are work-related: UI sync was on July 9, deadline is Sept 30.",
            [sqlite_notes["N1"], sqlite_notes["N4"]],
        ),
        (
            "Do we have any shopping lists?",
            [{"id": sqlite_notes["N2"], "distance": 0.1}],
            "Yes, buying eggs, milk, and bread.",
            [sqlite_notes["N2"]],
        ),
        (
            "How does NoteWeave track port information?",
            [{"id": sqlite_notes["N3"], "distance": 0.12}],
            "Writes it to core.lock in AppData.",
            [sqlite_notes["N3"]],
        ),
        (
            "Tell me about secrets and deadlines.",
            [
                {"id": sqlite_notes["N4"], "distance": 0.22},
                {"id": sqlite_notes["N5"], "distance": 0.25},
            ],
            "API keys are in environment, project deadline is September 30th.",
            [sqlite_notes["N4"], sqlite_notes["N5"]],
        ),
        (
            "Is there any note about buying coffee?",
            [],  # No match returned from vector search
            "No relevant notes found.",
            [],
        ),
    ]

    mock_embedding_manager.get_embedding.return_value = [0.1] * 384

    for question, matches, llm_response, expected_ids in golden_set:
        # Re-mock vector search returns and LLM outputs for each query
        mock_vector_store.query_similar_notes.return_value = matches
        mock_llm_runner.generate_chat_response.return_value = llm_response

        # Request
        response = client.post("/query", json={"question": question})
        assert response.status_code == 200
        payload = response.json()

        # Assert correct RAG pipelines answer and references
        if expected_ids:
            assert payload["answer"] == llm_response
            assert payload["source_note_ids"] == expected_ids
            assert payload["confidence"] == "grounded"
        else:
            assert payload["answer"] == "No relevant notes found."
            assert payload["source_note_ids"] == []
            assert payload["confidence"] == "no_match"
