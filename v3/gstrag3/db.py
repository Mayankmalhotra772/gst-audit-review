"""V3 SQLite store — nodes (hierarchy) / versions (time) / chunks (retrieval).
See v3/plan.md §2 for the model rationale."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
  id INTEGER PRIMARY KEY, filename TEXT NOT NULL, path TEXT NOT NULL,
  corpus TEXT NOT NULL, sha256 TEXT NOT NULL, doc_type TEXT NOT NULL,
  label TEXT DEFAULT '', edition TEXT DEFAULT '',
  generation INTEGER NOT NULL DEFAULT 1, pages INTEGER DEFAULT 0,
  ingested_at TEXT, UNIQUE(filename, generation));

CREATE TABLE IF NOT EXISTS nodes (
  id INTEGER PRIMARY KEY,
  node_id TEXT NOT NULL UNIQUE,
  parent_id INTEGER REFERENCES nodes(id),
  kind TEXT NOT NULL,
  act TEXT NOT NULL DEFAULT '',
  num TEXT DEFAULT '',
  label TEXT DEFAULT '',
  heading TEXT DEFAULT '',
  seq INTEGER DEFAULT 0,
  source_id INTEGER REFERENCES sources(id),
  char_start INTEGER, char_end INTEGER,
  page_start INTEGER, page_end INTEGER);
CREATE INDEX IF NOT EXISTS idx_nodes_parent ON nodes(parent_id);
CREATE INDEX IF NOT EXISTS idx_nodes_act ON nodes(act, kind, num);

CREATE TABLE IF NOT EXISTS amendments (
  id INTEGER PRIMARY KEY,
  node_id INTEGER NOT NULL REFERENCES nodes(id),
  target_label TEXT DEFAULT '',
  amend_type TEXT NOT NULL,
  instrument TEXT DEFAULT '',
  instrument_date TEXT DEFAULT '',
  effective_from TEXT DEFAULT '',
  prev_text TEXT DEFAULT '',
  description TEXT DEFAULT '',
  footnote_marker TEXT DEFAULT '',
  instrument_chunk_id INTEGER,   -- normalized link → the notification's own head chunk (single authoritative copy; resolved after guidance ingest)
  version_from INTEGER DEFAULT 0, version_to INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_amend_node ON amendments(node_id, effective_from);

CREATE TABLE IF NOT EXISTS versions (
  id INTEGER PRIMARY KEY,
  node_id INTEGER NOT NULL REFERENCES nodes(id),
  version INTEGER NOT NULL,
  effective_from TEXT NOT NULL,
  effective_to TEXT,
  text TEXT NOT NULL,
  reconstruction TEXT NOT NULL DEFAULT 'exact',
  title_note TEXT DEFAULT '',
  UNIQUE(node_id, version));
CREATE INDEX IF NOT EXISTS idx_versions_node ON versions(node_id, effective_from);

CREATE TABLE IF NOT EXISTS chunks (
  id INTEGER PRIMARY KEY,
  node_id INTEGER REFERENCES nodes(id),
  version_id INTEGER REFERENCES versions(id),
  parent_chunk_id INTEGER REFERENCES chunks(id),
  role TEXT NOT NULL,
  title TEXT NOT NULL,
  path TEXT DEFAULT '',
  text TEXT NOT NULL,
  doc_type TEXT NOT NULL, scope TEXT DEFAULT 'global',
  act TEXT DEFAULT '', provision_type TEXT DEFAULT '', provision_num TEXT DEFAULT '',
  edition TEXT DEFAULT '', instrument_type TEXT DEFAULT '', instrument_no TEXT DEFAULT '',
  notif_subtype TEXT DEFAULT '', issued_date TEXT DEFAULT '', year INTEGER DEFAULT 0,
  court_level TEXT DEFAULT '', court_place TEXT DEFAULT '', tax_family TEXT DEFAULT '',
  effective_from TEXT, effective_to TEXT,
  page_start INTEGER DEFAULT 0, page_end INTEGER DEFAULT 0,
  notification_ref TEXT DEFAULT '',
  summary TEXT DEFAULT '', keywords TEXT DEFAULT '', questions TEXT DEFAULT '',
  resolved_refs TEXT DEFAULT '', aliases TEXT DEFAULT '',
  enriched_at TEXT, excluded INTEGER DEFAULT 0,
  source_id INTEGER REFERENCES sources(id));
CREATE INDEX IF NOT EXISTS idx_chunks_node ON chunks(node_id);
CREATE INDEX IF NOT EXISTS idx_chunks_source ON chunks(source_id);
CREATE INDEX IF NOT EXISTS idx_nodes_source ON nodes(source_id);
CREATE INDEX IF NOT EXISTS idx_chunks_pchunk ON chunks(parent_chunk_id);
CREATE INDEX IF NOT EXISTS idx_chunks_act ON chunks(act, provision_type, provision_num);
CREATE INDEX IF NOT EXISTS idx_chunks_doctype ON chunks(doc_type);
CREATE INDEX IF NOT EXISTS idx_chunks_ntfref ON chunks(notification_ref);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
  title, path, summary, keywords, questions, resolved_refs, aliases, text,
  content='chunks', content_rowid='id');

CREATE TABLE IF NOT EXISTS citation_edges (
  id INTEGER PRIMARY KEY,
  src_node_id TEXT NOT NULL, src_doc_type TEXT NOT NULL,
  edge_type TEXT NOT NULL, target_key TEXT NOT NULL,
  target_node_id TEXT, weight REAL DEFAULT 1.0, span TEXT,
  UNIQUE(src_node_id, edge_type, target_key));
CREATE INDEX IF NOT EXISTS idx_v3edges_tkey ON citation_edges(target_key);

CREATE TABLE IF NOT EXISTS judgment_meta (
  node_id TEXT PRIMARY KEY, neutral_citation TEXT NOT NULL,
  court TEXT, court_level INTEGER DEFAULT 2, bench_state TEXT,
  decision_date TEXT, outcome TEXT, in_degree INTEGER DEFAULT 0);

CREATE TABLE IF NOT EXISTS query_log (
  id INTEGER PRIMARY KEY, ts TEXT, query TEXT, plan TEXT, hit_ids TEXT);
"""

