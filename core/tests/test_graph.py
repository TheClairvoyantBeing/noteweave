"""Unit tests for the dynamic graph generation module."""

import os
from collections.abc import Generator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from core.db import init_db
from core.graph import generate_graph
from core.links import create_link
from core.notes import create_note


@pytest.fixture(autouse=True)
def test_db(tmp_path: Path) -> Generator[None, None, None]:
    """Configures a temporary SQLite database for graph module tests."""
    db_file = tmp_path / "test_graph.db"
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
    """Mocks notes module embedding calls to prevent real SentenceTransformers calls."""
    from core import notes

    mock_manager = MagicMock()
    mock_manager.get_embedding.return_value = [0.1] * 384
    mock_store = MagicMock()
    monkeypatch.setattr(notes, "embedding_manager", mock_manager)
    monkeypatch.setattr(notes, "vector_store", mock_store)
    yield


@patch("core.graph.VectorStore")
def test_generate_graph_logic(mock_vector_store_cls: MagicMock) -> None:
    """Verifies manual edges, tag overlap edges, and similarity edge threshold calculations."""
    # 1. Seed test notes
    n1 = create_note(content="Tag overlap note", title="Note One", tags=["work"])
    n2 = create_note(
        content="Tag overlap note, similarity target",
        title="Note Two",
        tags=["work", "local"],
    )
    n3 = create_note(content="Isolated note", title="Note Three", tags=["personal"])

    id1 = n1["id"]
    id2 = n2["id"]
    id3 = n3["id"]

    # 2. Add a manual link between n1 and n3
    create_link(source_id=id1, target_id=id3, reason="manual")

    # 3. Configure mock VectorStore embeddings return
    # n1 and n2 have high similarity (0.95), n2 and n3 have low similarity (0.1)
    mock_store_inst = MagicMock()
    mock_store_inst.get_all_embeddings.return_value = {
        id1: [0.1] * 384,
        id2: [0.11] * 384,  # Close to id1 -> similarity ~ 1.0
        id3: [-0.1] * 384,  # Far away
    }
    mock_vector_store_cls.return_value = mock_store_inst

    # 4. Generate graph without filters
    graph = generate_graph()
    assert len(graph["nodes"]) == 3

    # Edges should consist of:
    # A. Manual link: n1 - n3
    # B. Tag overlap: n1 - n2 (share "work")
    # C. Embedding similarity: n1 - n2
    edges = graph["edges"]
    assert len(edges) == 3

    # Verify manual link exists
    manual_edges = [e for e in edges if e["reason"] == "manual"]
    assert len(manual_edges) == 1
    assert {manual_edges[0]["source"], manual_edges[0]["target"]} == {id1, id3}

    # Verify tag overlap link exists
    tag_edges = [e for e in edges if e["reason"] == "tag_overlap"]
    assert len(tag_edges) == 1
    assert {tag_edges[0]["source"], tag_edges[0]["target"]} == {id1, id2}

    # Verify similarity link exists
    sim_edges = [e for e in edges if e["reason"] == "embedding_similarity"]
    assert len(sim_edges) == 1
    assert {sim_edges[0]["source"], sim_edges[0]["target"]} == {id1, id2}
    assert sim_edges[0]["weight"] > 0.9

    # 5. Generate graph with tag filter "personal"
    filtered_tag_graph = generate_graph(tag="personal")
    assert len(filtered_tag_graph["nodes"]) == 1
    assert filtered_tag_graph["nodes"][0]["id"] == id3
    # Edges between filtered nodes should be empty since id3 has no personal connections
    assert len(filtered_tag_graph["edges"]) == 0
