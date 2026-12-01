"""SQLite database operations — stdlib sqlite3 only (no SQLAlchemy)."""

from __future__ import annotations
import datetime
import sqlite3
from typing import List, Optional
from core.config import DB_PATH

_SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT DEFAULT 'New Conversation',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    has_attachment INTEGER DEFAULT 0,
    attachment_name TEXT
);

CREATE TABLE IF NOT EXISTS preferences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT UNIQUE NOT NULL,
    value TEXT,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id);
"""


def _now_iso() -> str:
    return datetime.datetime.utcnow().isoformat(sep=" ", timespec="seconds")


def _parse_dt(value: Optional[str]) -> Optional[datetime.datetime]:
    if not value:
        return None
    try:
        return datetime.datetime.fromisoformat(value)
    except ValueError:
        return None


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def _init_db():
    conn = _connect()
    try:
        conn.executescript(_SCHEMA)
        conn.commit()
    finally:
        conn.close()


class Conversation:
    """Lightweight record returned by DB.new_conversation()."""

    def __init__(self, id: int, title: str, created_at: datetime.datetime, updated_at: datetime.datetime):
        self.id = id
        self.title = title
        self.created_at = created_at
        self.updated_at = updated_at


class DB:
    """High-level database operations (stdlib sqlite3)."""

    @staticmethod
    def new_conversation(title: str = "New Conversation") -> Conversation:
        now = _now_iso()
        conn = _connect()
        try:
            cur = conn.execute(
                "INSERT INTO conversations (title, created_at, updated_at) VALUES (?, ?, ?)",
                (title, now, now),
            )
            conn.commit()
            dt = _parse_dt(now)
            return Conversation(cur.lastrowid, title, dt, dt)
        finally:
            conn.close()

    @staticmethod
    def list_conversations() -> List[dict]:
        conn = _connect()
        try:
            rows = conn.execute(
                """
                SELECT c.id, c.title, c.created_at, c.updated_at,
                       (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) AS message_count
                FROM conversations c
                ORDER BY c.updated_at DESC
                """
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "title": r["title"],
                    "created_at": _parse_dt(r["created_at"]),
                    "updated_at": _parse_dt(r["updated_at"]),
                    "message_count": r["message_count"],
                }
                for r in rows
            ]
        finally:
            conn.close()

    @staticmethod
    def get_messages(conversation_id: int) -> List[dict]:
        conn = _connect()
        try:
            rows = conn.execute(
                """
                SELECT id, role, content, created_at, has_attachment, attachment_name
                FROM messages
                WHERE conversation_id = ?
                ORDER BY id
                """,
                (conversation_id,),
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "role": r["role"],
                    "content": r["content"],
                    "created_at": _parse_dt(r["created_at"]),
                    "has_attachment": bool(r["has_attachment"]),
                    "attachment_name": r["attachment_name"],
                }
                for r in rows
            ]
        finally:
            conn.close()

    @staticmethod
    def add_message(
        conversation_id: int,
        role: str,
        content: str,
        attachment_name: Optional[str] = None,
    ) -> int:
        now = _now_iso()
        conn = _connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO messages (conversation_id, role, content, created_at, has_attachment, attachment_name)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (conversation_id, role, content, now, 1 if attachment_name else 0, attachment_name),
            )
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (now, conversation_id),
            )
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()

    @staticmethod
    def rename_conversation(conversation_id: int, title: str):
        conn = _connect()
        try:
            conn.execute("UPDATE conversations SET title = ? WHERE id = ?", (title, conversation_id))
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def delete_conversation(conversation_id: int):
        conn = _connect()
        try:
            conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def search_conversations(query: str) -> List[dict]:
        conn = _connect()
        try:
            like = f"%{query}%"
            rows = conn.execute(
                """
                SELECT DISTINCT c.id, c.title, c.updated_at
                FROM conversations c
                JOIN messages m ON m.conversation_id = c.id
                WHERE m.content LIKE ? COLLATE NOCASE
                ORDER BY c.updated_at DESC
                """,
                (like,),
            ).fetchall()
            return [
                {"id": r["id"], "title": r["title"], "updated_at": _parse_dt(r["updated_at"])}
                for r in rows
            ]
        finally:
            conn.close()

    @staticmethod
    def auto_title(conversation_id: int, first_user_message: str) -> str:
        """Generate a short title from the first user message."""
        title = first_user_message[:60].strip().rstrip(".?!")
        if len(first_user_message) > 60:
            title += "…"
        DB.rename_conversation(conversation_id, title)
        return title


# Initialise DB on import
_init_db()
