#!/usr/bin/env python3
"""Re-ingest the statute corpus after the heading-regex fix (2026-07-04):
case-sensitive headings stop line-wrapped cross-references ("section 31;")
from shredding provisions (Rule 36 was losing sub-rule (4); Section 9 its RCM
text).

Steps: purge old statute vectors from Qdrant → delete old statute chunks/
sources/FTS rows → re-parse dataset/ → re-resolve citation graph.
Then: enrich (new chunks are un-enriched) → export → GPU embed → import.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gstrag.config import settings                      # noqa: E402
from gstrag.db import fts_delete_rows, get_conn, init_db  # noqa: E402
from gstrag.embed import CHILD_POINT_BASE, _body_windows, doc_embed_text  # noqa: E402


def main() -> None:
    init_db()
    print(settings.echo())

    # 1. Old statute chunk ids (bare-law + statute-routed PDFs from dataset/).
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT c.* FROM chunks c JOIN sources s ON s.id=c.source_id"
            " WHERE s.corpus='statute_pdf' AND c.doc_type IN ('act','rule','schedule')"
        ).fetchall()
        old_ids = [r["id"] for r in rows]
        src_ids = {r["source_id"] for r in rows}
    print(f"[reingest] removing {len(old_ids)} old statute chunks "
          f"from {len(src_ids)} sources")

    # 2. Purge Qdrant: old statute primaries + ALL body-window children
    #    (children are statute-only; they will be re-exported).
    try:
        from qdrant_client import QdrantClient
        from qdrant_client.models import (FieldCondition, Filter,
                                          PointIdsList, Range)
        c = QdrantClient(url=settings.qdrant_url, timeout=60.0)
        if old_ids:
            for i in range(0, len(old_ids), 1000):
                c.delete(settings.qdrant_collection,
                         points_selector=PointIdsList(points=old_ids[i:i + 1000]))
        c.delete(settings.qdrant_collection,
                 points_selector=Filter(must=[FieldCondition(
                     key="chunk_id", range=Range(gte=0))]) if False else
                 PointIdsList(points=[]))  # placeholder, children handled below
        # children: point ids >= CHILD_POINT_BASE — delete by id range via scroll
        from qdrant_client.models import HasIdCondition
        # Qdrant lacks id-range delete; children ids were sequential from BASE.
        # Delete generously: BASE .. BASE+20000 (we exported ~929).
        child_ids = list(range(CHILD_POINT_BASE, CHILD_POINT_BASE + 20000))
        for i in range(0, len(child_ids), 1000):
            c.delete(settings.qdrant_collection,
                     points_selector=PointIdsList(points=child_ids[i:i + 1000]))
        print("[reingest] Qdrant statute points purged")
    except Exception as exc:
        print(f"[reingest] Qdrant purge failed ({exc}) — continue; stale points"
              " are harmless ghosts but purge before final eval")

    # 3. Delete DB rows (FTS incrementally, then chunks, then sources).
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT c.id, c.title, c.summary, c.keywords, c.questions, c.text"
            " FROM chunks c JOIN sources s ON s.id=c.source_id"
            " WHERE s.corpus='statute_pdf'"
            "   AND c.doc_type IN ('act','rule','schedule')").fetchall()
        fts_delete_rows(conn, rows)
        ph = ",".join("?" for _ in old_ids) or "NULL"
        conn.execute(f"DELETE FROM chunks WHERE id IN ({ph})", old_ids)
        sph = ",".join("?" for _ in src_ids) or "NULL"
        conn.execute(f"DELETE FROM sources WHERE id IN ({sph})", list(src_ids))

    # 4. Re-ingest (fresh generation, fixed parser).
    from gstrag.ingest import ingest_statute_dir
    print(ingest_statute_dir())

    # 5. Export embed texts for the NEW statute chunks (+ children).
    out = settings.data_path / "embed_texts_statute_v3.jsonl"
    n = n_child = 0
    child_pid = CHILD_POINT_BASE
    with get_conn() as conn, open(out, "w", encoding="utf-8") as f:
        rows = conn.execute(
            "SELECT id, title, summary, keywords, questions, text, doc_type"
            " FROM chunks WHERE doc_type IN ('act','rule','schedule')"
            " AND excluded=0 AND scope='global' ORDER BY id").fetchall()
        for r in rows:
            f.write(json.dumps({"id": r["id"], "chunk_id": r["id"],
                                "doc_type": r["doc_type"],
                                "text": doc_embed_text(dict(r))}) + "\n")
            n += 1
            for win in _body_windows(r["text"]):
                f.write(json.dumps({"id": child_pid, "chunk_id": r["id"],
                                    "doc_type": r["doc_type"],
                                    "text": f"{r['title']}. {win}"}) + "\n")
                child_pid += 1
                n_child += 1
    print(f"[reingest] exported {n} primaries + {n_child} children → {out}")
    print("\nNEXT:")
    print("  1. python scripts/run_ingest.py enrich          # new statute chunks")
    print("  2. re-run step-5 export AFTER enrich (summaries feed the recipe):")
    print("     python scripts/reingest_statute.py --export-only")
    print("  3. GPU: gpu_embed.py embed_texts_statute_v3.jsonl embed_vectors_statute_v3.jsonl")
    print("  4. python - <<'E'\nfrom gstrag.embed import import_vectors\nimport_vectors('data/embed_vectors_statute_v3.jsonl')\nE")
    print("  5. eval: python scripts/run_eval_v2.py --tag v3_statute")


if __name__ == "__main__":
    if "--export-only" in sys.argv:
        init_db()
        out = settings.data_path / "embed_texts_statute_v3.jsonl"
        n = n_child = 0
        child_pid = CHILD_POINT_BASE
        with get_conn() as conn, open(out, "w", encoding="utf-8") as f:
            rows = conn.execute(
                "SELECT id, title, summary, keywords, questions, text, doc_type"
                " FROM chunks WHERE doc_type IN ('act','rule','schedule')"
                " AND excluded=0 AND scope='global' ORDER BY id").fetchall()
            for r in rows:
                f.write(json.dumps({"id": r["id"], "chunk_id": r["id"],
                                    "doc_type": r["doc_type"],
                                    "text": doc_embed_text(dict(r))}) + "\n")
                n += 1
                for win in _body_windows(r["text"]):
                    f.write(json.dumps({"id": child_pid, "chunk_id": r["id"],
                                        "doc_type": r["doc_type"],
                                        "text": f"{r['title']}. {win}"}) + "\n")
                    child_pid += 1
                    n_child += 1
        print(f"exported {n} primaries + {n_child} children → {out}")
    else:
        main()
