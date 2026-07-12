"""Re-ingest the guidance corpus after the 2026-07-12 last-DATED labeling fix
(amending notifications were labeled with the AMENDED instrument's number).

Safe order: backup DB → delete guidance chunks/sources/edges → FTS full
rebuild → re-ingest → re-link amendments → report. Then (GPU box):
  python3 -m gstrag3.enrich                     # only the new NULL rows (~1.9k)
  python3 scripts/reingest_guidance.py export   # surgical embed export
  python3 scripts/gpu_embed.py data/embed_texts_guidance.jsonl data/embed_vectors_guidance.jsonl
  python3 scripts/reingest_guidance.py import
  python3 scripts/qa_all.py && both evals       # gates must hold
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gstrag3.config import settings                       # noqa: E402
from gstrag3.db import get_conn                           # noqa: E402

GUIDANCE_CORPORA = ("guidance_html", "guidance_pdf")


def reingest():
    db = settings.db_path
    bak = db.with_suffix(".db.bak_labelfix")
    if not bak.exists():
        shutil.copy(db, bak)
        print(f"[reingest] backup → {bak}")
    # STEP 1 — deletes (fast, own transaction; subqueries because 1,865
    # placeholders exceed SQLite's 999-variable limit → silent rollback)
    with get_conn() as conn:
        conn.execute("DELETE FROM citation_edges WHERE src_node_id IN"
                     " (SELECT CAST(c.id AS TEXT) FROM chunks c JOIN sources s"
                     "  ON s.id=c.source_id WHERE s.corpus IN (?,?))",
                     GUIDANCE_CORPORA)
        n = conn.execute(
            "DELETE FROM chunks WHERE source_id IN"
            " (SELECT id FROM sources WHERE corpus IN (?,?))",
            GUIDANCE_CORPORA).rowcount
        ns = conn.execute("DELETE FROM sources WHERE corpus IN (?,?)",
                          GUIDANCE_CORPORA).rowcount
        conn.execute("UPDATE amendments SET instrument_chunk_id=NULL")
    print(f"[reingest] deleted {n} chunks / {ns} sources (committed)", flush=True)
    # STEP 2 — full FTS rebuild (SLOW: minutes on 114k chunks; own txn so a
    # kill here never rolls back the deletes; rerun-safe)
    print("[reingest] FTS rebuild (minutes)…", flush=True)
    with get_conn() as conn:
        conn.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('rebuild')")
    print("[reingest] FTS rebuilt", flush=True)
    # STEP 3 — re-ingest (resumable: rerun this script or ingest_guidance)
    from gstrag3.ingest import ingest_guidance
    ingest_guidance()          # also re-links amendments + resolves edges
    with get_conn() as conn:
        bad = conn.execute(
            "SELECT COUNT(DISTINCT instrument_no) FROM chunks"
            " WHERE instrument_type='notification' AND instrument_no='29/2020'"
        ).fetchone()[0]
        print(f"[reingest] sanity: docs still labeled 29/2020 (expect 1 family): {bad}")


def export():
    from gstrag3.embed import RECIPE_VERSION, doc_embed_text
    out = settings.data_path / "embed_texts_guidance.jsonl"
    n = 0
    with get_conn() as conn, open(out, "w", encoding="utf-8") as f:
        rows = conn.execute(
            "SELECT c.* FROM chunks c JOIN sources s ON s.id=c.source_id"
            " WHERE s.corpus IN (?,?) AND c.excluded=0", GUIDANCE_CORPORA).fetchall()
        for r in rows:
            meta = {k: r[k] for k in ("act", "tax_family", "instrument_type",
                                      "year", "role") if r[k]}
            f.write(json.dumps({"id": r["id"], "chunk_id": r["id"],
                                "doc_type": r["doc_type"], "meta": meta,
                                "text": doc_embed_text(dict(r)),
                                "recipe": RECIPE_VERSION}) + "\n")
            n += 1
    print(f"[reingest] exported {n} guidance chunks → {out}")
    print("NOTE: old guidance vectors keep their (now unused) point ids in "
          "Qdrant — new chunk ids get new points; stale points reference "
          "deleted chunk ids and are dropped at fetch (harmless noise; a "
          "full re-import cleans them whenever convenient).")


def do_import():
    from gstrag3.embed import import_vectors
    import_vectors(settings.data_path / "embed_vectors_guidance.jsonl")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "reingest"
    {"reingest": reingest, "export": export, "import": do_import}[cmd]()
