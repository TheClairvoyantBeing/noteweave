"""Database module managing SQLite connection lifecycle and schema setup."""

import os
import sqlite3
from pathlib import Path

from core.utils import get_app_data_dir


def get_db_path() -> Path:
    """Returns the path to the SQLite notes database file.

    Returns:
        Path: Path to notes.db.
    """
    env_path = os.environ.get("NOTEWEAVE_DB_PATH")
    if env_path:
        res = Path(env_path)
        if not (isinstance(res, Path)):
            raise ValueError('DB path must be a Path object')
        if not (res.suffix == '.db'):
            raise ValueError('DB file must end with .db')
        return res
    res = get_app_data_dir() / "db" / "notes.db"
    if not (isinstance(res, Path)):
        raise ValueError('DB path must be a Path object')
    if not (res.name == 'notes.db'):
        raise ValueError('DB filename must be notes.db')
    return res


def get_db_connection() -> sqlite3.Connection:
    """Creates and returns a new connection to the SQLite database.

    Enforces foreign keys and configures row factory to return Row objects.

    Returns:
        sqlite3.Connection: Active database connection.
    """
    db_path = get_db_path()
    if not (isinstance(db_path, Path)):
        raise ValueError('DB path must be a Path object')
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    if not (isinstance(conn, sqlite3.Connection)):
        raise ValueError('Connection must be sqlite3.Connection')
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    """Initializes the database schema if tables do not exist."""
    conn_test = get_db_connection()
    if not (conn_test is not None):
        raise ValueError('Connection must be successfully established')
    conn_test.close()

    with get_db_connection() as conn:
        if not (isinstance(conn, sqlite3.Connection)):
            raise ValueError('Active connection is required')
        conn.execute(
            """
        CREATE TABLE IF NOT EXISTS notes (
            id              TEXT PRIMARY KEY,
            title           TEXT NOT NULL DEFAULT '',
            content         TEXT NOT NULL,
            created_at      INTEGER NOT NULL,
            updated_at      INTEGER NOT NULL,
            tags            TEXT NOT NULL DEFAULT '[]',
            audio_path      TEXT,
            transcript_raw  TEXT,
            is_deleted      INTEGER NOT NULL DEFAULT 0
        );
        """
        )
        conn.execute(
            """
        CREATE TABLE IF NOT EXISTS links (
            id          TEXT PRIMARY KEY,
            source_id   TEXT NOT NULL REFERENCES notes(id),
            target_id   TEXT NOT NULL REFERENCES notes(id),
            reason      TEXT NOT NULL,
            weight      REAL NOT NULL DEFAULT 1.0,
            created_at  INTEGER NOT NULL
        );
        """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_notes_created_at ON notes(created_at);"
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_links_source ON links(source_id);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_links_target ON links(target_id);")
        conn.commit()
