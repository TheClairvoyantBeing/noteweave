"""Unit tests for the embeddings and vector store module."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from core.embeddings import EmbeddingManager, VectorStore


@patch("core.embeddings.SentenceTransformer")
def test_embedding_manager(mock_transformer: MagicMock) -> None:
    """Verifies that EmbeddingManager encodes text using the model correctly."""
    mock_model = MagicMock()
    mock_model.encode.return_value = [0.1, 0.2, 0.3]
    mock_transformer.return_value = mock_model

    manager = EmbeddingManager()
    embedding = manager.get_embedding("test text")
    assert embedding == [0.1, 0.2, 0.3]


def test_vector_store_lifecycle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Tests ChromaDB upserting, retrieval matching, and deletion."""
    # Override get_app_data_dir to target a sandbox temp folder
    monkeypatch.setattr("core.embeddings.get_app_data_dir", lambda: tmp_path)

    store = VectorStore(collection_name="test_notes")

    # 1. Upsert vector
    dummy_vector = [0.25] * 384
    store.upsert_note_vector(
        note_id="note-99",
        embedding=dummy_vector,
        text="A note about local AI systems and embedding similarity.",
        created_at=1600000000,
        tags=["ai", "local"],
    )

    # 2. Query similar vectors
    matches = store.query_similar_notes(dummy_vector, limit=1)
    assert len(matches) == 1
    assert matches[0]["id"] == "note-99"
    assert (
        matches[0]["content"]
        == "A note about local AI systems and embedding similarity."
    )
    assert "distance" in matches[0]

    # 3. Delete vector
    store.delete_note_vector("note-99")
    matches_after = store.query_similar_notes(dummy_vector, limit=1)
    assert len(matches_after) == 0
