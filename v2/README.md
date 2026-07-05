# GST Audit Review — V2 Pipeline (independent of V1)

New ingestion + retrieval pipeline. Own DB (`v2/data/app_v2.db`), own Qdrant
collection (`gst_chunks_v2`). Zero imports from `backend/app` — V1 untouched.

## What's new vs V1

| Area | V2 change |
|---|---|
| Corpus | **`circulars/` (1,806 Taxmann guidance HTML) now ingested** — V1 never touched it |
| GST filter | Accepts `CGST`, `CGST/UPGST`, `GST/SERVICE TAX` families (V1 dropped ~8% of GST cases) |
| Enrichment | Qwen 14B via vLLM `guided_json`: summary/keywords/questions per chunk; per-CASE for judgments; regex anti-invention validation in code |
| Pages | Every PDF chunk stores `page_start`/`page_end` (per-page cleaning keeps offsets exact) |
| Reference viewer | Original PDF served, opened at the right page, passage highlighted (PyMuPDF annotations); HTML sources get display-only PDF conversion, cached |
| Retrieval | V1's gate-proven stack + reserved pin slots, adaptive top_k, parent-child case expansion, citation-graph judgment backfill |
| Knobs | Locked values are CODE defaults (`gstrag/config.py`), echoed at startup |
| FTS | Incremental add/delete (no full rebuild per context upload); enrichment fields indexed |
| Caches | Pin maps invalidated after every ingest; exclusions are a DB flag, not a rowid file |

## Setup

```bash
cd v2
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../backend/.env .env 2>/dev/null || true   # optional; knobs default in code
```

Config via `v2/.env` with `V2_` prefix (e.g. `V2_VLLM_BASE_URL`, `V2_QDRANT_URL`,
`V2_RERANKER_REMOTE_URL`). Defaults already point at the repo corpora.

## Runbook (order matters)

```bash
# 1. Ingest (local, no LLM, no GPU). Judgments ~17.6k files: start limited.
python scripts/run_ingest.py statute
python scripts/run_ingest.py guidance
python scripts/run_ingest.py judgments --limit 2000     # then unlimited

# 2. LLM enrichment (needs the vLLM tunnel on :8001; idempotent, resumable)
python scripts/run_ingest.py enrich --limit 100         # pilot — EYEBALL results first
sqlite3 data/app_v2.db "SELECT title, summary, keywords FROM chunks WHERE enriched_at NOT NULL LIMIT 5;"
python scripts/run_ingest.py enrich                     # full run

# 3. Embeddings — OFFLINE on the GPU box (see GPU section)
python scripts/run_ingest.py export-embed               # → data/embed_texts_v2.jsonl
#   ... GPU: gpu_embed.py ... → data/embed_vectors_v2.jsonl
python scripts/run_ingest.py import-vectors             # → Qdrant gst_chunks_v2

# 4. Serve / test
uvicorn gstrag.api:app --port 8100
curl 'localhost:8100/api/v2/status'
curl 'localhost:8100/api/v2/search?q=ITC+blocked+on+motor+vehicle+section+17(5)&as_of=2022-03-31'
curl 'localhost:8100/api/v2/reference/123'              # GST Reference payload
open 'localhost:8100/api/v2/reference/123/pdf#page=4'   # highlighted original
```

## GPU box (SSH → Slurm) commands

```bash
# -- from the Mac: ship the export --------------------------------------
scp v2/data/embed_texts_v2.jsonl  <user>@<jump>:<gpu-path>/
scp v2/scripts/gpu_embed.py       <user>@<jump>:<gpu-path>/

# -- on the GPU node (tmux/srun) ----------------------------------------
# embeddings (bge-m3, ~150k chunks: a few hrs on T4, ~1 hr on A100)
srun --gres=gpu:1 python gpu_embed.py embed_texts_v2.jsonl embed_vectors_v2.jsonl
# or inside tmux on the node:
python gpu_embed.py embed_texts_v2.jsonl embed_vectors_v2.jsonl

# vLLM for enrichment (if not already running; same server V1 uses)
python -m vllm.entrypoints.openai.api_server \
  --model Qwen/Qwen2.5-14B-Instruct-AWQ --port 9001 \
  --max-model-len 8192 --gpu-memory-utilization 0.90

# -- back on the Mac ------------------------------------------------------
scp <user>@<jump>:<gpu-path>/embed_vectors_v2.jsonl v2/data/
python scripts/run_ingest.py import-vectors
# enrichment tunnel (reuse start_gpu_services.sh pattern): local :8001 → node :9001
ssh -N -L 8001:localhost:9001 -J <jump> <user>@slurm-comp01
```

## Comparing V2 vs V1

Same query, both stacks:
```bash
curl 'localhost:8000/api/rag/search?q=...'    # V1
curl 'localhost:8100/api/v2/search?q=...'     # V2
```
Port the V1 eval harness by pointing `run_eval.py`-style queries at
`gstrag.retriever.retrieve` — golden/holdout JSONs are reusable as-is.
**Do not decommission V1 until V2 beats the golden gate.**

## Layout

```
v2/gstrag/
  config.py        knobs (locked defaults) + paths
  db.py            SQLite schema (chunks + pages + enrichment), incremental FTS
  citations.py     regex citation graph (extract/resolve/reverse-hop)
  parsers/
    common.py      PageMap, Chunk, PDF extraction (per-page clean), packing
    statute.py     bare-law book → whole-provision chunks + page spans
    guidance_pdf.py  CBIC PDFs → labeled chunks + page spans
    taxmann_html.py  judgments + guidance HTML (masthead parsing)
  enrich.py        vLLM guided_json enrichment + anti-invention validation
  ingest.py        orchestrator (incremental, hash-skip, supersession)
  index/fts.py     denoised BM25 leg     index/qdrant_index.py  typed dense lanes
  embed.py         export/import JSONL + local query embedder (bge-m3)
  rerank.py        remote CE (session+retry) → local CE → fused order
  retriever.py     hybrid retrieval (see module docstring for the full flow)
  reference.py     GST Reference viewer (original PDF, page, highlight)
  api.py           FastAPI /api/v2/*
scripts/run_ingest.py   stage runner      scripts/gpu_embed.py   GPU-side embed
```
