"""Unit tests for the notes CRUD database operations."""

import os
from collections.abc import Generator
from pathlib import Path

import pytest

from core.db import init_db
from core.notes import create_note, delete_note, get_note, list_notes, update_note


@pytest.fixture(autouse=True)
def test_db(tmp_path: Path) -> Generator[None, None, None]:
    """Configures a temporary SQLite database for testing."""
    db_file = tmp_path / "test_notes.db"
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


def test_note_lifecycle() -> None:
    """Verifies creation, retrieval, updates, filtering, and soft deletion of notes."""
    # 1. Create note
    note = create_note(
        content="Meeting notes regarding architecture",
        title="Architecture Sync",
        tags=["work", "architecture"],
        audio_path="audio/1.wav",
        transcript_raw="Raw transcript",
    )
    assert note["id"] is not None
    assert note["content"] == "Meeting notes regarding architecture"
    assert note["title"] == "Architecture Sync"
    assert note["tags"] == ["work", "architecture"]
    assert note["audio_path"] == "audio/1.wav"
    assert note["transcript_raw"] == "Raw transcript"
    assert note["is_deleted"] == 0

    # 2. Retrieve note
    retrieved = get_note(note["id"])
    assert retrieved is not None
    assert retrieved["id"] == note["id"]
    assert retrieved["content"] == note["content"]

    # 3. Update note
    updated = update_note(
        note["id"],
        content="Updated architecture meeting notes",
        tags=["work", "design"],
    )
    assert updated is not None
    assert updated["content"] == "Updated architecture meeting notes"
    assert updated["tags"] == ["work", "design"]
    assert updated["title"] == "Architecture Sync"

    # 4. List and filter notes
    notes, total = list_notes(query="architecture")
    assert total == 1
    assert len(notes) == 1
    assert notes[0]["id"] == note["id"]

    notes_tag, total_tag = list_notes(tag="design")
    assert total_tag == 1
    assert len(notes_tag) == 1

    notes_tag_missing, total_tag_missing = list_notes(tag="architecture")
    assert total_tag_missing == 0
    assert len(notes_tag_missing) == 0

    # 5. Delete note
    success = delete_note(note["id"])
    assert success is True

    # Retrieve should now fail (soft-deleted)
    assert get_note(note["id"]) is None

    # Listing should return 0 results
    notes_after, total_after = list_notes()
    assert total_after == 0
