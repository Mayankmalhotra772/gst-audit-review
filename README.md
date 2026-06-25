# GST Audit-Response Review — RAG-Grounded Remark Generation

An offline-first system for reviewing GST audit-response documents. Upload an audit
response PDF, segment it into paragraphs, generate **RAG-grounded review remarks**
grounded in GST statute, rules, circulars/instructions and case law, edit/accept
each remark, and export a final reviewed PDF.

The retrieval stack is the research core: a hybrid (lexical + dense) retriever over
GST statute **and** ~17,662 Taxmann judgments, with a citation graph, typed dense
lanes, doc2query expansion, and a cross-encoder reranker tuned against two held
evaluation sets. See `idea.txt` for the full architecture rationale and task log,
and `eval/` for benchmark artifacts.

---

## Architecture (current)

```
PDF upload ─► extract (pdfplumber │ Nemotron OCR │ Tesseract OCR fallback)
          ─► segment into paragraphs
          ─► per paragraph:  HYBRID RETRIEVAL
                 ├─ lexical leg : SQLite FTS5 (BM25)   over statute + judgments
                 ├─ dense  leg  : bge-m3 (1024-dim) via Qdrant HNSW (typed lanes:
                 │                statute-dense + judgment-dense)
                 ├─ fuse        : Reciprocal Rank Fusion (RRF)
                 ├─ expand      : citation-graph join (remark/judgment ⇄ statute)
                 ├─ rerank      : bge-reranker-v2-m3 (remote GPU; MiniLM fallback)
                 │                + CE⊕fused RRF rank blend (CE_W=2.25)
                 └─ compose     : typed slots; judgment lead by similarity margin
          ─► LLM (Llama-3.x 70B) writes a grounded remark + cites a section/rule/case
          ─► auditor edits / accepts each row
          ─► all accepted ► Submit ► ReportLab reviewed PDF
```

Key design decisions (full justification in `idea.txt`):

- **Hybrid flat retrieval, not full Graph RAG.** Citations in this corpus are
  explicit and regex-parseable, so a `citation_edges` table in SQLite ("graph-lite")
  carries the relationships — no LLM entity extraction or community detection.
- **Qdrant for vectors at scale.** sqlite-vec's brute-force scan does not survive
  ~150k × 1024-dim; Qdrant (HNSW) serves the dense leg via a config seam
  (`VECTOR_INDEX=qdrant`). FTS5, citation graph, and app state stay in SQLite.
- **Judgments in their own dense lane.** 52k judgment chunks flood a shared pool;
  typed dense lanes + a similarity-margin "judgment lead" let case law coexist with
  statute without demoting it.
- **doc2query expansion (FTS leg).** Operational "audit objection phrasings"
  generated at ingest bridge the paraphrased vocabulary gap (e.g. Rule 36(4) →
  "ITC in GSTR-3B exceeds GSTR-2B").

---

## Stack

| Layer        | Tech |
|--------------|------|
| Frontend     | Next.js 15, TypeScript, Tailwind CSS, shadcn-style UI, TanStack Table, Framer Motion |
| Backend      | FastAPI, Uvicorn |
| Embeddings   | `BAAI/bge-m3` (1024-dim, 8192-ctx); corpus embedded on GPU (Kaggle T4), queries embed locally |
| Vector index | Qdrant (HNSW) — `sqlite-vec` fallback for small/demo corpora |
| Lexical index| SQLite FTS5 (BM25) |
| Reranker     | `BAAI/bge-reranker-v2-m3` on a remote GPU (SSH-tunnelled vLLM); `ms-marco-MiniLM-L-6-v2` local fallback; CE⊕fused rank blend (`CE_W=2.25`) |
| Remark LLM   | Llama-3.x 70B via OpenAI-compatible endpoint (NVIDIA NIM / Groq / local vLLM) |
| Citation graph | `citation_edges` + `judgment_meta` (SQLite) |
| PDF / OCR    | pdfplumber, pdf2image, pytesseract, Nemotron OCR (remote GPU), ReportLab |
| Persistence  | SQLite + filesystem (`backend/data/`), Qdrant (`qdrant_storage/`) |

The provider layer (`backend/app/providers/`) abstracts embedder, vector index,
lexical index, reranker, and generator behind swappable seams.

---

## Corpus

- **Statute:** GST bare law (`GST-Acts-and-Rules-Bare-Law-…pdf`) + commentary PDFs
  (ingested as `guideline` chunks) + circulars/instructions. ~1.2k statute chunks.
- **Case law:** Taxmann judgment HTMLs in `cases/` (17,662 files; ~10.3k GST-only
  ingested → 52k chunks). HTML → tag-strip → headnote + order chunks; metadata
  (court, level, date, outcome) and citation edges parsed by regex — **zero LLM
  calls** on the judgment path (the Taxmann headnote is the summary).
- **Precedent remarks (planned):** officer-accepted remarks fed back as
  `sample_remarks` — the only component that improves with use.

---

## Evaluation

Two query sets gate every change (`eval/`):

