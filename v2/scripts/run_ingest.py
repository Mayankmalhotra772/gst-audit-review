#!/usr/bin/env python3
"""V2 ingest runner.

Usage:
  python scripts/run_ingest.py all                # statute + guidance + judgments
  python scripts/run_ingest.py statute
  python scripts/run_ingest.py guidance --limit 200
  python scripts/run_ingest.py judgments --limit 500
  python scripts/run_ingest.py enrich --limit 100    # LLM enrichment (vLLM)
  python scripts/run_ingest.py export-embed          # → embed_texts_v2.jsonl
  python scripts/run_ingest.py import-vectors        # ← embed_vectors_v2.jsonl
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gstrag.config import settings  # noqa: E402
from gstrag.db import init_db       # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["all", "statute", "guidance", "judgments",
                                      "enrich", "export-embed", "export-children",
                                      "import-vectors"])
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    print(settings.echo())
    init_db()

    if args.stage == "statute":
        from gstrag.ingest import ingest_statute_dir
        print(ingest_statute_dir())
    elif args.stage == "guidance":
        from gstrag.ingest import ingest_guidance_html_dir
        print(ingest_guidance_html_dir(limit=args.limit))
    elif args.stage == "judgments":
        from gstrag.ingest import ingest_judgments_dir
        print(ingest_judgments_dir(limit=args.limit))
    elif args.stage == "all":
        from gstrag.ingest import ingest_all
        print(ingest_all(judgment_limit=args.limit))
    elif args.stage == "enrich":
        from gstrag.enrich import enrich_pending
        print(enrich_pending(limit=args.limit))
    elif args.stage == "export-embed":
        from gstrag.embed import export_embed_texts
        export_embed_texts()
    elif args.stage == "export-children":
        from gstrag.embed import export_embed_texts
        export_embed_texts(children_only=True)
    elif args.stage == "import-vectors":
        from gstrag.embed import import_vectors
        import_vectors()


if __name__ == "__main__":
    main()
