"""Chat persistence for the GST Chatbot module (2026-07-05).

Lives in the SAME SQLite database as the AI Remarks module (settings.db_path,
via db.get_conn) — no new infrastructure. Tables are created lazily so the
existing init_db()/migration flow is untouched.
"""
from __future__ import annotations

import json

from ..db import get_conn, now

_DDL = """
CREATE TABLE IF NOT EXISTS chats (
    id         INTEGER PRIMARY KEY,
    title      TEXT NOT NULL DEFAULT 'New chat',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chat_messages (
    id         INTEGER PRIMARY KEY,
    chat_id    INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
    role       TEXT NOT NULL,              -- user | assistant
    content    TEXT NOT NULL,
    refs       TEXT NOT NULL DEFAULT '[]', -- JSON list of GST reference labels
    rag_used   INTEGER NOT NULL DEFAULT 0,
    thinking   INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chat_messages_chat ON chat_messages(chat_id);
"""


def ensure_tables() -> None:
    with get_conn() as conn:
        conn.executescript(_DDL)


def list_chats(q: str = "") -> list[dict]:
    """Newest-first chat list; q searches titles AND message bodies."""
    with get_conn() as conn:
        if q:
            rows = conn.execute(
                "SELECT DISTINCT c.* FROM chats c"
                " LEFT JOIN chat_messages m ON m.chat_id = c.id"
                " WHERE c.title LIKE ? OR m.content LIKE ?"
                " ORDER BY c.updated_at DESC LIMIT 200",
                (f"%{q}%", f"%{q}%")).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM chats ORDER BY updated_at DESC LIMIT 200").fetchall()
        return [dict(r) for r in rows]


def create_chat(title: str = "New chat") -> dict:
    t = now()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO chats (title, created_at, updated_at) VALUES (?, ?, ?)",
            (title[:80] or "New chat", t, t))
        return {"id": cur.lastrowid, "title": title[:80] or "New chat",
                "created_at": t, "updated_at": t}


def rename_chat(chat_id: int, title: str) -> None:
    with get_conn() as conn:
        conn.execute("UPDATE chats SET title = ?, updated_at = ? WHERE id = ?",
                     (title[:80], now(), chat_id))


def delete_chat(chat_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM chat_messages WHERE chat_id = ?", (chat_id,))
        conn.execute("DELETE FROM chats WHERE id = ?", (chat_id,))


def get_messages(chat_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM chat_messages WHERE chat_id = ? ORDER BY id",
            (chat_id,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["refs"] = json.loads(d.get("refs") or "[]")
        except Exception:
            d["refs"] = []
        out.append(d)
    return out


def add_message(chat_id: int, role: str, content: str,
                refs: list[str] | None = None, rag_used: bool = False,
                thinking: bool = False) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO chat_messages (chat_id, role, content, refs, rag_used,"
            " thinking, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (chat_id, role, content, json.dumps(refs or []),
             int(rag_used), int(thinking), now()))
        conn.execute("UPDATE chats SET updated_at = ? WHERE id = ?",
                     (now(), chat_id))
        return cur.lastrowid


def delete_last_assistant(chat_id: int) -> None:
    """Regenerate support: drop the trailing assistant turn."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, role FROM chat_messages WHERE chat_id = ?"
            " ORDER BY id DESC LIMIT 1", (chat_id,)).fetchone()
        if row and row["role"] == "assistant":
            conn.execute("DELETE FROM chat_messages WHERE id = ?", (row["id"],))


def export_markdown(chat_id: int) -> tuple[str, str]:
    """(filename, markdown) for the whole conversation."""
    with get_conn() as conn:
        chat = conn.execute("SELECT * FROM chats WHERE id = ?", (chat_id,)).fetchone()
    if not chat:
        return ("chat.md", "# Chat not found\n")
    lines = [f"# {chat['title']}", ""]
    for m in get_messages(chat_id):
        who = "**You**" if m["role"] == "user" else "**GST Assistant**"
        lines += [f"### {who}", "", m["content"], ""]
        if m["refs"]:
            lines += ["> GST References: " + ", ".join(m["refs"]), ""]
    safe = "".join(c if c.isalnum() or c in " -_" else "" for c in chat["title"])[:40]
    return (f"{safe or 'chat'}.md", "\n".join(lines))
