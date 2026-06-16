"""Stage-by-stage retrieval trace for one paragraph — answers 'did provision X
reach the model, and where did it lose?' (review_10 Obs 2 / Priority 1).

Prints: (1) query-pin provisions extracted from the paragraph; (2) the FINAL
top-k hits that actually reach the generator, with ranks + references; (3) the
rank of a --target provision (e.g. 'Rule 36') and what out-ranked it.

Run on the box with the locked config (Qdrant + reranker tunnel):
  RERANKER_REMOTE_URL=http://localhost:8080 VECTOR_INDEX=qdrant CE_W=2.25 \
    backend/.venv/bin/python backend/scripts/2026-06-15-trace-paragraph.py \
      --para-id 4 --target "Rule 36"
  # or: --para "free text paragraph ..."  --target "Rule 36"
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import app.rag.retriever as R  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--para")
    ap.add_argument("--para-id", type=int, help="paragraphs.id in app.db")
    ap.add_argument("--target", default="Rule 36", help="provision to locate")
    ap.add_argument("--as-of")
    args = ap.parse_args()

    para = args.para
    if args.para_id is not None:
        con = sqlite3.connect(ROOT / "backend" / "data" / "app.db")
        para = con.execute("SELECT original_text FROM paragraphs WHERE id=?",
                           (args.para_id,)).fetchone()[0]
    if not para:
        sys.exit("provide --para or --para-id")

    print("PARAGRAPH:\n", para, "\n")
    tgt = re.compile(rf"\b{re.escape(args.target)}\b", re.I)

    # STAGE 0 — query-citation pin
    pinned = R._query_pin_rows(para)
    print("== PIN (provisions the paragraph explicitly cites) ==")
    for p in pinned:
        print(f"   pinned: {p.get('title')!r} (id {p.get('id')})")
    print(f"   target '{args.target}' pinned?:",
          any(tgt.search(p.get("title", "")) for p in pinned), "\n")

    # FINAL — what actually reaches the generator
    hits = R.retrieve(para, as_of_date=args.as_of)
    print(f"== FINAL TOP-{len(hits)} CONTEXT (what the model sees) ==")
    tgt_rank = None
    for i, h in enumerate(hits, 1):
        mark = "  <-- TARGET" if tgt.search(h.reference or "") else ""
        if mark and tgt_rank is None:
            tgt_rank = i
        print(f"   {i:>2}. {h.reference}{mark}")
    print()
    if tgt_rank:
        print(f"RESULT: '{args.target}' REACHED the model at rank {tgt_rank}.")
        if tgt_rank > 1:
            print(f"   Out-ranked by: {hits[0].reference}")
    else:
        print(f"RESULT: '{args.target}' did NOT reach the model "
              f"(absent from the final top-{len(hits)} context).")
        print(f"   Top hit instead: {hits[0].reference if hits else '(none)'}")


if __name__ == "__main__":
    main()