_FTS_COLS = "title, path, summary, keywords, questions, resolved_refs, aliases, text"


@contextmanager
def get_conn():
    conn = sqlite3.connect(settings.db_path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        conn.execute("PRAGMA journal_mode=WAL")
    except Exception:
        pass
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        have = {r[1] for r in conn.execute("PRAGMA table_info(amendments)")}
        if "instrument_chunk_id" not in have:
            conn.execute("ALTER TABLE amendments ADD COLUMN instrument_chunk_id INTEGER")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fts_add_rows(conn, ids: list[int]) -> None:
    if not ids:
        return
    ph = ",".join("?" for _ in ids)
    conn.execute(
        f"INSERT INTO chunks_fts(rowid, {_FTS_COLS})"
        f" SELECT id, {_FTS_COLS} FROM chunks WHERE id IN ({ph})", ids)


def fts_delete_rows(conn, rows) -> None:
    for r in rows:
        conn.execute(
            f"INSERT INTO chunks_fts(chunks_fts, rowid, {_FTS_COLS})"
            " VALUES('delete', ?,?,?,?,?,?,?,?,?)",
            (r["id"], r["title"], r["path"], r["summary"], r["keywords"],
             r["questions"], r["resolved_refs"], r["aliases"], r["text"]))


def get_chunks_by_ids(ids: list[int]) -> dict[int, dict]:
    if not ids:
        return {}
    ph = ",".join("?" for _ in ids)
    with get_conn() as conn:
        rows = conn.execute(f"SELECT * FROM chunks WHERE id IN ({ph})", ids).fetchall()
    return {r["id"]: dict(r) for r in rows}


def get_chunk_types(ids: list[int]) -> dict[int, dict]:
    if not ids:
        return {}
    ph = ",".join("?" for _ in ids)
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT id, doc_type, excluded, scope, role, parent_chunk_id"
            f" FROM chunks WHERE id IN ({ph})", ids).fetchall()
    return {r["id"]: dict(r) for r in rows}


def children_of(conn, parent_chunk_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT * FROM chunks WHERE parent_chunk_id=? ORDER BY id",
        (parent_chunk_id,))]


def version_for(conn, node_pk: int, as_of: str) -> dict | None:
    r = conn.execute(
        "SELECT * FROM versions WHERE node_id=? AND effective_from<=?"
        " AND (effective_to IS NULL OR effective_to>=?)"
        " ORDER BY version DESC LIMIT 1", (node_pk, as_of, as_of)).fetchone()
    return dict(r) if r else None


def timeline_for(conn, node_pk: int) -> list[dict]:
    """Timeline events with the linked notification's title (normalized:
    the notification text itself lives once in its own chunks — retrieval
    pulls it via instrument_chunk_id only when the query needs it)."""
    return [dict(r) for r in conn.execute(
        "SELECT a.*, c.title AS instrument_title FROM amendments a"
        " LEFT JOIN chunks c ON c.id = a.instrument_chunk_id"
        " WHERE a.node_id=? ORDER BY"
        " COALESCE(NULLIF(a.effective_from,''), a.instrument_date)", (node_pk,))]
