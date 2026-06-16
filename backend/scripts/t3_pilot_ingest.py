"""T3 pilot CLI: ingest ~1k GST judgment HTMLs from cases/.

Usage (repo root, backend venv):
    python backend/scripts/t3_pilot_ingest.py [--limit 1000] [--folder cases]

Embedding is intentionally separate (offline GPU flow):
    1. python backend/scripts/t3_export_embed_texts.py        → embed_texts.jsonl
    2. (GPU box) python 2026-06-11-t3-gpu-embed.py ...        → embed_vectors.jsonl
    3. python backend/scripts/t3_import_vectors.py            → gst_vec
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import init_db  # noqa: E402
from app.rag.ingest import ingest_judgment_htmls  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=1000)
    ap.add_argument("--folder", default=str(Path(__file__).resolve().parents[2] / "cases"))
    args = ap.parse_args()
    init_db()
    ingest_judgment_htmls(args.folder, limit=args.limit)
