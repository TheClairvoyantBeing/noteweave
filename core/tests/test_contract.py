"""HTTP Black-Box Contract Test Suite running against a live local server instance.

This test suite simulates a black-box client (such as Kotlin, Swift, or Tauri)
communicating with the NoteWeave core service solely over HTTP. It imports NO internal
core logic within the assertions to prove API contract boundary isolation.
"""

import logging
import os
import socket
import threading
import time
from collections.abc import Generator
from unittest.mock import patch

import pytest
import requests
import uvicorn

from core.db import init_db


def find_free_port() -> int:
    """Finds a free TCP port on localhost."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module", autouse=True)
def test_db(tmp_path_factory: pytest.TempPathFactory) -> Generator[None, None, None]:
    """Configures a temporary SQLite database for contract isolation."""
    tmp_path = tmp_path_factory.mktemp("contract_db")
    db_file = tmp_path / "test_contract.db"
    old_env = os.environ.get("NOTEWEAVE_DB_PATH")
    os.environ["NOTEWEAVE_DB_PATH"] = str(db_file)

    init_db()

    yield

    if old_env is not None:
        os.environ["NOTEWEAVE_DB_PATH"] = old_env
    else:
        del os.environ["NOTEWEAVE_DB_PATH"]


@pytest.fixture(scope="module", autouse=True)
def mock_core_models() -> Generator[None, None, None]:
    """Mocks vector store, embeddings, and LLM runner before server thread starts."""
    with patch("core.main.embedding_manager") as mock_em, patch(
        "core.main.vector_store"
    ) as mock_vs, patch("core.main.llm_runner") as mock_llm:

        mock_em.get_embedding.return_value = [0.1] * 384
        mock_vs.get_all_embeddings.return_value = {}
        mock_llm.generate_chat_response.return_value = "Mocked chat response"

        yield


@pytest.fixture(scope="module")
def server_url() -> Generator[str, None, None]:
    """Starts the FastAPI service on a random local port in a background thread."""
    port = find_free_port()
    url = f"http://127.0.0.1:{port}"

    # Run Uvicorn in a daemon thread
    server_thread = threading.Thread(
        target=lambda: uvicorn.run(
            "core.main:app",
            host="127.0.0.1",
            port=port,
            log_level="warning",
        ),
        daemon=True,
    )
    server_thread.start()

    # Wait for the service to start accepting connections
    started = False
    last_error: requests.exceptions.RequestException | None = None
    for _ in range(20):
        try:
            res = requests.get(f"{url}/health", timeout=0.5)
            if res.status_code == 200:
                started = True
                break
        except requests.exceptions.RequestException as exc:
            last_error = exc
        time.sleep(0.1)

    if not started:
        logging.getLogger(__name__).error("FastAPI contract server startup failed: %s", last_error)
        raise RuntimeError(f"FastAPI server failed to start in background thread: {last_error}")

    yield url


def test_contract_health(server_url: str) -> None:
    """Verifies standard Health endpoint status shape."""
    res = requests.get(f"{server_url}/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_contract_notes_crud(server_url: str) -> None:
    """Verifies Notes HTTP CRUD schema boundaries."""
    # 1. Create a note
    payload = {
        "content": "Meeting transcript about packaging rules",
        "title": "Packaging Sync",
        "tags": ["work", "sync"],
    }
    res_create = requests.post(f"{server_url}/notes", json=payload)
    assert res_create.status_code == 201
    note = res_create.json()
    assert "id" in note
    assert note["title"] == "Packaging Sync"
    assert note["content"] == "Meeting transcript about packaging rules"
    assert note["tags"] == ["work", "sync"]
    assert "created_at" in note
    note_id = note["id"]

    # 2. Get list of notes
    res_list = requests.get(f"{server_url}/notes?limit=10")
    assert res_list.status_code == 200
    list_payload = res_list.json()
    assert "notes" in list_payload
    assert "total" in list_payload
    assert list_payload["total"] >= 1
    assert any(n["id"] == note_id for n in list_payload["notes"])

    # 3. Read specific note
    res_read = requests.get(f"{server_url}/notes/{note_id}")
    assert res_read.status_code == 200
    assert res_read.json()["id"] == note_id

    # 4. Patch note tags
    res_patch = requests.patch(
        f"{server_url}/notes/{note_id}", json={"tags": ["work", "final"]}
    )
    assert res_patch.status_code == 200
    assert res_patch.json()["tags"] == ["work", "final"]

    # 5. Delete note
    res_delete = requests.delete(f"{server_url}/notes/{note_id}")
    assert res_delete.status_code == 200
    assert res_delete.json() == {"deleted": True}

    # 6. Read deleted note (should throw NOT_FOUND error shape)
    res_read_deleted = requests.get(f"{server_url}/notes/{note_id}")
    assert res_read_deleted.status_code == 404
    err_body = res_read_deleted.json()
    err_detail = err_body.get("detail", err_body)
    assert "error" in err_detail
    assert err_detail["error"]["code"] == "NOT_FOUND"


def test_contract_links_and_graph(server_url: str) -> None:
    """Verifies Links CRUD and Graph serialization schema boundaries."""
    # Seed two notes for linking
    n1 = requests.post(
        f"{server_url}/notes",
        json={"content": "Content Node A", "title": "A", "tags": ["graph"]},
    ).json()
    n2 = requests.post(
        f"{server_url}/notes",
        json={"content": "Content Node B", "title": "B", "tags": ["graph"]},
    ).json()
    id1 = n1["id"]
    id2 = n2["id"]

    # 1. Establish manual relationship link
    payload = {"source_id": id1, "target_id": id2, "reason": "manual"}
    res_link = requests.post(f"{server_url}/links", json=payload)
    assert res_link.status_code == 201
    link = res_link.json()
    assert "id" in link
    assert link["source_id"] == id1
    assert link["target_id"] == id2
    link_id = link["id"]

    # 2. Get dynamic graph structure
    res_graph = requests.get(f"{server_url}/graph?tag=graph")
    assert res_graph.status_code == 200
    graph = res_graph.json()
    assert "nodes" in graph
    assert "edges" in graph
    assert len(graph["nodes"]) == 2
    assert len(graph["edges"]) >= 1
    edge = graph["edges"][0]
    assert "source" in edge
    assert "target" in edge
    assert "reason" in edge

    # 3. Delete relationship link
    res_del_link = requests.delete(f"{server_url}/links/{link_id}")
    assert res_del_link.status_code == 200
    assert res_del_link.json() == {"deleted": True}
