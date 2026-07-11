"""V2 SQLite store — one transactional DB (app_v2.db) for sources, chunks,
citation graph, judgment metadata and the FTS5 lexical index.

Key V2 schema upgrades over V1:
- chunks carry char offsets AND page spans (page_start/page_end) so the GST
  Reference viewer can open the original PDF at the right page.
- enrichment fields (summary, keywords, questions) are first-class columns.
- exclusions are a flag column (excluded), not a rowid JSON file (V1 lesson #2).
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
    id             INTEGER PRIMARY KEY,
    filename       TEXT NOT NULL,
    path           TEXT NOT NULL,
    corpus         TEXT NOT NULL,           -- statute_pdf | guidance_pdf | guidance_html | judgment_html | context
    sha256         TEXT NOT NULL,
    doc_type       TEXT NOT NULL,           -- act|rule|schedule|circular|notification|instruction|guideline|letter|faq|judgment|case_context|non_gst|duplicate
    label          TEXT DEFAULT '',         -- human citation label ("Circular No. 224/18/2024-GST")
    effective_from TEXT,
    generation     INTEGER NOT NULL DEFAULT 1,
    pages          INTEGER DEFAULT 0,
    chunks         INTEGER DEFAULT 0,
    ingested_at    TEXT,
    UNIQUE(filename, generation)
);

CREATE TABLE IF NOT EXISTS chunks (
    id             INTEGER PRIMARY KEY,
    node_id        TEXT NOT NULL,
    version        INTEGER NOT NULL DEFAULT 1,
    source_id      INTEGER NOT NULL REFERENCES sources(id),
    parent_node_id TEXT,
    seq            INTEGER DEFAULT 0,       -- order within source
    level          TEXT DEFAULT 'document', -- chapter|section|rule|schedule|document
    title          TEXT NOT NULL,
    text           TEXT NOT NULL,
    char_start     INTEGER DEFAULT 0,
    char_end       INTEGER DEFAULT 0,
    page_start     INTEGER DEFAULT 0,       -- 0 = unknown (HTML sources: located at view time)
    page_end       INTEGER DEFAULT 0,
    doc_type       TEXT NOT NULL,
    scope          TEXT NOT NULL DEFAULT 'global',
    effective_from TEXT,
    effective_to   TEXT,
    notification_ref TEXT DEFAULT '',       -- judgment neutral citation / instrument ref
    summary        TEXT DEFAULT '',         -- LLM enrichment: prose summary
    keywords       TEXT DEFAULT '',         -- LLM enrichment: search terms (comma-sep)
    questions      TEXT DEFAULT '',         -- LLM enrichment: hypothetical questions (newline-sep)
    enriched_at    TEXT,
    excluded       INTEGER NOT NULL DEFAULT 0,
    -- ---- 2026-07-10 metadata schema (corpus survey; regex-owned) ----
    act            TEXT DEFAULT '',         -- cgst_act|cgst_rules|igst_act|igst_rules|utgst_act|compensation_act
    provision_type TEXT DEFAULT '',         -- section|rule|schedule|chapter
    provision_num  TEXT DEFAULT '',         -- '17', '36', '74A' (act-scoped)
    edition        TEXT DEFAULT '',         -- statute edition tag ('2025-04-11' | '2022'); non-current excluded by default
    instrument_type TEXT DEFAULT '',        -- circular|notification|instruction|order|letter|office_memorandum|press_release|faq|advisory|trade_notice|corrigendum|guideline
    instrument_no  TEXT DEFAULT '',         -- '57/31/2018-GST', '13/2020' (normalized)
    notif_subtype  TEXT DEFAULT '',         -- central_tax|central_tax_rate|integrated_tax|integrated_tax_rate|ut_tax|ut_tax_rate|comp_cess|comp_cess_rate
    issued_date    TEXT DEFAULT '',         -- ISO date of instrument
    year           INTEGER DEFAULT 0,       -- instrument/judgment year
    court_level    TEXT DEFAULT '',         -- SC|HC|GSTAT|CESTAT|AAAR|AAR|NAA
    court_place    TEXT DEFAULT '',         -- 'Madras', 'AAR - GUJARAT', ...
    tax_family     TEXT DEFAULT '',         -- gst|gst_composite|legacy (judgments)
    UNIQUE(node_id, version)
);
CREATE INDEX IF NOT EXISTS idx_chunks_source   ON chunks(source_id);
CREATE INDEX IF NOT EXISTS idx_chunks_doctype  ON chunks(doc_type);
CREATE INDEX IF NOT EXISTS idx_chunks_scope    ON chunks(scope);
CREATE INDEX IF NOT EXISTS idx_chunks_ntfref   ON chunks(notification_ref);
CREATE INDEX IF NOT EXISTS idx_chunks_parent   ON chunks(parent_node_id);
CREATE INDEX IF NOT EXISTS idx_chunks_act      ON chunks(act, provision_type, provision_num);
CREATE INDEX IF NOT EXISTS idx_chunks_instr    ON chunks(instrument_type, year);
CREATE INDEX IF NOT EXISTS idx_chunks_court    ON chunks(court_level);
CREATE INDEX IF NOT EXISTS idx_chunks_family   ON chunks(tax_family);

CREATE TABLE IF NOT EXISTS citation_edges (
    id             INTEGER PRIMARY KEY,
    src_node_id    TEXT NOT NULL,
    src_doc_type   TEXT NOT NULL,
    edge_type      TEXT NOT NULL,
    target_key     TEXT NOT NULL,
    target_node_id TEXT,
    weight         REAL DEFAULT 1.0,
    span           TEXT,
    UNIQUE(src_node_id, edge_type, target_key)
);
CREATE INDEX IF NOT EXISTS idx_v2edges_src  ON citation_edges(src_node_id);
CREATE INDEX IF NOT EXISTS idx_v2edges_tkey ON citation_edges(target_key);
CREATE INDEX IF NOT EXISTS idx_v2edges_tnid ON citation_edges(target_node_id);

CREATE TABLE IF NOT EXISTS judgment_meta (
    node_id          TEXT PRIMARY KEY,
    neutral_citation TEXT NOT NULL,
    court            TEXT,
    court_level      INTEGER DEFAULT 2,
    bench_state      TEXT,
    decision_date    TEXT,
    outcome          TEXT,
    in_degree        INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_v2jmeta_cite ON judgment_meta(neutral_citation);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    title, summary, keywords, questions, text,
    content='chunks', content_rowid='id'
);
"""


