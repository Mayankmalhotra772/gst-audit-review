"""Resumable summary regen with Gemma 4 31B (Google AI Studio) + guardrail prompt.

Resumable: summaries are written per-batch, and _generate_summaries only touches
sections whose summary is empty — so re-running after a crash continues where it
stopped. Pass --reset once to clear all summaries and force a full regen.
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import get_conn  # noqa: E402
from app.rag.ingest import _generate_summaries  # noqa: E402
from app.rag.store import get_all_sections  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--reset", action="store_true", help="clear all summaries first (full regen)")
args = ap.parse_args()

if args.reset:
    with get_conn() as c:
        n = c.execute("UPDATE gst_sections SET summary=''").rowcount
    print(f"[gemma] cleared {n} summaries — full regen", flush=True)

with get_conn() as c:
    empty = c.execute("SELECT COUNT(*) FROM gst_sections WHERE summary IS NULL OR summary=''").fetchone()[0]
    total = c.execute("SELECT COUNT(*) FROM gst_sections").fetchone()[0]
print(f"[gemma] {empty}/{total} need summaries", flush=True)

t0 = time.time()
_generate_summaries(get_all_sections())
print(f"[gemma] done in {(time.time() - t0) / 60:.1f} min", flush=True)
