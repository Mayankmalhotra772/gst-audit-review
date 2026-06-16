import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS gst_sections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    node_id TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    title TEXT NOT NULL,
    parent_node_id TEXT,
    level TEXT NOT NULL,
    page_num INTEGER DEFAULT 0,
    text TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    doc_type TEXT NOT NULL DEFAULT 'act',
    scope TEXT NOT NULL DEFAULT 'global',
    summary TEXT DEFAULT '',
    expansion_text TEXT DEFAULT '',
    effective_from TEXT,
    effective_to TEXT,
    superseded_by INTEGER,
    notification_ref TEXT DEFAULT '',
    UNIQUE(node_id, version)
);

CREATE INDEX IF NOT EXISTS idx_gst_sections_level ON gst_sections(level);

-- Registry of ingested law/reference files for incremental ingest (DESIGN.md §6).
CREATE TABLE IF NOT EXISTS law_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    doc_type TEXT NOT NULL DEFAULT 'instruction',
    effective_from TEXT,
    generation INTEGER NOT NULL DEFAULT 1,
    sections INTEGER DEFAULT 0,
    ingested_at TEXT NOT NULL,
    UNIQUE(filename, sha256)
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    original_name TEXT NOT NULL,
    stored_name TEXT NOT NULL,
    extraction_method TEXT,
    page_count INTEGER DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'processing',
    export_path TEXT,
    tax_period_start TEXT,
    tax_period_end TEXT,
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
        _init_indexes(conn)
        # T2 citation graph (citation_edges, judgment_meta) — DDL lives with
        # its logic in rag.citations; safe additive CREATE IF NOT EXISTS.
        from .rag.citations import ensure_schema
        ensure_schema(conn)
        # Effective-date index — created after migration so the column exists
        # on both fresh and upgraded databases.
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_gst_node_eff"
            " ON gst_sections(node_id, effective_from, effective_to)"
        )


def _init_indexes(conn) -> None:
    """Create the hybrid-retrieval virtual tables (DESIGN.md §4):
    - gst_fts: FTS5 external-content index over gst_sections (lexical/BM25).
    - gst_vec: sqlite-vec ANN index keyed by gst_sections.id (semantic).
    Both are additive and safe to create on every startup.
    """
    conn.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS gst_fts USING fts5("
        " title, summary, text, expansion_text,"
        " content='gst_sections', content_rowid='id'"
        ")"
    )
    _migrate_fts_expansion(conn)
    # vec0 dimension is fixed at creation; must match settings.embed_dim.
    conn.execute(
        f"CREATE VIRTUAL TABLE IF NOT EXISTS gst_vec USING vec0("
        f" embedding float[{settings.embed_dim}]"
        f")"
    )
    # Multi-vector map: a section gets one primary vector (gst_vec.rowid =
    # section id, preserved for incremental/orphan logic) plus body-window child
    # vectors at offset rowids (>= CHILD_VEC_BASE). This table maps those child
    # rowids back to their parent section id; primary rowids self-map implicitly.
    conn.execute(
        "CREATE TABLE IF NOT EXISTS gst_vec_map ("
        " vec_rowid INTEGER PRIMARY KEY, section_id INTEGER NOT NULL)"
    )


def _migrate_fts_expansion(conn) -> None:
    """T5d: add the expansion_text column to an existing gst_fts and rebuild.

    FTS5 columns can't be ALTERed, so an older index (title, summary, text) is
    dropped and recreated with expansion_text, then rebuilt from gst_sections
    (external content). Rebuild is O(corpus) but cheap at this scale and makes
    the doc2query phrasings searchable in the lexical leg. No-op once migrated.
    """
    try:
        fts_cols = {r["name"] for r in conn.execute("PRAGMA table_info(gst_fts)")}
    except Exception:
        return
    if not fts_cols or "expansion_text" in fts_cols:
        return
    conn.execute("DROP TABLE IF EXISTS gst_fts")
    conn.execute(
        "CREATE VIRTUAL TABLE gst_fts USING fts5("
        " title, summary, text, expansion_text,"
        " content='gst_sections', content_rowid='id')"
    )
    conn.execute("INSERT INTO gst_fts(gst_fts) VALUES('rebuild')")


# GST came into force 1 July 2017 — the earliest possible effective date.
GST_START = "2017-07-01"


