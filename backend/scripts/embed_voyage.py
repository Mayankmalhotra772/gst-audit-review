"""Resumable Voyage embed of the GST corpus (free-tier paced, 3 RPM).

Embeds only sections not yet in gst_vec (only_missing), so re-running picks up
where a rate-limit death left off. Writes progress to stdout (line-buffered).
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings  # noqa: E402
from app.rag.ingest import _strip_xref  # noqa: E402
from app.rag.store import sections_for_embedding, upsert_embeddings  # noqa: E402
from app.providers.embeddings.voyage_embedder import VoyageEmbedder  # noqa: E402

emb = VoyageEmbedder(settings.embed_model, settings.embed_dim,
                     settings.voyage_api_key, min_interval=22.0)
rows = sections_for_embedding(only_missing=True)
print(f"[voyage] {len(rows)} remaining @batch16", flush=True)

B = 16
t0 = time.time()
for i in range(0, len(rows), B):
    batch = rows[i:i + B]
    texts = [f"{r['title']}. {r['title']}. {_strip_xref(r['summary'])} {r['text'][:1500]}".strip()
             for r in batch]
    vecs = emb.embed(texts)
    upsert_embeddings([(r["id"], v) for r, v in zip(batch, vecs)])
    print(f"  {min(i + B, len(rows))}/{len(rows)}  ({time.time() - t0:.0f}s)", flush=True)

print(f"[voyage] done {(time.time() - t0) / 60:.1f} min", flush=True)
