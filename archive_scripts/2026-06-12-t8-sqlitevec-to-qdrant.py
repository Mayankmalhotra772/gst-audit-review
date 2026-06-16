#!/usr/bin/env python3
"""T8.2 — migrate existing sqlite-vec vectors into Qdrant (no re-embedding).

Lets us validate the QdrantIndex provider and re-gate for parity with the live
sqlite-vec index BEFORE the full 17,662-judgment ingest. Reads gst_vec
(rowid, embedding blob) + gst_vec_map (child→parent), deserializes the float32
blobs, and upserts to Qdrant with point_id == vec rowid and a {section_id}
payload (primaries self-map; children resolve to their parent).

Prereqs:
  - Qdrant running (see the docker one-liner the assistant will give you).
  - venv: pip install qdrant-client numpy

Usage (repo root, backend venv):
  QDRANT_URL=http://localhost:6333 backend/.venv/bin/python 2026-06-12-t8-sqlitevec-to-qdrant.py
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

from app.config import settings  # noqa: E402
from app.db import get_conn  # noqa: E402
from app.providers.index.qdrant import QdrantIndex  # noqa: E402


def main() -> None:
    with get_conn() as conn:
        child_map = dict(conn.execute(
            "SELECT vec_rowid, section_id FROM gst_vec_map").fetchall())
        rows = conn.execute("SELECT rowid, embedding FROM gst_vec").fetchall()
    if not rows:
        sys.exit("gst_vec is empty — nothing to migrate")

    items: list[tuple[int, list[float], int]] = []
    for r in rows:
        vid = int(r["rowid"])
        vec = np.frombuffer(r["embedding"], dtype=np.float32)
        if vec.shape[0] != settings.embed_dim:
            sys.exit(f"dim mismatch: blob {vec.shape[0]} vs embed_dim {settings.embed_dim}")
        items.append((vid, vec.tolist(), int(child_map.get(vid, vid))))

    idx = QdrantIndex()
    idx.reset()  # fresh collection sized to settings.embed_dim
    n = idx.upsert(items)
    print(f"pushed {n} vectors → Qdrant '{settings.qdrant_collection}'"
          f" (dim {settings.embed_dim}, url {settings.qdrant_url})")
    print(f"qdrant count: {idx.count()}   sqlite gst_vec: {len(rows)}"
          + ("  ✓" if idx.count() == len(rows) else "  ← MISMATCH"))
    print("next: set vector_index=qdrant (env VECTOR_INDEX=qdrant) and re-gate "
          "for parity with sqlite_vec.")


if __name__ == "__main__":
    main()
