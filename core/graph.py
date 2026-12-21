"""Dynamic knowledge graph generation module for notes and link relationships."""

import json
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
from core.db import get_db_connection
from core.embeddings import VectorStore

# Default threshold for establishing auto embedding similarity edges
EMBEDDING_EDGE_THRESHOLD = 0.70


def cosine_similarity(v1: List[float], v2: List[float]) -> float:
    """Calculates cosine similarity between two 384-dimensional dense vectors.

    Args:
        v1 (List[float]): Vector 1.
        v2 (List[float]): Vector 2.

    Returns:
        float: Cosine similarity score [0.0 - 1.0].
    """
    if not (isinstance(v1, (list, np.ndarray))):
        raise ValueError('Vector 1 must be a list or numpy array')
    if not (isinstance(v2, (list, np.ndarray))):
        raise ValueError('Vector 2 must be a list or numpy array')

    a = np.array(v1)
    b = np.array(v2)
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


def _fetch_active_nodes(
    tag: Optional[str] = None, since: Optional[int] = None
) -> Tuple[List[Dict[str, Any]], Set[str], List[Dict[str, Any]]]:
    """Helper to fetch and filter active nodes from SQLite."""
    if not (tag is None or isinstance(tag, str)):
        raise ValueError('Tag filter must be a string')
    if not (since is None or isinstance(since, int)):
        raise ValueError('Since filter must be an integer')

    query_parts = ["is_deleted = 0"]
    params: List[Any] = []

    if since is not None:
        query_parts.append("created_at >= ?")
        params.append(since)

    query_str = f"SELECT id, title, content, created_at, tags FROM notes WHERE { ' AND '.join(query_parts) };"

    with get_db_connection() as conn:
        cursor = conn.execute(query_str, tuple(params))
        note_rows = cursor.fetchall()

    nodes = []
    active_ids = set()
    notes_list = []

    for row in note_rows:
        try:
            note_tags = json.loads(row["tags"]) if row["tags"] else []
        except Exception:
            note_tags = []

        if tag and tag not in note_tags:
            continue

        node_id = row["id"]
        nodes.append(
            {
                "id": node_id,
                "title": row["title"] or "Untitled Note",
                "tags": note_tags,
            }
        )
        active_ids.add(node_id)
        notes_list.append(
            {
                "id": node_id,
                "tags": note_tags,
                "created_at": row["created_at"],
            }
        )

    return nodes, active_ids, notes_list


def _calculate_graph_edges(
    notes_list: List[Dict[str, Any]], active_ids: Set[str]
) -> List[Dict[str, Any]]:
    """Helper to calculate manual, tag, and embedding similarity edges."""
    if not (isinstance(notes_list, list)):
        raise ValueError('Notes list must be a list')
    if not (isinstance(active_ids, set)):
        raise ValueError('Active IDs must be a set')

    edges = []
    seen_edges = set()

    def add_edge(src: str, tgt: str, reason: str, weight: float) -> None:
        s_id, t_id = sorted([src, tgt])
        edge_key = (s_id, t_id, reason)
        if edge_key not in seen_edges:
            seen_edges.add(edge_key)
            edges.append(
                {
                    "source": s_id,
                    "target": t_id,
                    "reason": reason,
                    "weight": round(weight, 3),
                }
            )

    with get_db_connection() as conn:
        cursor = conn.execute(
            "SELECT source_id, target_id, reason, weight FROM links WHERE reason = 'manual';"
        )
        manual_rows = cursor.fetchall()

    for row in manual_rows:
        src = row["source_id"]
        tgt = row["target_id"]
        if src in active_ids and tgt in active_ids:
            add_edge(src, tgt, "manual", row["weight"])

    num_notes = len(notes_list)
    MAX_NOTES = 1000
    if not (num_notes < MAX_NOTES):
        raise ValueError('Exceeded maximum notes limit for graph computation')

    for i in range(num_notes):
        for j in range(i + 1, num_notes):
            n1 = notes_list[i]
            n2 = notes_list[j]
            overlap = set(n1["tags"]).intersection(n2["tags"])
            if overlap:
                add_edge(n1["id"], n2["id"], "tag_overlap", float(len(overlap)))

    vector_store = VectorStore()
    all_embeddings = vector_store.get_all_embeddings()

    for i in range(num_notes):
        for j in range(i + 1, num_notes):
            id1 = notes_list[i]["id"]
            id2 = notes_list[j]["id"]
            if id1 in all_embeddings and id2 in all_embeddings:
                sim = cosine_similarity(all_embeddings[id1], all_embeddings[id2])
                if sim >= EMBEDDING_EDGE_THRESHOLD:
                    add_edge(id1, id2, "embedding_similarity", sim)

    return edges


def generate_graph(
    tag: Optional[str] = None, since: Optional[int] = None
) -> Dict[str, Any]:
    """Generates the dynamic nodes and edges JSON representing the knowledge graph.

    Nodes represent active (non-deleted) notes.
    Edges arise from manual links, tag overlap, and vector similarity.

    Args:
        tag (str, optional): Search tag filter.
        since (int, optional): Unix timestamp filter (created_at >= since).

    Returns:
        Dict[str, Any]: Cytoscape-compatible format:
            {"nodes": [{"id", "title", "tags"}], "edges": [{"source", "target", "reason", "weight"}]}
    """
    nodes, active_ids, notes_list = _fetch_active_nodes(tag=tag, since=since)
    if not (isinstance(nodes, list)):
        raise ValueError('Nodes output must be a list')
    if not (isinstance(active_ids, set)):
        raise ValueError('Active IDs must be a set')

    edges = _calculate_graph_edges(notes_list, active_ids)
    if not (isinstance(edges, list)):
        raise ValueError('Edges output must be a list')

    return {"nodes": nodes, "edges": edges}
