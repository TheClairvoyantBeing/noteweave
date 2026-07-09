"""Notes module implementing CRUD operations for the SQLite database."""

import json
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from core.db import get_db_connection
from core.embeddings import EmbeddingManager, VectorStore

# Initialize global managers for auto-embedding
embedding_manager = EmbeddingManager()
vector_store = VectorStore()


def create_note(
    content: str,
    title: str = "",
    tags: Optional[List[str]] = None,
    audio_path: Optional[str] = None,
    transcript_raw: Optional[str] = None,
) -> Dict[str, Any]:
    """Creates a new note in the database.

    Args:
        content (str): The markdown text content of the note.
        title (str): The title of the note. Defaults to "".
        tags (List[str], optional): List of tags associated with the note.
        audio_path (str, optional): Relative path to source recording file.
        transcript_raw (str, optional): Raw unedited output from Whisper.

    Returns:
        dict: The created note object.
    """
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

    # Auto-embed in vector store (handled resiliently to prevent breaking creation)
    try:
        embedding = embedding_manager.get_embedding(content)
        vector_store.upsert_note_vector(
            note_id=note_id,
            embedding=embedding,
            text=content,
            created_at=now,
            tags=tags_list,
        )
    except Exception as e:
        print(f"Warning: Failed to auto-embed note {note_id}: {e}", flush=True)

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


def get_note(note_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves a note from the database by its ID.

    Args:
        note_id (str): The unique UUID of the note.

    Returns:
        dict, optional: The note object if found and not deleted, else None.
    """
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


def update_note(
    note_id: str,
    content: Optional[str] = None,
    title: Optional[str] = None,
    tags: Optional[List[str]] = None,
) -> Optional[Dict[str, Any]]:
    """Updates selected fields of a note.

    Args:
        note_id (str): The UUID of the note.
        content (str, optional): New content.
        title (str, optional): New title.
        tags (List[str], optional): New list of tags.

    Returns:
        dict, optional: The updated note object, or None if the note was not found.
    """
    # Check if note exists
    existing = get_note(note_id)
    if existing is None:
        return None

    fields = []
    params = []

    if content is not None:
        fields.append("content = ?")
        params.append(content)
    if title is not None:
        fields.append("title = ?")
        params.append(title)
    if tags is not None:
        fields.append("tags = ?")
        params.append(json.dumps(tags))

    content_changed = content is not None and content != existing["content"]
    tags_changed = tags is not None and tags != existing["tags"]

    if not fields:
        return existing

    now = int(time.time())
    fields.append("updated_at = ?")
    params.append(now)
    params.append(note_id)

    with get_db_connection() as conn:
        conn.execute(
            f"UPDATE notes SET {', '.join(fields)} WHERE id = ? AND is_deleted = 0;",
            tuple(params),
        )
        conn.commit()

    # Update vector database if needed (handled resiliently)
    try:
        if content_changed:
            # Recompute embedding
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
        elif tags_changed:
            # Tags updated without content change - update metadata only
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
    existing = get_note(note_id)
    if existing is None:
        return False

    with get_db_connection() as conn:
        conn.execute(
            "UPDATE notes SET is_deleted = 1 WHERE id = ? AND is_deleted = 0;",
            (note_id,),
        )
        conn.commit()
    return True


def list_notes(
    query: Optional[str] = None,
    tag: Optional[str] = None,
    limit: int = 20,
    offset: int = 0,
) -> Tuple[List[Dict[str, Any]], int]:
    """Lists notes matching search query and tag filters, with pagination.

    Args:
        query (str, optional): Substring search to match against title or content.
        tag (str, optional): Specific tag note must have.
        limit (int): Maximum number of notes to return. Defaults to 20.
        offset (int): Pagination offset. Defaults to 0.

    Returns:
        tuple: (list of notes, total matching notes count).
    """
    where_clauses = ["is_deleted = 0"]
    params = []

    if query:
        where_clauses.append("(title LIKE ? OR content LIKE ?)")
        search_pattern = f"%{query}%"
        params.extend([search_pattern, search_pattern])

    if tag:
        # Match inside JSON serialized tags text
        where_clauses.append("tags LIKE ?")
        tag_pattern = f'%"{tag}"%'
        params.append(tag_pattern)

    where_sql = " AND ".join(where_clauses)

    with get_db_connection() as conn:
        # Get total count first
        count_row = conn.execute(
            f"SELECT COUNT(*) as total FROM notes WHERE {where_sql};", tuple(params)
        ).fetchone()
        total = count_row["total"]

        # Get paginated rows
        select_sql = f"""
            SELECT * FROM notes 
            WHERE {where_sql} 
            ORDER BY created_at DESC 
            LIMIT ? OFFSET ?;
        """
        rows = conn.execute(select_sql, tuple(params + [limit, offset])).fetchall()

    notes = []
    for r in rows:
        notes.append(
            {
                "id": r["id"],
                "title": r["title"],
                "content": r["content"],
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
                "tags": json.loads(r["tags"]),
                "audio_path": r["audio_path"],
                "transcript_raw": r["transcript_raw"],
                "is_deleted": r["is_deleted"],
            }
        )

    return notes, total
