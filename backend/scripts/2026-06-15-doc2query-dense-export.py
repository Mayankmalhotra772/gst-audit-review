"""Phase 3 — doc2query DENSE leg export.

Re-export EVERY act/rule chunk for re-embedding, with the doc2query
`expansion_text` APPENDED to the document side of the embed recipe. doc2query is
ASYMMETRIC: only the corpus vector carries the expansion; the query side embeds
plainly (no retriever change). This moves the audit-register vocabulary
("ITC in GSTR-3B exceeds GSTR-2B", "no personal hearing") into the DENSE leg —
the FTS leg already has it (T5d). Target: recover paraphrased recall that the
bge-reranker trades away (idea.txt Task 10, F10.2) without moving MRR.

BASE RECIPE — must match the live nosum index (phase3_bgem3_nosum): doubled
title + body head, NO summary, NO child vectors. The only addition is the
appended expansion_text on the DOCUMENT side.

GUARD: a handful of expansion rows were generated in the wrong language
(CJK / Chinese — generator bug, ~5 rows). Harmless in BM25 but would poison the
dense vector, so any expansion containing CJK codepoints is SKIPPED (its base
recipe is still re-embedded, just without the bad expansion).

Output is a DEDICATED file so the judgment-ingest pending flow
(t3_export_embed_texts.py) is untouched.

Usage (repo root, backend venv):
  backend/.venv/bin/python backend/scripts/2026-06-15-doc2query-dense-export.py
Then:
  python archive_scripts/2026-06-11-t3-gpu-embed.py \
      backend/data/embed_texts_d2q.jsonl backend/data/embed_vectors_d2q.jsonl
  backend/.venv/bin/python backend/scripts/t8_qdrant_import.py \
      backend/data/embed_vectors_d2q.jsonl
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.db import get_conn  # noqa: E402

OUT = ROOT / "backend" / "data" / "embed_texts_d2q.jsonl"
RECIPE = "{title}. {title}. {body}"          # nosum recipe; body = text[:1500]
_CJK = re.compile(r"[　-鿿가-힯]")   # CJK + Hangul


def main() -> None:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, title, text, expansion_text FROM gst_sections"
            " WHERE doc_type IN ('act', 'rule')"
            " ORDER BY id").fetchall()

    n_total = n_expanded = n_cjk = 0
    with OUT.open("w") as f:
        for rid, title, text, expansion in rows:
            n_total += 1
            body = RECIPE.format(title=title, body=(text or "")[:1500])
            if expansion:
                if _CJK.search(expansion):
                    n_cjk += 1                      # skip poisoned expansion
                else:
                    body = f"{body} {expansion}"
                    n_expanded += 1
            f.write(json.dumps(
                {"id": rid, "text": body.strip()}, ensure_ascii=False) + "\n")

    print(f"{n_total} act/rule rows -> {OUT}")
    print(f"  with expansion appended : {n_expanded}")
    print(f"  CJK expansion SKIPPED   : {n_cjk}")
    print(f"  no expansion (base only): {n_total - n_expanded - n_cjk}")
    print("next: GPU embed (2026-06-11-t3-gpu-embed.py) -> t8_qdrant_import.py")


if __name__ == "__main__":
    main()