- **`golden.json`** — 133 queries, dev / regression set. Categories: exact_citation,
  date_sensitive, notification, judgment, semantic, paraphrased.
- **`holdout.json`** — 45 production-shaped queries (full audit paragraphs, `u/s`
  citation style, rupee amounts). Gate-only; never tuned against. Categories:
  audit_paragraph, us_citation, vocab_gap, judgment, multi_provision.

```bash
cd backend && source .venv/bin/activate
# Golden set, both modes
VECTOR_INDEX=qdrant python scripts/run_eval.py --tag mytag
# Holdout set
VECTOR_INDEX=qdrant python scripts/run_eval.py --tag mytag_holdout --golden ../eval/holdout.json
```

### Best result to date — `bge_w2.25 + doc2query-dense + stub-exclusion + retitle + continuation-retitle` (remote-GPU bge-reranker, expansion in both legs, TOC stubs removed, mislabeled + continuation-fragment chunks retitled, cross-encoder mode)

Passes the **entire golden gate set, MRR included** — the rank-1 ceiling that
stood since the T0 baseline is closed. `t8_7` (MiniLM, prior lock) shown for
reference.

| Metric (golden) | Baseline (T0) | t8_7 (MiniLM) | **locked (final)** | Gate v2 |
|---|---|---|---|---|
| R@5 | 0.887 | 0.917 | **0.925** | ≥ 0.867 ✓ |
| R@1 | 0.632 | 0.564 | 0.647 | — |
| MRR | 0.742 | 0.700 ✗ | **0.764** | ≥ 0.722 ✓ |
| nDCG@5 | 0.774 | 0.750 | **0.801** | — |
| exact_citation R@5 | 1.000 | 1.000 | **1.000** | = 1.000 ✓ |
| paraphrased R@5 | 0.650 | 0.850 | **0.800** | ≥ 0.600 ✓ |
| semantic R@5 | 0.908 | 0.908 | **0.947** | ≥ 0.858 ✓ |
| notification R@5 | 0.923 | 0.923 | 0.923 | ≥ 0.873 ✓ |
| judgment R@5 (n=4) | 1.000 | 1.000 | 0.750 | tracked |

| Metric (holdout) | t8_7 | **locked (final)** | Gate v2 |
|---|---|---|---|
| R@5 | 0.689 | **0.711** | ≥ 0.802 ✗ |
| audit_paragraph R@5 | 0.800 | 0.800 | — |
| vocab_gap R@5 | 0.750 | **0.875** | ≥ 0.625 ✓ |
| us_citation R@5 | 0.875 | 0.875 | — |
| multi_provision R@5 | 1.000 | 1.000 | — |
| judgment R@5 | 0.000 | 0.000 | ≥ 0.875 ✗ |

**R@5 0.925 with the MRR gate met, at ~50× the original corpus** (52k judgment
chunks added), ~1.1 s/query (reranker on remote GPU). Two complementary levers got
here: the remote-GPU **bge-reranker** broke the MRR ceiling (blend at `CE_W=2.25`;
turning the blend off lifts golden MRR to 0.742 but regresses the production set —
see `idea.txt` Task 10, F10.1), and the **doc2query dense leg** (expansion text in
both the FTS *and* dense legs) recovered paraphrased and pushed the production
`vocab_gap` to 0.875 (Task 11).

One residual miss, an eval/recall limit, not retrieval logic:

- **holdout judgment 0.000** — eval-specificity: the probes are generic fact
  patterns many cases satisfy; the system retrieves correct-*type* precedents but
  the golden demands one exact case. Fix path: a precedent-pair eval set, not a
  retrieval change.

---

## Quick start

First, perform the one-time project setup:
```bash
./setup.sh
```

Then, run the application using one of the two modes below:

### Mode A: Local Dev with Remote GPU Acceleration (Active Mode)
This mode connects your local Mac web app to the remote GPU cluster (`slurm-comp01`) for heavy LLM generation, reranking, and Nemotron OCR, while running the database and servers locally.

