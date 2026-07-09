#!/usr/bin/env python3
"""Script to backfill vector embeddings for existing SQLite notes into ChromaDB."""

import json
import os
import sys

# Ensure parent directory is in sys.path so we can import core modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.db import get_db_connection
from core.embeddings import EmbeddingManager, VectorStore


def backfill_embeddings() -> None:
    """Reads all non-deleted notes from SQLite, calculates embeddings, and upserts to Chroma."""
    print("Initializing embedding manager and vector store...")
    manager = EmbeddingManager()
    store = VectorStore()

    print("Fetching active notes from SQLite database...")
    with get_db_connection() as conn:
        cursor = conn.execute(
            "SELECT id, title, content, created_at, tags FROM notes WHERE is_deleted = 0;"
        )
        notes = cursor.fetchall()

    if not notes:
        print("No active notes found to backfill.")
        return

    print(f"Found {len(notes)} notes. Starting backfill...")
    success_count = 0

    for note in notes:
        note_id = note["id"]
        content = note["content"]
        created_at = note["created_at"]
        tags_raw = note["tags"]

        try:
            tags = json.loads(tags_raw) if tags_raw else []
        except Exception:
            tags = []

        print(f"Embedding note '{note_id}'...")
        try:
            embedding = manager.get_embedding(content)
            store.upsert_note_vector(
                note_id=note_id,
                embedding=embedding,
                text=content,
                created_at=created_at,
                tags=tags,
            )
            success_count += 1
        except Exception as e:
            print(f"Error embedding note '{note_id}': {e}")

    print(
        f"Backfill complete. Successfully processed {success_count}/{len(notes)} notes."
    )


if __name__ == "__main__":
    backfill_embeddings()
