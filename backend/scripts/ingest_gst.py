"""CLI: ingest the GST PDF(s) into SQLite as a section tree + hybrid index.

Usage:
  python scripts/ingest_gst.py                 # incremental (only new/changed files)
  python scripts/ingest_gst.py --reset         # wipe + re-chunk the whole dataset
  python scripts/ingest_gst.py --no-summary    # skip LLM summaries (fast)
  python scripts/ingest_gst.py --summaries-only# fill missing summaries, no re-chunk
  python scripts/ingest_gst.py file1.pdf ...   # ingest specific files
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.rag.ingest import (  # noqa: E402
    backfill_summaries, ingest_pdfs, resummarize_judgments,
)

if __name__ == "__main__":
    args = sys.argv[1:]

    if "--summaries-only" in args:
        print("Backfilling summaries for chunks that lack one (no re-chunk) ...")
        print(backfill_summaries())
        sys.exit(0)

    if "--resummarize-judgments" in args:
        print("Re-summarizing judgments as whole cases (judgment chunks only) ...")
        print(resummarize_judgments())
        sys.exit(0)

    reset = "--reset" in args
    summarize = "--no-summary" not in args
    paths = [a for a in args if not a.startswith("--")] or None

    print(f"Ingesting GST PDF(s) — reset={reset}, summarize={summarize} ...")
    result = ingest_pdfs(paths, reset=reset, summarize=summarize)
    print(result)
