"""SQLite-backed GST section store (replaces ChromaDB — no vectors, no embeddings)."""
from __future__ import annotations

from ..db import get_conn


def upsert_sections(sections: list[dict]) -> None:
    """Insert or replace sections. Each dict must have:
    node_id, title, parent_node_id, level, page_num, text, source.
    Optional: summary."""
    for s in sections:
        s.setdefault("summary", "")
    with get_conn() as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO gst_sections"
            " (node_id, title, parent_node_id, level, page_num, text, source, summary)"
            " VALUES (:node_id, :title, :parent_node_id, :level, :page_num, :text, :source, :summary)",
            sections,
        )


def update_summary(node_id: str, summary: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE gst_sections SET summary=? WHERE node_id=?",
            (summary, node_id),
        )


def get_all_sections() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM gst_sections ORDER BY id").fetchall()
        return [dict(r) for r in rows]


def section_count() -> int:
    try:
        with get_conn() as conn:
            return conn.execute("SELECT COUNT(*) FROM gst_sections").fetchone()[0]
    except Exception:
        return 0


def reset_sections() -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM gst_sections")


def get_by_reference(reference: str, limit: int = 3) -> list[dict]:
    """Find sections matching a reference label.

    Tries progressively looser matches:
    1. Exact title match: "Rule 138(9)"
    2. Base title match (strip sub-section): "Rule 138"
    3. Full-text body search: text contains "Rule 88D" (amended sub-rules)
    """
    import re as _re
    ref = reference.strip()

    # Derive base reference: strip sub-section suffix like (9), (2)(b), "of section X", etc.
    # "Rule 138(9)"      → "Rule 138"
    # "Section 16(2)(b)" → "Section 16"
    # "section 16 of CGST Act" → "Section 16"
    base = _re.sub(r"\([^)]*\).*$", "", ref).strip()      # strip "(9)" and anything after
    base = _re.sub(r"\s+of\s+.*", "", base, flags=_re.I)  # strip "of CGST Act" etc.

    def _title_match(conn, term: str, lim: int):
        """Case-insensitive title match with word boundary after the term number.
        'Section 16' matches 'Section 16.' and 'Section 16 ...' but NOT 'Section 160'.
        """
        rows = conn.execute(
            "SELECT * FROM gst_sections"
            " WHERE LOWER(title) = LOWER(?)"
            " OR LOWER(title) LIKE LOWER(?)"
            " OR LOWER(title) LIKE LOWER(?)"
            " ORDER BY length(title) LIMIT ?",
            (term, f"{term} %", f"{term}.%", lim),
        ).fetchall()
        return rows

    with get_conn() as conn:
        # 1. Exact title match with word boundary.
        rows = _title_match(conn, ref, limit)

        # 2. Base match (e.g. "Rule 138" from "Rule 138(9)").
        if not rows and base and base != ref:
            rows = _title_match(conn, base, limit)

        # 3. Full-text body search (amended sub-rules like Rule 88D inside Rule 88).
        if not rows:
            rows = conn.execute(
                "SELECT * FROM gst_sections WHERE text LIKE ? LIMIT ?",
                (f"%{ref}%", limit),
            ).fetchall()

    return [{"text": r["text"], "reference": r["title"], "source": r["source"]} for r in rows]
