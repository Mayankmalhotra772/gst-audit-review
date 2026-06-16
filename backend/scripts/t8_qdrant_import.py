"""T8.3 — import GPU-embedded vectors (embed_vectors.jsonl) into Qdrant.

The Qdrant counterpart of t3_import_vectors.py. Each JSONL row is {"id": int,
"v": [float]}; point_id == section id (primary) with a {section_id} payload, so
QdrantIndex.search resolves to the parent section unchanged.

Prereqs: Qdrant running; venv has qdrant-client. Run on any box with network
access to Qdrant (the Mac, or the CUDA box right after embedding).

Usage (repo root, backend venv):
  backend/.venv/bin/python backend/scripts/t8_qdrant_import.py [backend/data/embed_vectors.jsonl]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings  # noqa: E402
from app.db import get_conn  # noqa: E402
from app.providers.index.qdrant import QdrantIndex  # noqa: E402

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else (
    Path(__file__).resolve().parents[1] / "data" / "embed_vectors.jsonl")


def main() -> None:
    # doc_type per section id powers the typed-dense lane filter (T8.5).
    with get_conn() as conn:
        doc_types = dict(conn.execute("SELECT id, doc_type FROM gst_sections").fetchall())
    items: list[tuple[int, list[float], int, str]] = []
    with SRC.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            v = row["v"]
            if len(v) != settings.embed_dim:
                sys.exit(f"dim mismatch: got {len(v)}, expected {settings.embed_dim}")
            sid = int(row["id"])
            items.append((sid, v, sid, doc_types.get(sid, "act")))
    if not items:
        sys.exit(f"no vectors in {SRC}")
    idx = QdrantIndex()
    n = idx.upsert(items)
    print(f"imported {n} vectors into Qdrant '{settings.qdrant_collection}'"
          f" (dim {settings.embed_dim})")
    print(f"qdrant count: {idx.count()}")


if __name__ == "__main__":
    main()
