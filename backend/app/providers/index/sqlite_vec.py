"""sqlite-vec ANN index — semantic leg of hybrid retrieval (DESIGN.md §4).

Vectors live in the same app.db as gst_sections + FTS5, keyed by gst_sections.id,
so a single SQLite transaction keeps all three in sync (no cross-store drift).
"""
from __future__ import annotations

from ...db import get_conn


class SqliteVecIndex:
    """Vector search returning (chunk_id, distance) ranked nearest-first."""

    def search(self, query_vec: list[float], limit: int) -> list[tuple[int, float]]:
        if not query_vec:
            return []
        import sqlite_vec
        packed = sqlite_vec.serialize_float32(query_vec)
        with get_conn() as conn:
            try:
                rows = conn.execute(
                    "SELECT rowid, distance FROM gst_vec"
                    " WHERE embedding MATCH ? AND k = ? ORDER BY distance",
                    (packed, limit),
                ).fetchall()
            except Exception as exc:
                print(f"[sqlite_vec] search failed: {exc}")
                return []
        return [(int(r["rowid"]), float(r["distance"])) for r in rows]
