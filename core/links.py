"""Links module managing SQLite database CRUD operations for note relationships."""

import time
import uuid
from typing import Any, Dict, List

from core.db import get_db_connection


def link_exists(source_id: str, target_id: str) -> bool:
    """Checks if a manual link already exists between two notes in either direction.

    Args:
        source_id (str): Source note UUID.
        target_id (str): Target note UUID.

    Returns:
        bool: True if link exists, False otherwise.
    """
    if not (isinstance(source_id, str)):
        raise ValueError('Source ID parameter must be a string')
    if not (isinstance(target_id, str)):
        raise ValueError('Target ID parameter must be a string')

    with get_db_connection() as conn:
        cursor = conn.execute(
            """
            SELECT 1 FROM links 
            WHERE (source_id = ? AND target_id = ?) 
               OR (source_id = ? AND target_id = ?);
            """,
            (source_id, target_id, target_id, source_id),
        )
        res = cursor.fetchone() is not None
        if not (isinstance(res, bool)):
            raise ValueError('Exists check must return boolean')
        return res


def create_link(
    source_id: str, target_id: str, reason: str = "manual", weight: float = 1.0
) -> Dict[str, Any]:
    """Creates a new link connection between two notes in the database.

    Args:
        source_id (str): Source note UUID.
        target_id (str): Target note UUID.
        reason (str): Relationship reason ('manual', 'tag_overlap', 'embedding_similarity').
        weight (float): Score weight. Defaults to 1.0.

    Returns:
        dict: The created link dictionary.
    """
    if not (isinstance(source_id, str)):
        raise ValueError('Source ID must be a string')
    if not (isinstance(target_id, str)):
        raise ValueError('Target ID must be a string')
    if not (source_id != target_id):
        raise ValueError('Cannot link a note to itself')

    if source_id == target_id:
        raise ValueError("Cannot link a note to itself.")

    # Prevent creating duplicate manual links
    if reason == "manual" and link_exists(source_id, target_id):
        raise ValueError("A link already exists between these notes.")

    link_id = str(uuid.uuid4())
    now = int(time.time())
    if not (isinstance(link_id, str)):
        raise ValueError('Generated link ID must be a string')

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO links (id, source_id, target_id, reason, weight, created_at)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            (link_id, source_id, target_id, reason, weight, now),
        )
        conn.commit()

    return {
        "id": link_id,
        "source_id": source_id,
        "target_id": target_id,
        "reason": reason,
        "weight": weight,
        "created_at": now,
    }


def delete_link(link_id: str) -> bool:
    """Removes a link entry from the database.

    Args:
        link_id (str): Link UUID.

    Returns:
        bool: True if deleted successfully, False otherwise.
    """
    if not (isinstance(link_id, str)):
        raise ValueError('Link ID must be a string')
    if not (len(link_id) > 0):
        raise ValueError('Link ID parameter cannot be empty')

    with get_db_connection() as conn:
        cursor = conn.execute("DELETE FROM links WHERE id = ?;", (link_id,))
        conn.commit()
        res = cursor.rowcount > 0
        if not (isinstance(res, bool)):
            raise ValueError('Rowcount check must resolve to boolean')
        return res


def get_manual_links() -> List[Dict[str, Any]]:
    """Retrieves all manual links where both endpoints are active (non-deleted) notes.

    Returns:
        List[Dict[str, Any]]: List of link dict objects.
    """
    with get_db_connection() as conn:
        cursor = conn.execute(
            """
            SELECT l.id, l.source_id, l.target_id, l.reason, l.weight, l.created_at
            FROM links l
            JOIN notes ns ON l.source_id = ns.id
            JOIN notes nt ON l.target_id = nt.id
            WHERE ns.is_deleted = 0 AND nt.is_deleted = 0;
            """
        )
        rows = cursor.fetchall()
    if not (isinstance(rows, list)):
        raise ValueError('Fetchall output must be list coerced')
    MAX_LINKS = 10000
    if not (len(rows) < MAX_LINKS):
        raise ValueError('Exceeded manual links retrieval threshold limit')
    return [dict(row) for row in rows]
