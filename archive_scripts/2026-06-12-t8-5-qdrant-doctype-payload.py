#!/usr/bin/env python3
"""T8.5 — backfill doc_type into Qdrant payloads (no re-embed).

The typed-dense filter (separate statute / judgment dense lanes) needs doc_type
on every point. Existing points carry only {section_id}; this reads id→doc_type
from app.db and set_payloads them in Qdrant, then ensures the keyword index.
Fast and idempotent — run once after the full import.

Prereqs: Qdrant running; venv has qdrant-client.

Usage (repo root, backend venv):
  backend/.venv/bin/python 2026-06-12-t8-5-qdrant-doctype-payload.py
"""
from __future__ import annotations

import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))

from app.providers.index.qdrant import QdrantIndex  # noqa: E402

DB = ROOT / "backend" / "data" / "app.db"


def main() -> None:
    conn = sqlite3.connect(str(DB))
    rows = conn.execute("SELECT id, doc_type FROM gst_sections").fetchall()
    by_type: dict[str, list[int]] = defaultdict(list)
    for sid, dt in rows:
        by_type[dt or "act"].append(int(sid))

    idx = QdrantIndex()
    idx.ensure_collection()  # also creates the doc_type keyword index
    c = idx._c()
    total = 0
    for dt, ids in by_type.items():
        for i in range(0, len(ids), 1000):
            chunk = ids[i:i + 1000]
            c.set_payload(collection_name=idx.collection,
                          payload={"doc_type": dt}, points=chunk)
            total += len(chunk)
    print(f"set doc_type on {total} points; types="
          f"{ {k: len(v) for k, v in by_type.items()} }")
    print(f"qdrant count: {idx.count()}")


if __name__ == "__main__":
    main()
