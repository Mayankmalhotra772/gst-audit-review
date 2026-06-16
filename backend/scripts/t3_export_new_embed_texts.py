"""Export ONLY new embed-pending rows for Circular-183-GST.pdf and Notification-13-2020-Central-Tax.pdf.

EMBED RECIPE — must match the LIVE index (phase3_bgem3_nosum, the chosen
config): doubled title + body head, NO summary, NO child vectors.
The GPU script and the query-side embedder both use bge-m3 with
normalize_embeddings=True; vectors here must come back the same way.

Plain sqlite3 — no app deps; runs anywhere with read access to app.db.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.db import get_conn

OUT = ROOT / "backend" / "data" / "embed_texts.jsonl"
RECIPE = "{title}. {title}. {body}"          # nosum recipe; body = text[:1500]


def main() -> None:
    sources = ('Circular-183-GST.pdf', 'Notification-13-2020-Central-Tax.pdf')
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, title, text FROM gst_sections"
            " WHERE source IN (?, ?)"
            " ORDER BY id", sources).fetchall()
    with OUT.open("w") as f:
        for rid, title, text in rows:
            f.write(json.dumps(
                {"id": rid,
                 "text": RECIPE.format(title=title, body=(text or "")[:1500]).strip()},
                ensure_ascii=False) + "\n")
    print(f"{len(rows)} rows -> {OUT}")
    print("next: scp to GPU box, run 2026-06-11-t3-gpu-embed.py, scp back, then t8_qdrant_import.py")


if __name__ == "__main__":
    main()
