#!/usr/bin/env python3
"""Run ON THE GPU BOX: embed_texts_v2.jsonl → embed_vectors_v2.jsonl (bge-m3,
normalized — must match the query-side embedder exactly).

  python gpu_embed.py embed_texts_v2.jsonl embed_vectors_v2.jsonl
"""
from __future__ import annotations

import json
import sys


def main() -> None:
    src, dst = sys.argv[1], sys.argv[2]
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("BAAI/bge-m3")

    rows = [json.loads(l) for l in open(src, encoding="utf-8")]
    print(f"embedding {len(rows)} texts...")
    BATCH = 128
    with open(dst, "w", encoding="utf-8") as f:
        for i in range(0, len(rows), BATCH):
            batch = rows[i:i + BATCH]
            vecs = model.encode([r["text"] for r in batch],
                                normalize_embeddings=True, batch_size=BATCH,
                                show_progress_bar=False)
            for r, v in zip(batch, vecs):
                f.write(json.dumps({"id": r["id"],
                                    "chunk_id": r.get("chunk_id", r["id"]),
                                    "doc_type": r["doc_type"],
                                    "meta": r.get("meta") or {},
                                    "v": [round(float(x), 6) for x in v]}) + "\n")
            if (i // BATCH) % 20 == 0:
                print(f"  {min(i + BATCH, len(rows))}/{len(rows)}")
    print("done:", dst)


if __name__ == "__main__":
    main()
