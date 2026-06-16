"""Import GPU-embedded vectors (embed_vectors.jsonl) into gst_vec.

Run on the Mac (backend venv has sqlite-vec):
    python backend/scripts/t3_import_vectors.py [backend/data/embed_vectors.jsonl]

Validates dimension and refuses ids that aren't pending — an id with an
existing vector means the export/import got out of sync; rerun the export.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings  # noqa: E402
from app.db import get_conn  # noqa: E402
from app.rag.store import upsert_embeddings  # noqa: E402

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else (
    Path(__file__).resolve().parents[1] / "data" / "embed_vectors.jsonl")


def main() -> None:
    with get_conn() as conn:
        pending = {r[0] for r in conn.execute(
            "SELECT id FROM gst_sections"
            " WHERE id NOT IN (SELECT rowid FROM gst_vec)")}
    items, stale = [], 0
    for line in SRC.open():
        row = json.loads(line)
        if len(row["v"]) != settings.embed_dim:
            sys.exit(f"dim mismatch: got {len(row['v'])}, expected {settings.embed_dim}")
        if row["id"] in pending:
            items.append((row["id"], row["v"]))
        else:
            stale += 1
    upsert_embeddings(items)
    with get_conn() as conn:
        secs = conn.execute("SELECT COUNT(*) FROM gst_sections").fetchone()[0]
        vecs = conn.execute("SELECT COUNT(*) FROM gst_vec").fetchone()[0]
    print(f"imported {len(items)} vectors (skipped {stale} stale/duplicate)")
    print(f"alignment: {secs} sections / {vecs} vectors"
          + ("  ✓" if secs == vecs else "  ← MISMATCH, investigate"))


if __name__ == "__main__":
    main()
