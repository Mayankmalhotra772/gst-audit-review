"""V3 stage runner.
Usage:
  python scripts/run_ingest.py statute            # bare-law book (S1-S5)
  python scripts/run_ingest.py guidance           # circulars/ + dataset/ PDFs
  python scripts/run_ingest.py judgments [--limit N]
  python scripts/run_ingest.py export-embed       # → data/embed_texts_v3.jsonl
  python scripts/run_ingest.py import-vectors     # ← data/embed_vectors_v3.jsonl
  python scripts/run_ingest.py link               # amendment→notification links
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gstrag3.config import settings  # noqa: E402

REPO = Path(__file__).resolve().parent.parent.parent


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    limit = None
    if "--limit" in sys.argv:
        limit = int(sys.argv[sys.argv.index("--limit") + 1])
    if cmd == "statute":
        from gstrag3.ingest import ingest_statute_book
        ingest_statute_book(
            REPO / "dataset/GST-Acts-and-Rules-Bare-Law-11-04-2025.pdf")
    elif cmd == "guidance":
        from gstrag3.ingest import ingest_guidance
        ingest_guidance(limit=limit)
    elif cmd == "judgments":
        from gstrag3.ingest import ingest_judgments
        ingest_judgments(limit=limit)
    elif cmd == "export-embed":
        from gstrag3.embed import export_embed_texts
        export_embed_texts()
    elif cmd == "import-vectors":
        from gstrag3.embed import import_vectors
        import_vectors()
    elif cmd == "link":
        from gstrag3.ingest import link_amendments_to_notifications
        link_amendments_to_notifications()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
