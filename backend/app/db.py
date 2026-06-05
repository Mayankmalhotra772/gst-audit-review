import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS gst_sections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    node_id TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    parent_node_id TEXT,
    level TEXT NOT NULL,
    page_num INTEGER DEFAULT 0,
    text TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_gst_sections_level ON gst_sections(level);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    original_name TEXT NOT NULL,
    stored_name TEXT NOT NULL,
    extraction_method TEXT,
    page_count INTEGER DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'processing',
    export_path TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS paragraphs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL,
    idx INTEGER NOT NULL,
    original_text TEXT NOT NULL,
    remark TEXT DEFAULT '',
    gst_reference TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    report_note TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL,
    paragraph_id INTEGER,
    action TEXT NOT NULL,
    detail TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_paragraphs_doc ON paragraphs(document_id);
CREATE INDEX IF NOT EXISTS idx_audit_doc ON audit_events(document_id);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)


def _migrate(conn) -> None:
    """Add columns to pre-existing DBs (simple additive migrations)."""
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(paragraphs)")}
    if "report_note" not in cols:
        conn.execute("ALTER TABLE paragraphs ADD COLUMN report_note TEXT DEFAULT ''")

    gst_cols = {r["name"] for r in conn.execute("PRAGMA table_info(gst_sections)")}
    if "summary" not in gst_cols:
        conn.execute("ALTER TABLE gst_sections ADD COLUMN summary TEXT DEFAULT ''")


@contextmanager
def get_conn():
    conn = sqlite3.connect(settings.db_path, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def log_event(conn, document_id: int, action: str, paragraph_id=None, detail: str = ""):
    conn.execute(
        "INSERT INTO audit_events (document_id, paragraph_id, action, detail, created_at)"
        " VALUES (?, ?, ?, ?, ?)",
        (document_id, paragraph_id, action, detail, now()),
    )