def _migrate(conn) -> None:
    """Additive column migrations + the P2 versioning rebuild (DESIGN.md §5)."""
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(paragraphs)")}
    if "report_note" not in cols:
        conn.execute("ALTER TABLE paragraphs ADD COLUMN report_note TEXT DEFAULT ''")

    gst_cols = {r["name"] for r in conn.execute("PRAGMA table_info(gst_sections)")}
    if gst_cols and "summary" not in gst_cols:
        conn.execute("ALTER TABLE gst_sections ADD COLUMN summary TEXT DEFAULT ''")
        gst_cols.add("summary")

    # T5: doc2query expansion phrasings, appended to the CE input (F0.2) and
    # later to the FTS/embed legs. Additive, defaults empty (no-op until loaded).
    if gst_cols and "expansion_text" not in gst_cols:
        conn.execute("ALTER TABLE gst_sections ADD COLUMN expansion_text TEXT DEFAULT ''")
        gst_cols.add("expansion_text")

    # P2: rebuild gst_sections to the versioned schema (can't ALTER a UNIQUE
    # constraint in SQLite). Existing rows become version 1, in force since
    # GST_START — no data loss, ids preserved so sqlite-vec stays valid.
    if gst_cols and "version" not in gst_cols:
        _migrate_gst_versioned(conn)
        gst_cols.add("version")

    # P3: doc_type classifies each chunk's authority (act/rule = canonical law,
    # instruction/circular/guideline = guidance). Classify existing rows by source.
    if gst_cols and "doc_type" not in gst_cols:
        conn.execute("ALTER TABLE gst_sections ADD COLUMN doc_type TEXT NOT NULL DEFAULT 'act'")
        conn.execute(
            "UPDATE gst_sections SET doc_type='instruction' WHERE source NOT LIKE 'GST-Acts%'"
        )
        gst_cols.add("doc_type")

    # P4: scope isolates per-case context chunks ('doc:{id}') from the shared
    # 'global' law corpus (DESIGN.md §7).
    if gst_cols and "scope" not in gst_cols:
        conn.execute("ALTER TABLE gst_sections ADD COLUMN scope TEXT NOT NULL DEFAULT 'global'")

    doc_cols = {r["name"] for r in conn.execute("PRAGMA table_info(documents)")}
    if doc_cols and "tax_period_start" not in doc_cols:
        conn.execute("ALTER TABLE documents ADD COLUMN tax_period_start TEXT")
        conn.execute("ALTER TABLE documents ADD COLUMN tax_period_end TEXT")


def _migrate_gst_versioned(conn) -> None:
    print("[db] migrating gst_sections → versioned schema (preserving rows + ids)...")
    # Drop the FTS index first so its external-content link to gst_sections isn't
    # dangling during the table swap; it's rebuilt from the new table below.
    conn.execute("DROP TABLE IF EXISTS gst_fts")
    conn.executescript(
        """
        CREATE TABLE gst_sections_new (
            id INTEGER PRIMARY KEY,
            node_id TEXT NOT NULL,
            version INTEGER NOT NULL DEFAULT 1,
            title TEXT NOT NULL,
            parent_node_id TEXT,
            level TEXT NOT NULL,
            page_num INTEGER DEFAULT 0,
            text TEXT NOT NULL,
            source TEXT NOT NULL DEFAULT '',
            summary TEXT DEFAULT '',
            effective_from TEXT,
            effective_to TEXT,
            superseded_by INTEGER,
            notification_ref TEXT DEFAULT '',
            UNIQUE(node_id, version)
        );
        INSERT INTO gst_sections_new
            (id, node_id, version, title, parent_node_id, level, page_num,
             text, source, summary, effective_from, effective_to)
        SELECT id, node_id, 1, title, parent_node_id, level, page_num,
               text, source, COALESCE(summary, ''), '%s', NULL
        FROM gst_sections;
        DROP TABLE gst_sections;
        ALTER TABLE gst_sections_new RENAME TO gst_sections;
        CREATE INDEX IF NOT EXISTS idx_gst_sections_level ON gst_sections(level);
        CREATE INDEX IF NOT EXISTS idx_gst_node_eff
            ON gst_sections(node_id, effective_from, effective_to);
        """ % GST_START
    )
    # Recreate + repopulate the FTS index from the migrated table.
    conn.execute(
        "CREATE VIRTUAL TABLE gst_fts USING fts5("
        " title, summary, text, content='gst_sections', content_rowid='id')"
    )
    conn.execute("INSERT INTO gst_fts(gst_fts) VALUES('rebuild')")
    n = conn.execute("SELECT COUNT(*) FROM gst_sections").fetchone()[0]
    print(f"[db] versioning migration done — {n} sections preserved as version 1.")


def _load_sqlite_vec(conn) -> None:
    """Load the sqlite-vec extension so vec0 virtual tables work on this conn.
    Degrades gracefully: if unavailable, vector search is skipped and retrieval
    falls back to lexical-only (DESIGN.md §2)."""
    try:
        import sqlite_vec
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        conn.enable_load_extension(False)
    except Exception as exc:  # extension missing / load disabled
        print(f"[db] sqlite-vec not loaded ({exc}) — vector search disabled")


@contextmanager
def get_conn():
    conn = sqlite3.connect(settings.db_path, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    _load_sqlite_vec(conn)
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
