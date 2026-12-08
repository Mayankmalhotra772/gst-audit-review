# GST Audit Review: Legal RAG for Indian GST Audits

**An AI assistant that reviews GST audit-response documents and writes reviewer remarks grounded in, and citing, the GST statute, CBIC circulars and instructions, and court rulings.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs&logoColor=white)
![Qdrant](https://img.shields.io/badge/Qdrant-HNSW-DC244C)
![SQLite](https://img.shields.io/badge/SQLite-FTS5%20%2F%20BM25-003B57?logo=sqlite&logoColor=white)
![vLLM](https://img.shields.io/badge/vLLM-OpenAI--compatible-30A2FF)

An auditor uploads an audit report or a taxpayer's response PDF. The system extracts the text (with OCR for scanned pages) and splits it into paragraphs. For each paragraph it runs a hybrid retrieval pass over the law, then has an LLM draft a review remark that may cite only the references it actually retrieved. The auditor accepts, edits or regenerates each remark and exports a final reviewed PDF. A companion **GST chatbot** answers free-form questions over the same knowledge base.

Built by Mayank Malhotra as his M.Tech (CSE) thesis project at IIT Hyderabad. The research focus is the retrieval stack, not the LLM.

## Highlights

| | |
|---|---|
| **92.5% Recall@5 · 0.764 MRR** | Locked retriever on the 133-query golden set, with **96.2% Recall@10**, **0.801 nDCG@5** and **100% Recall@5 on exact-citation queries**. This configuration held while the corpus grew ~50×. |
| **Hybrid search** | SQLite **FTS5 (BM25)** plus **Qdrant HNSW** over `bge-m3` 1024-d vectors, fused with **Reciprocal Rank Fusion**, then reranked by a **cross-encoder** (`bge-reranker-v2-m3` on GPU, MiniLM fallback) with a cross-encoder ⊕ fused-rank blend. |
| **Large legal corpus** | ~17.6k Taxmann judgment files. V1 indexes ~10.3k GST rulings (~52k chunks) plus ~1.2k statute chunks. V2 expands to **16,003 rulings + 1,821 CBIC guidance documents**. |
| **Citation guardrails** | The LLM may cite only retrieved references, and anything else is flagged `(unverified)`. LLM enrichment rejects any statutory reference that is not in the source text. |
| **Gated evaluation** | Every retrieval change is scored against a golden set (133 queries) and a never-tuned, production-shaped holdout set (45 queries). The full run history is in [`eval/`](eval/). |

## Architecture

```mermaid
flowchart TD
    subgraph ING["Offline ingest"]
        S1["Bare-law PDF<br/>CGST / IGST / UTGST Acts + Rules"] --> PC["Parse and chunk<br/>provisions · headnotes · order windows"]
        S2["CBIC circulars,<br/>instructions, notifications"] --> PC
        S3["Taxmann judgment HTML"] --> PC
        PC --> CGR["Regex citation graph<br/>citation_edges in SQLite"]
        PC --> ENR["LLM enrichment (V2)<br/>summary · keywords · questions<br/>vLLM guided_json + anti-invention check"]
        PC --> FTS[("SQLite FTS5<br/>BM25")]
        ENR --> FTS
        PC --> EMB["bge-m3 embeddings<br/>offline GPU pass"]
        ENR --> EMB
        EMB --> QD[("Qdrant HNSW<br/>statute + judgment lanes")]
    end

    subgraph MEMO["Audit-memo intake"]
        UP["Uploaded audit PDF"] --> OCR["Text extraction<br/>pdfplumber, OCR fallback:<br/>Nemotron · NVIDIA NIM · Tesseract"]
        OCR --> SEG["Segment into paragraphs"]
    end

    SEG --> QRY["Query"]
    CHAT["Chatbot question"] --> QRY
    QRY --> LEX["Lexical leg"]
    QRY --> DEN["Dense legs"]
    FTS -.-> LEX
    QD -.-> DEN
    LEX --> RRF["Reciprocal Rank Fusion"]
    DEN --> RRF
    RRF --> PIN["Citation pins · as-of filter<br/>citation-graph backfill"]
    CGR -.-> PIN
    PIN --> RR["Cross-encoder rerank<br/>CE ⊕ fused-rank blend"]
    RR --> SLOT["Slot composition<br/>guidance / judgment caps"]
    SLOT --> LLM["LLM via OpenAI-compatible API<br/>self-hosted vLLM or hosted"]
    LLM --> OUT["Remark or answer with citations<br/>restricted to retrieved references"]
    OUT --> HUM["Auditor accepts / edits / regenerates"]
    HUM --> PDF["Reviewed PDF + audit trail"]
```

**Key design decisions** (full rationale in [`idea.txt`](idea.txt) and the [system architecture review](2026-06-24-System-Architecture-Review.md)):

- **Graph-lite, not full Graph RAG.** Legal citations are explicit and regex-parseable, so relationships live in a SQLite `citation_edges` table. No LLM entity extraction is needed.
- **Typed dense lanes.** Judgment chunks are ~84% of the corpus. They get their own dense lane, candidate quota and slot cap, plus a similarity-margin "judgment lead", so case law doesn't bury the controlling statute.
- **Embedding decoupled from ingest.** Chunking, metadata and citation edges run locally and cheaply. The `bge-m3` pass runs offline on a GPU and is re-imported into Qdrant.
- **Provider seams.** The embedder, lexical index, vector index, reranker, generator and OCR are each swappable from `.env` (`backend/app/providers/`).

## Features

- **AI Remarks workflow** (`/remarks`): upload a PDF and the remarks generate concurrently. Each paragraph shows its remark with the GST reference beside it. You can accept, edit (auto-saved), regenerate, flag or reopen any paragraph, then submit to export a ReportLab PDF with a full audit trail.
- **Per-case context**: attach extra PDFs to a case so their chunks join retrieval for that review only.
- **GST Chatbot** (`/chat`): answers stream over SSE. A similarity gate decides whether to ground the answer in retrieved context (citing only retrieved labels) or to answer generally and show a "no match" note. It has Fast and Thinking modes plus saved, exportable conversation history.
- **Reference lookup**: each cited reference expands to its source passages with page numbers, scoped to the law in force for the audit period. The V2 API can also serve the original source PDF opened at the right page with the passage highlighted (PyMuPDF).
- **Point-in-time retrieval**: an as-of date filters out provisions not yet in force, so remarks match the law of the audited period.
- **OCR for scanned memos**: direct text extraction comes first. Scanned or multi-column pages fall back to Nemotron OCR (self-hosted GPU), NVIDIA NeMo Retriever OCR (hosted) or Tesseract (offline).

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS, TanStack Table, Framer Motion, react-markdown (KaTeX, highlight.js) |
| Backend | FastAPI, Uvicorn, Pydantic Settings |
| Lexical index | SQLite FTS5 (BM25) |
| Vector index | Qdrant (HNSW); `sqlite-vec` fallback for small demo corpora |
| Embeddings | `BAAI/bge-m3` (1024-d); corpus embedded offline on GPU |
| Reranker | `BAAI/bge-reranker-v2-m3` on a remote GPU; `ms-marco-MiniLM-L-6-v2` locally; Cohere and LLM-judge options |
| LLM | vLLM serving `Qwen2.5-14B-Instruct-AWQ` (generation and V2 enrichment), or any OpenAI-compatible API (e.g. Llama-3.3-70B via OpenRouter) |
| PDF / OCR | pdfplumber, pdf2image, Tesseract, NVIDIA Nemotron OCR, PyMuPDF, ReportLab |
| Infra | Docker (Qdrant), GPU services over SSH tunnels |

## Repository layout

```
backend/                 FastAPI app: upload, OCR, segmentation, remarks, chatbot, V1 retriever,
                         provider seams; scripts/ for ingest, embedding import and eval
frontend/                Next.js UI: landing page, AI Remarks workflow, Chatbot
v2/                      V2 ingest + retrieval package (gstrag): enrichment, typed lanes,
                         reference viewer; mounted at /api/v2 and used by remarks + chat
eval/                    Golden / holdout query sets and per-run benchmark reports
archive_scripts/         One-off GPU-embedding and Qdrant migration scripts
archive_ideas/           Earlier design notes
setup.sh · run.sh        One-time setup · start backend + frontend
start_gpu_services.sh    Launch GPU reranker, vLLM and OCR, then tunnel them to localhost
2026-*.md · idea.txt     Thesis draft, architecture review, future ideas, task log
```

## Quickstart

**Prerequisites:** macOS with Homebrew (used by `setup.sh`), Node.js/npm, and Docker for Qdrant.
The legal corpus (bare-law PDF, `dataset/`, `circulars/`, `cases/`) is **not committed**, because Taxmann content is proprietary. Place your own copies at the repo root.

```bash
git clone https://github.com/Mayankmalhotra772/gst-audit-review.git
cd gst-audit-review
./setup.sh    # python@3.12, tesseract, poppler; backend venv; npm install; sample PDFs; initial index
```

The frontend is protected by HTTP Basic Auth. Set your own `BASIC_AUTH_USER` and `BASIC_AUTH_PASS` in `frontend/.env.local`.

### Mode A: Local app with remote GPU acceleration

The LLM, reranker and OCR run on a GPU node. The app, SQLite and Qdrant run locally.

```bash
cp .env.gpu.example .env.gpu   # SSH key path, jump host, GPU node, remote project dir (gitignored)
./start_gpu_services.sh        # starts local Qdrant if needed, launches the GPU services and
                               # tunnels them to localhost:8080 (reranker), :8001 (vLLM), :8002 (OCR)
./run.sh                       # in a second terminal
```

### Mode B: Local only, no GPU

This mode uses local embeddings, the MiniLM reranker and Tesseract OCR. Remarks use whichever OpenAI-compatible LLM is configured in `backend/.env`.

```bash
docker run -d --name qdrant -p 6333:6333 -v "$PWD/qdrant_storage:/qdrant/storage" qdrant/qdrant
./run.sh
```

Frontend: <http://localhost:3000> · Backend: <http://localhost:8000> (OpenAPI docs at `/docs`)

<details>
<summary><b>Manual run (two terminals)</b></summary>

```bash
# Terminal 1: backend
cd backend && source .venv/bin/activate
uvicorn app.main:app --port 8000 --reload

# Terminal 2: frontend
cd frontend && npm run dev
```
</details>

<details>
<summary><b>Ingest the corpus</b></summary>

```bash
cd backend && source .venv/bin/activate

# Statute / commentary / circulars (PDF → chunks → FTS + vectors)
python scripts/ingest_gst.py

# Judgment HTML (offline GPU embed flow)
python scripts/t3_pilot_ingest.py --limit 1000     # parse + chunk + edges + metadata
python scripts/t3_export_embed_texts.py            # export pending rows → JSONL
#   → GPU box: bge-m3 embed JSONL → vectors JSONL
python scripts/t3_import_vectors.py                # import + alignment check
python scripts/t8_qdrant_import.py                 # load vectors into Qdrant
```

The V2 pipeline (statute → guidance → judgments → enrichment → embeddings) has its own runbook in [`v2/README.md`](v2/README.md).
</details>

<details>
<summary><b>Configuration (<code>backend/.env</code>)</b></summary>

| Key | Notes |
|---|---|
| `OPENROUTER_*` / `GENERATOR_*` | Remark LLM (any OpenAI-compatible endpoint). A vLLM tunnel on `:8001` is auto-detected. |
| `EMBED_MODEL` / `EMBED_DIM` | `BAAI/bge-m3` / `1024` |
| `VECTOR_INDEX` | `qdrant` (full corpus) or `sqlite_vec` (demo) |
| `QDRANT_URL` / `QDRANT_COLLECTION` | e.g. `http://localhost:6333` / `gst_chunks` |
| `RERANKER_KIND` | `cross_encoder` (default), `cohere` or `llm` |
| `RERANKER_REMOTE_URL` | When set, scoring is delegated to the GPU reranker; when unset, the local MiniLM is used |
| `OCR_PROVIDER` | `tesseract` (offline), `nvidia` (hosted) or `nemotron` (GPU server, see `NEMOTRON_OCR_URL`) |
| `TOP_K`, `CHUNK_SIZE`, `CHUNK_OVERLAP` | RAG parameters |

Locked retrieval knobs (`bge_w2.25`): `JUDG_VEC_POOL=100`, `JUDG_LEAD_MARGIN=0.05`, `CE_BLEND=1`, `CE_W=2.25`, `DROP_JUDGMENTS=0`. V2 settings use the `V2_` prefix in `v2/.env`, and its locked values are code defaults in `v2/gstrag/config.py`.
</details>

<details>
<summary><b>Key API endpoints</b></summary>

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/documents` | Upload, extract and segment |
| `POST` | `/api/documents/{id}/generate` | Generate remarks for all paragraphs |
| `PATCH` | `/api/paragraphs/{id}` | Edit a remark or reference (auto-save) |
| `POST` | `/api/paragraphs/{id}/accept` · `/regenerate` | Accept or regenerate one remark |
| `POST` | `/api/documents/{id}/submit` | Finalize and render the reviewed PDF |
| `GET` | `/api/documents/{id}/export` · `/audit` | Download the PDF · audit trail |
| `POST` | `/api/chat/stream` | Chatbot answer stream (SSE) |
| `GET` | `/api/rag/reference?ref=` | Source passages for a cited reference |
| `GET` | `/api/v2/search?q=` | Inspect V2 retrieval |
| `GET` | `/api/v2/reference/{chunk_id}/pdf` | Source PDF with the passage highlighted |
</details>

## Evaluation

Two query sets gate every change:

- **Golden** (`eval/golden.json`, 133 queries): dev and regression set covering exact citations, notifications, date-sensitive, semantic, paraphrased and judgment queries.
- **Holdout** (`eval/holdout.json`, 45 queries): production-shaped queries (full audit paragraphs, `u/s` citation style, rupee amounts). It is used only as a gate and is never tuned against.

| Metric | V1 locked · golden | V1 locked · holdout | V2 + child vectors · golden | V2 + child vectors · holdout |
|---|:---:|:---:|:---:|:---:|
| Recall@1 | 0.647 | 0.467 | 0.617 | 0.467 |
| Recall@5 | **0.925** | 0.711 | 0.895 | 0.711 |
| Recall@10 | **0.962** | 0.711 | 0.940 | 0.778 |
| MRR | **0.764** | 0.573 | 0.733 | 0.581 |
| nDCG@5 | **0.801** | 0.608 | 0.769 | 0.609 |

<sub>Sources: V1 = <code>eval/retitle_cont_golden_results.md</code> / <code>eval/retitle_cont_holdout_results.md</code> (cross-encoder mode). V2 = <code>eval/v2_children_results.json</code>.</sub>

- **By category (V1 locked):** exact-citation R@5 **1.000** · semantic **0.947** · paraphrased **0.800** · holdout vocabulary-gap **0.875** · holdout multi-provision **1.000**.
- **V2 expanded suite** (50 queries, `eval/v2_expanded_results.json`): CBIC guidance queries reach **R@5 0.929**.
- **Latency:** about 1.1 s per query with the remote-GPU reranker.
- **Known gap:** holdout judgment probes score 0.000. They describe generic fact patterns that many cases satisfy, and the set expects one exact case. The planned fix is a precedent-pair eval set, not a retrieval change.

```bash
cd backend && source .venv/bin/activate
VECTOR_INDEX=qdrant python scripts/run_eval.py --tag mytag                                  # golden
VECTOR_INDEX=qdrant python scripts/run_eval.py --tag mytag_holdout --golden ../eval/holdout.json
```

## Ongoing work (`dev` branch)

The [`dev`](https://github.com/Mayankmalhotra772/gst-audit-review/tree/dev) branch carries work not yet merged here. It adds a **V3 pipeline** (`v3/`) with a versioned statute hierarchy and amendment tracking, and LLM enrichment with **Qwen3.6-27B-FP8** served by vLLM on an H100 using 48 concurrent workers. It also adds a standalone **document-OCR viewer** (`ocr-project/`).

## Further reading

- [`2026-07-02-Thesis.md`](2026-07-02-Thesis.md): research problem, contributions, evaluation and the V1 → V2 comparison
- [`2026-06-24-System-Architecture-Review.md`](2026-06-24-System-Architecture-Review.md): full system design document
- [`2026-07-02-Future-Ideas.md`](2026-07-02-Future-Ideas.md): prioritized future work
- [`idea.txt`](idea.txt): architecture rationale and per-task development log
- [`v2/README.md`](v2/README.md): V2 pipeline runbook