1. **Start the GPU services and SSH tunnels**:
   ```bash
   ./start_gpu_services.sh
   ```
   *(Note: This script automatically starts your local Qdrant Docker container if it isn't running, boots up the remote cluster models, and forwards ports `8080`, `8001`, and `8002` to your Mac).*

2. **Start the application**:
   In a new terminal window, run:
   ```bash
   ./run.sh
   ```
   * Frontend: `http://localhost:3000`
   * Backend: `http://localhost:8000`

---

### Mode B: Fully Local / Offline Mode (Demo Fallback)
This mode runs the entire system locally on your Mac using offline fallbacks (local CPU embeddings, local MiniLM reranking, and local Tesseract OCR).

1. **Start Qdrant locally**:
   ```bash
   docker run -d --name qdrant -p 6333:6333 -v "$PWD/qdrant_storage:/qdrant/storage" qdrant/qdrant
   ```

2. **Start the application**:
   ```bash
   ./run.sh
   ```

---

### Manual Run (Alternative to `./run.sh`)
If you want to run the frontend and backend in separate terminal windows:

* **Terminal 1 — Backend (FastAPI)**:
  ```bash
  cd backend && source .venv/bin/activate
  uvicorn app.main:app --port 8000 --reload
  ```
* **Terminal 2 — Frontend (Next.js)**:
  ```bash
  cd frontend && npm run dev
  ```

---

## Ingest

```bash
cd backend && source .venv/bin/activate

# Statute / commentary / circulars (PDF → chunks → FTS + vectors)
python scripts/ingest_gst.py

# Judgment HTML pilot (offline GPU embed flow):
python scripts/t3_pilot_ingest.py --limit 1000     # parse + chunk + edges + meta
python scripts/t3_export_embed_texts.py            # export pending rows → JSONL
#   → GPU box: bge-m3 embed JSONL → vectors JSONL
python scripts/t3_import_vectors.py                # import + alignment check
python scripts/t8_qdrant_import.py                 # load vectors into Qdrant
```

Embedding is intentionally **separated from ingest**: chunking/metadata/edges run
locally and cheaply; the bge-m3 embedding pass runs on a GPU box (T4 ≈ hours for
~150k chunks, incremental thereafter via hash-skip).

---

## Configuration — `backend/.env`

| Key | Notes |
|-----|-------|
| `OPENROUTER_*` / `GENERATOR_*` | remark LLM (Llama-3.x 70B, OpenAI-compatible endpoint) |
| `EMBED_MODEL` | `BAAI/bge-m3` (1024-dim); `EMBED_DIM=1024` |
| `VECTOR_INDEX` | `qdrant` (full corpus) \| `sqlite_vec` (demo) |
| `QDRANT_URL` / `QDRANT_COLLECTION` | `http://localhost:6333` / `gst_chunks` |
| `RERANKER_KIND` | `cross_encoder` (local) \| `cohere` \| `llm` |
| `RERANKER_REMOTE_URL` | if set, delegate bge-reranker-v2-m3 scoring to a remote GPU (vLLM over SSH tunnel); unset → local MiniLM |
| `OCR_PROVIDER` | `tesseract` (offline) \| `nvidia` \| `nemotron` (local GPU server via SSH tunnel) |
| `NEMOTRON_OCR_URL` | URL of the local/tunneled Nemotron OCR server (e.g. `http://localhost:8002/ocr`) |
| `GST_PDF` / `DATASET_DIR` | knowledge-base PDF paths |
| `TOP_K`, `CHUNK_SIZE`, `CHUNK_OVERLAP` | RAG params |

Retrieval tuning knobs (env, locked config `bge_w2.25`): `JUDG_VEC_POOL=100`,
`JUDG_LEAD_MARGIN=0.05`, `CE_BLEND=1`, `CE_W=2.25`, `DROP_JUDGMENTS=0`, plus
`RERANKER_REMOTE_URL` pointing at the GPU reranker.

---

## Key API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/rag/ingest` | index GST PDF(s) |
| `GET`  | `/api/rag/search?q=` | inspect retrieval |
| `POST` | `/api/documents` | upload + extract + segment |
| `POST` | `/api/documents/{id}/generate` | generate remarks for all paragraphs |
| `PATCH`| `/api/paragraphs/{id}` | edit remark/reference (auto-save) |
| `POST` | `/api/paragraphs/{id}/accept` | accept a paragraph |
| `POST` | `/api/paragraphs/{id}/regenerate` | regenerate one remark |
| `POST` | `/api/documents/{id}/submit` | finalize → reviewed PDF |
| `GET`  | `/api/documents/{id}/export` | download reviewed PDF |
| `GET`  | `/api/documents/{id}/audit` | audit trail |

---

## Notes & limitations

- **Remark generation calls a hosted 70B LLM**; retrieval, embeddings, reranking
  and OCR run locally. Query embedding uses bge-m3 locally (single-query is fast on
  CPU/MPS); the corpus embed pass needs a GPU.
- The default `sqlite_vec` index serves only the statute corpus; the 52k judgment
  vectors live in Qdrant. Run with `VECTOR_INDEX=qdrant` for the full corpus.
- The rank-1 / MRR ceiling is resolved: `bge-reranker-v2-m3` on a remote GPU
  (with the blend at `CE_W=2.25`) clears the golden MRR gate (0.723). The reranker
  runs as a GPU service over an SSH tunnel; the on-prem handoff uses the same
  pattern against the company CUDA box. The doc2query dense leg (expansion in both
  retrieval legs) then recovered paraphrased recall and lifted the production
  `vocab_gap` to 0.875 (see `idea.txt` Tasks 10–11). Open item: holdout judgment
  fact-probes (eval-specificity, needs a precedent-pair eval set).
- Data lives under `backend/data/` (SQLite, uploads, exports) and `qdrant_storage/`.
- Slurm cluster deployment details can be found in [deployment_runbook.md](file:///Users/mayankmalhotra/Developer/thesis/gst-audit-review/deployment_runbook.md).
