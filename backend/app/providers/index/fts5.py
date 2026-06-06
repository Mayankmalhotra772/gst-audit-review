"""SQLite FTS5 lexical index (BM25) — replaces the in-RAM rank_bm25.

External-content FTS5 over gst_sections; on-disk, scales to millions of rows,
and excels at the exact statutory references legal text depends on (DESIGN.md §4).
"""
from __future__ import annotations

import re

from ...db import get_conn


def _fts_query(text: str) -> str:
    """Turn free text into a safe FTS5 OR-query.

    FTS5 treats many characters as operators; legal refs like "16(2)(b)" would
    raise a syntax error. We extract bare tokens and OR them so any overlap hits.
    """
    tokens = re.findall(r"[A-Za-z0-9]+", text.lower())
    tokens = [t for t in tokens if len(t) > 1 or t.isdigit()]
    if not tokens:
        return ""
    # Quote each token (defuses FTS keywords like "or"/"near") and OR-join.
    return " OR ".join(f'"{t}"' for t in tokens)


class Fts5Index:
    """Lexical search returning (chunk_id, score) ranked best-first."""

    def search(self, query: str, limit: int) -> list[tuple[int, float]]:
        match = _fts_query(query)
        if not match:
            return []
        with get_conn() as conn:
            try:
                rows = conn.execute(
                    "SELECT rowid, bm25(gst_fts) AS score FROM gst_fts"
                    " WHERE gst_fts MATCH ? ORDER BY score LIMIT ?",
                    (match, limit),
                ).fetchall()
            except Exception as exc:
                print(f"[fts5] search failed: {exc}")
                return []
        # bm25() is more-negative = better; flip sign so higher = better.
        return [(int(r["rowid"]), -float(r["score"])) for r in rows]