@contextmanager
def get_conn():
    conn = sqlite3.connect(settings.db_path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        conn.execute("PRAGMA journal_mode=WAL")   # concurrent readers
    except Exception:
        pass                                      # non-WAL filesystems still work
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# 2026-07-10 metadata columns — ALTERed in for DBs created before the survey
# schema (CREATE TABLE IF NOT EXISTS never alters). Idempotent.
_META_COLUMNS: list[tuple[str, str]] = [
    ("act", "TEXT DEFAULT ''"),
    ("provision_type", "TEXT DEFAULT ''"),
    ("provision_num", "TEXT DEFAULT ''"),
    ("edition", "TEXT DEFAULT ''"),
    ("instrument_type", "TEXT DEFAULT ''"),
    ("instrument_no", "TEXT DEFAULT ''"),
    ("notif_subtype", "TEXT DEFAULT ''"),
    ("issued_date", "TEXT DEFAULT ''"),
    ("year", "INTEGER DEFAULT 0"),
    ("court_level", "TEXT DEFAULT ''"),
    ("court_place", "TEXT DEFAULT ''"),
    ("tax_family", "TEXT DEFAULT ''"),
]


def _migrate_meta_columns(conn: sqlite3.Connection) -> None:
    have = {r[1] for r in conn.execute("PRAGMA table_info(chunks)")}
    for col, decl in _META_COLUMNS:
        if col not in have:
            conn.execute(f"ALTER TABLE chunks ADD COLUMN {col} {decl}")


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        _migrate_meta_columns(conn)
        # Automatic Table of Contents Chunk Exclusion.
        # TIGHTENED 2026-07-06: the old predicate ran on EVERY startup and
        # excluded any chunk whose TEXT merely contained 'ARRANGEMENT OF
        # SECTIONS' anywhere, plus every bare-law chunk with page_end<=15 —
        # including page_end=0/NULL parser fallbacks. It silently nuked the
        # three titled 'section 74A' chunks (74A popups showed text-mention
        # noise instead). Now: only header-area matches, only untitled-or-
        # non-statute chunks, and only real page numbers.
        conn.execute("""
            UPDATE chunks SET excluded = 1
            WHERE (
                  (page_end BETWEEN 1 AND 15 AND source_id IN
                     (SELECT id FROM sources WHERE filename LIKE '%Bare-Law%'))
               OR substr(text, 1, 300) LIKE '%ARRANGEMENT OF SECTIONS%'
               OR substr(text, 1, 300) LIKE '%Table of Contents%'
            )
            AND LOWER(COALESCE(title,'')) NOT LIKE 'section %'
            AND LOWER(COALESCE(title,'')) NOT LIKE 'rule %'
            AND LOWER(COALESCE(title,'')) NOT LIKE 'schedule%'
        """)
        # Repair rows the old predicate wrongly excluded (idempotent): titled
        # statute chunks outside the genuine TOC page range come back.
        # 2026-07-10: edition-tagged rows are MANAGED BY INGEST (old editions
        # are deliberately excluded) — the repair must not resurrect them.
        conn.execute("""
            UPDATE chunks SET excluded = 0
            WHERE excluded = 1
              AND COALESCE(edition,'') = ''
              AND (LOWER(COALESCE(title,'')) LIKE 'section %'
                   OR LOWER(COALESCE(title,'')) LIKE 'rule %'
                   OR LOWER(COALESCE(title,'')) LIKE 'schedule%')
              AND NOT (page_end BETWEEN 1 AND 15 AND source_id IN
                     (SELECT id FROM sources WHERE filename LIKE '%Bare-Law%'))
        """)
        # Declarative re-assert: non-current statute editions stay excluded.
        from .config import settings as _s
        cur = _s.current_statute_edition
        conn.execute(
            "UPDATE chunks SET excluded=1 WHERE COALESCE(edition,'') != ''"
            " AND edition != ? AND edition != ? AND excluded = 0",
            (cur, cur[:4]))



def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def rebuild_fts() -> None:
    with get_conn() as conn:
        conn.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('rebuild')")


def fts_add_rows(conn: sqlite3.Connection, ids: list[int]) -> None:
    """Incremental FTS insert for freshly-added chunk rows (V1 lesson #11:
    never full-rebuild for a per-case context upload)."""
    if not ids:
        return
    ph = ",".join("?" for _ in ids)
    conn.execute(
        f"INSERT INTO chunks_fts(rowid, title, summary, keywords, questions, text)"
        f" SELECT id, title, summary, keywords, questions, text FROM chunks"
        f" WHERE id IN ({ph})", ids)


def fts_delete_rows(conn: sqlite3.Connection, rows: list[sqlite3.Row]) -> None:
    """Incremental FTS delete — external-content FTS5 needs the old values."""
    for r in rows:
        conn.execute(
            "INSERT INTO chunks_fts(chunks_fts, rowid, title, summary, keywords,"
            " questions, text) VALUES('delete', ?, ?, ?, ?, ?, ?)",
            (r["id"], r["title"], r["summary"], r["keywords"], r["questions"], r["text"]))


def get_chunks_by_ids(ids: list[int]) -> dict[int, dict]:
    if not ids:
        return {}
    ph = ",".join("?" for _ in ids)
    with get_conn() as conn:
        rows = conn.execute(f"SELECT * FROM chunks WHERE id IN ({ph})", ids).fetchall()
    return {r["id"]: dict(r) for r in rows}


def get_chunk_types(ids: list[int]) -> dict[int, str]:
    """Lightweight doc_type lookup for the wide fused prefix (V1 lesson #10:
    never SELECT * on 400 full rows just to partition by doc_type)."""
    if not ids:
        return {}
    ph = ",".join("?" for _ in ids)
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT id, doc_type, excluded, scope FROM chunks WHERE id IN ({ph})", ids
        ).fetchall()
    return {r["id"]: dict(r) for r in rows}


def get_chunks_by_node_ids(node_ids: list[str]) -> dict[str, dict]:
    if not node_ids:
        return {}
    ph = ",".join("?" for _ in node_ids)
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM chunks WHERE node_id IN ({ph})", list(node_ids)).fetchall()
    out: dict[str, dict] = {}
    for r in rows:
        out.setdefault(r["node_id"], dict(r))
    return out


def chunk_count() -> int:
    try:
        with get_conn() as conn:
            return conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    except Exception:
        return 0
