"""sqlite-vec ANN index — semantic leg of hybrid retrieval (DESIGN.md §4).

Vectors live in the same app.db as gst_sections + FTS5, keyed by gst_sections.id,
so a single SQLite transaction keeps all three in sync (no cross-store drift).
"""
from __future__ import annotations

from ...db import get_conn


class SqliteVecIndex:
    """Vector search returning (chunk_id, distance) ranked nearest-first."""

    def search(self, query_vec: list[float], limit: int,
               judgments: bool | None = None) -> list[tuple[int, float]]:
        if not query_vec:
            return []
        import sqlite_vec
        packed = sqlite_vec.serialize_float32(query_vec)
        # Multi-vector: a section can match via its primary OR a body-window child
        # vector, so pull a wider raw pool then collapse to the nearest hit per
        # section. A child rowid resolves to its parent via gst_vec_map; a primary
        # rowid (= section id) self-maps.
        with get_conn() as conn:
            try:
                rows = conn.execute(
                    "SELECT rowid, distance FROM gst_vec"
                    " WHERE embedding MATCH ? AND k = ? ORDER BY distance",
                    (packed, limit * 4),
                ).fetchall()
            except Exception as exc:
                print(f"[sqlite_vec] search failed: {exc}")
                return []
            child_map = dict(conn.execute("SELECT vec_rowid, section_id FROM gst_vec_map").fetchall())
        best: dict[int, float] = {}
        for r in rows:
            sid = child_map.get(int(r["rowid"]), int(r["rowid"]))
            d = float(r["distance"])
            if sid not in best or d < best[sid]:
                best[sid] = d
        # T8.5 typed dense: keep statute / judgment lanes separate (parity with
        # QdrantIndex). Demo-scale only; a doc_type lookup over the small pool.
        if judgments is not None and best:
            with get_conn() as conn:
                ph = ",".join("?" for _ in best)
                dts = dict(conn.execute(
                    f"SELECT id, doc_type FROM gst_sections WHERE id IN ({ph})",
                    list(best)).fetchall())
            want = "judgment"
            best = {s: d for s, d in best.items()
                    if (dts.get(s) == want) == bool(judgments)}
        ranked = sorted(best.items(), key=lambda kv: kv[1])[:limit]
        return [(sid, d) for sid, d in ranked]
