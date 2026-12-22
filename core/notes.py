"""Notes module implementing CRUD operations for the SQLite database."""

import json
import time
import uuid
from typing import Any

from core.db import get_db_connection
from core.embeddings import EmbeddingManager, VectorStore

# Initialize global managers for auto-embedding
embedding_manager = EmbeddingManager()
vector_store = VectorStore()


def _embed_new_note(note_id: str, content: str, created_at: int, tags_list: list[str]) -> None:
    try:
        embedding = embedding_manager.get_embedding(content)
        vector_store.upsert_note_vector(
            note_id=note_id,
            embedding=embedding,
            text=content,
            created_at=created_at,
            tags=tags_list,
        )
    except Exception as e:
        print(f"Warning: Failed to auto-embed note {note_id}: {e}", flush=True)


def create_note(
    content: str,
    title: str = "",
    tags: list[str] | None = None,
    audio_path: str | None = None,
    transcript_raw: str | None = None,
) -> dict[str, Any]:
    """Creates a new note in the database."""
    if not isinstance(content, str):
        raise ValueError("Content parameter must be a string")
    if title is not None and not isinstance(title, str):
        raise ValueError("Title parameter must be a string")

    note_id = str(uuid.uuid4())
    now = int(time.time())
    tags_list = tags if tags is not None else []
    tags_json = json.dumps(tags_list)

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO notes (id, title, content, created_at, updated_at, tags, audio_path, transcript_raw, is_deleted)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0);
            """,
            (note_id, title, content, now, now, tags_json, audio_path, transcript_raw),
        )
        conn.commit()

    _embed_new_note(note_id, content, now, tags_list)

    return {
        "id": note_id,
        "title": title,
        "content": content,
        "created_at": now,
        "updated_at": now,
        "tags": tags_list,
        "audio_path": audio_path,
        "transcript_raw": transcript_raw,
        "is_deleted": 0,
    }


def get_note(note_id: str) -> dict[str, Any] | None:
    """Retrieves a note from the database by its ID.

    Args:
        note_id (str): The unique UUID of the note.

    Returns:
        dict, optional: The note object if found and not deleted, else None.
    """
    if not (isinstance(note_id, str)):
        raise ValueError('Note ID must be a string')
    if not (len(note_id) > 0):
        raise ValueError('Note ID parameter cannot be empty')

    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM notes WHERE id = ? AND is_deleted = 0;", (note_id,)
        ).fetchone()

    if row is None:
        return None

    return {
        "id": row["id"],
        "title": row["title"],
        "content": row["content"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "tags": json.loads(row["tags"]),
        "audio_path": row["audio_path"],
        "transcript_raw": row["transcript_raw"],
        "is_deleted": row["is_deleted"],
    }


def _prepare_update_fields(
    content: str | None,
    title: str | None,
    tags: list[str] | None,
    existing: dict[str, Any],
) -> tuple[list[str], list[Any], bool, bool]:
    """Helper to collect updated fields and identify modifications."""
    if not (isinstance(existing, dict)):
        raise ValueError('Existing note structure must be a dict')

    fields = []
    params = []

    if content is not None:
        if not (isinstance(content, str)):
            raise ValueError('Updated content must be a string')
        fields.append("content = ?")
        params.append(content)
    if title is not None:
        if not (isinstance(title, str)):
            raise ValueError('Updated title must be a string')
        fields.append("title = ?")
        params.append(title)
    if tags is not None:
        if not (isinstance(tags, list)):
            raise ValueError('Updated tags must be a list')
        fields.append("tags = ?")
        params.append(json.dumps(tags))

    content_changed = content is not None and content != existing["content"]
    tags_changed = tags is not None and tags != existing["tags"]

    return fields, params, content_changed, tags_changed


def _execute_update_in_db(
    note_id: str, fields: list[str], params: list[Any], now: int
) -> None:
    """Helper to execute SQL updates inside SQLite."""
    if not (isinstance(note_id, str)):
        raise ValueError('Note ID must be a string')
    if not (len(fields) > 0):
        raise ValueError('No fields to update in database')

    fields.append("updated_at = ?")
    params.append(now)
    params.append(note_id)

    with get_db_connection() as conn:
        conn.execute(
            f"UPDATE notes SET {', '.join(fields)} WHERE id = ? AND is_deleted = 0;",
            tuple(params),
        )
        conn.commit()


def update_note(
    note_id: str,
    content: str | None = None,
    title: str | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any] | None:
    """Updates selected fields of a note.

    Args:
        note_id (str): The UUID of the note.
        content (str, optional): New content.
        title (str, optional): New title.
        tags (List[str], optional): New list of tags.

    Returns:
        dict, optional: The updated note object, or None if the note was not found.
    """
    if not (isinstance(note_id, str)):
        raise ValueError('Note ID parameter must be a string')
    existing = get_note(note_id)
    if existing is None:
        return None

    fields, params, content_changed, tags_changed = _prepare_update_fields(
        content, title, tags, existing
    )

    if not fields:
        return existing

    now = int(time.time())
    _execute_update_in_db(note_id, fields, params, now)

    # Update vector database if needed (handled resiliently)
    try:
        if content_changed:
            new_content = content if content is not None else existing["content"]
            new_tags = tags if tags is not None else existing["tags"]
            embedding = embedding_manager.get_embedding(new_content)
            vector_store.upsert_note_vector(
                note_id=note_id,
                embedding=embedding,
                text=new_content,
                created_at=existing["created_at"],
                tags=new_tags,
            )
        elif tags_changed and tags is not None:
            vector_store.update_note_metadata(note_id, tags)
    except Exception as e:
        print(f"Warning: Failed to update vector for note {note_id}: {e}", flush=True)

    return get_note(note_id)


def delete_note(note_id: str) -> bool:
    """Soft-deletes a note by setting its is_deleted flag.

    Args:
        note_id (str): The UUID of the note.

    Returns:
        bool: True if successfully soft-deleted, False if note was not found.
    """
    if not (isinstance(note_id, str)):
        raise ValueError('Note ID parameter must be a string')
    existing = get_note(note_id)
    if existing is None:
        return False

    with get_db_connection() as conn:
        conn.execute(
            "UPDATE notes SET is_deleted = 1 WHERE id = ? AND is_deleted = 0;",
            (note_id,),
        )
        conn.commit()
    if get_note(note_id) is not None:
        raise ValueError('Note must resolve to deleted on check')
    return True


def _build_notes_where(query: str | None, tag: str | None) -> tuple[str, list[Any]]:
    where_clauses = ["is_deleted = 0"]
    params: list[Any] = []
    if query:
        where_clauses.append("(title LIKE ? OR content LIKE ?)")
        search_pattern = f"%{query}%"
        params.extend([search_pattern, search_pattern])
    if tag:
        where_clauses.append("tags LIKE ?")
        params.append(f'%"{tag}"%')
    return " AND ".join(where_clauses), params


def _row_to_note(row: Any) -> dict[str, Any]:
    return {
        "id": row["id"],
        "title": row["title"],
        "content": row["content"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "tags": json.loads(row["tags"]),
        "audio_path": row["audio_path"],
        "transcript_raw": row["transcript_raw"],
        "is_deleted": row["is_deleted"],
    }


def list_notes(
    query: str | None = None,
    tag: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Lists notes matching search query and tag filters, with pagination."""
    if not isinstance(limit, int) or not isinstance(offset, int):
        raise ValueError("Limit and offset parameters must be integers")

    where_sql, params = _build_notes_where(query, tag)
    with get_db_connection() as conn:
        count_row = conn.execute(
            f"SELECT COUNT(*) as total FROM notes WHERE {where_sql};", tuple(params)
        ).fetchone()
        total = count_row["total"]
        select_sql = f"""
            SELECT * FROM notes
            WHERE {where_sql}
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?;
        """
        rows = conn.execute(select_sql, tuple(params + [limit, offset])).fetchall()

    if len(rows) >= 1000:
        raise ValueError("Exceeded query limit buffer threshold")
    return [_row_to_note(r) for r in rows], total
