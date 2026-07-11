# V3 — Remaining steps (GPU / your machine only)

Everything local is implemented and tested (`python scripts/qa_all.py` → ALL
PASS, 24 gates). What remains needs the H100 endpoint or your GPU box.

## State handed over

- `v3/data/app_v3.db` — statute FULLY ingested (489 nodes, 742 amendments,
  904 versions), ALL 1,864 guidance docs, 400 sample judgments (newest-first),
  9,753 chunks + FTS. 464 amendment→notification links resolved.
- `v3/data/barelaw_pages.jsonl` — cached footnote-split page extraction of the
  2025 bare-law book (re-used automatically; delete to force re-extraction).
- Eval floor (FTS-only, no vectors): golden R@5 0.767 / MRR 0.619,
  exact_citation 1.000. Dense leg + CE reranker close the gap to the V2 gate
  (R@5 ≥ 0.925) — both need the steps below.

## Step 0 — finish judgment ingestion (local, ~1-2 h, no GPU)

```bash
cd v3
python scripts/run_ingest.py judgments          # all 17.6k (resumable)
python scripts/qa_all.py                        # must stay ALL PASS
```

## Step 1 — LLM enrichment (H100 endpoint, no rate limit)

Endpoint/model/key already in `gstrag3/config.py`. Enriches PARENT chunks
(summary, keywords, questions, resolved_refs, aliases); children inherit.
Anti-invention validation enforced in code; rejects stay un-enriched.

```bash
python -m gstrag3.enrich --pilot        # 100 rows — EYEBALL before full run
sqlite3 data/app_v3.db "SELECT title, summary, resolved_refs, aliases FROM chunks WHERE enriched_at NOT NULL AND enriched_at NOT LIKE '%#%' LIMIT 5;"
python -m gstrag3.enrich                # full run (resumable, ~12 concurrent)
# check rejection rate (< 5% expected with Qwen3.6-27B):
sqlite3 data/app_v3.db "SELECT SUM(enriched_at LIKE '%#rejected%'), COUNT(*) FROM chunks WHERE role='parent';"
```

## Step 2 — embeddings (GPU box, bge-m3)

```bash
python scripts/run_ingest.py export-embed       # → data/embed_texts_v3.jsonl
scp data/embed_texts_v3.jsonl <gpu>:… && scp scripts/gpu_embed.py <gpu>:…
# on GPU:  python gpu_embed.py embed_texts_v3.jsonl embed_vectors_v3.jsonl
scp <gpu>:…/embed_vectors_v3.jsonl data/
docker start qdrant   # collection gst_chunks_v3 auto-created w/ payload indexes
python scripts/run_ingest.py import-vectors
```

## Step 3 — gates

```bash
python scripts/qa_all.py                                    # ALL PASS
python scripts/run_eval_v3.py                               # golden: R@5 ≥ 0.925, MRR ≥ 0.764, exact_citation = 1.000
python scripts/run_eval_v3.py --golden ../eval/holdout.json
# optional CE: set V3_RERANKER_REMOTE_URL (same tunnel as V2) — local MiniLM
# fallback engages automatically if sentence-transformers is installed.
```

## What V3 gives that V2 cannot (all local-tested)

- Hierarchy chunks: child hit → whole parent section auto-expanded
  (`Hit.text`), matched child reported (`Hit.matched`).
- Act scoping: "CGST Section 17" → CGST only; "IGST section 5" → IGST only.
- Intent scoping: "judgments on X" → case law only.
- Timeline: `Hit.timeline` = structured events, each linked to the actual
  notification chunk (`instrument_chunk_id`) — normalized, single copy.
- Time travel: "rule 36 as it existed on 15.06.2021" → correct version window
  + honest `version_note` (exact / partial / note_only reconstruction).
- Typed `Hit` objects (kind, act, path, source, page) — UI renders grouped
  reference cards, no string parsing.

## Deferred (plan.md §5, post-gate)

2022-edition snapshot diff (fills historical version text), definition-aware
Section 2 child chunks, multi-query expansion, eval sets timeline.json /
intent.json (S0 stubs — write ~20 queries each from plan examples).
