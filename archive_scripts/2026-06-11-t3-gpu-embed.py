#!/usr/bin/env python3
"""T3 GPU embed: embed_texts.jsonl → embed_vectors.jsonl with bge-m3.

Run on the GPU box (no app deps, just sentence-transformers + torch):
    pip install sentence-transformers
    python 2026-06-11-t3-gpu-embed.py embed_texts.jsonl embed_vectors.jsonl

CONTRACT (must match the app's LocalEmbedder + the live index):
  model = BAAI/bge-m3, 1024-dim dense, normalize_embeddings=True.
Resume-safe: ids already in the output file are skipped.
~5k chunks ≈ a couple of minutes on a T4-class GPU.
"""
import json
import sys
import time
from pathlib import Path

MODEL = "BAAI/bge-m3"
BATCH = 64

src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("embed_texts.jsonl")
dst = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("embed_vectors.jsonl")

done = set()
if dst.exists():
    with dst.open() as f:
        for line in f:
            try:
                done.add(json.loads(line)["id"])
            except json.JSONDecodeError:
                pass

rows = [json.loads(line) for line in src.open()]
todo = [r for r in rows if r["id"] not in done]
print(f"{len(rows)} rows, {len(done)} done, {len(todo)} to embed")
if not todo:
    sys.exit(0)

from sentence_transformers import SentenceTransformer  # noqa: E402

model = SentenceTransformer(MODEL)
print(f"loaded {MODEL} on {model.device}")

t0 = time.time()
with dst.open("a") as out:
    for i in range(0, len(todo), BATCH):
        batch = todo[i:i + BATCH]
        vecs = model.encode([r["text"] for r in batch],
                            normalize_embeddings=True, convert_to_numpy=True)
        for r, v in zip(batch, vecs):
            out.write(json.dumps({"id": r["id"], "v": [round(float(x), 7) for x in v]}) + "\n")
        out.flush()
        rate = (i + len(batch)) / (time.time() - t0)
        print(f"  {i + len(batch)}/{len(todo)}  {rate:.0f} rows/s", flush=True)
print(f"done in {(time.time() - t0) / 60:.1f} min -> {dst}")
