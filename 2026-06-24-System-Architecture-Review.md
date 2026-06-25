# GST Audit-Response Review System — Principal Architecture Review

**System Design Document (SDD) · Reverse-Engineered from Source**

| Field | Value |
|---|---|
| System | GST Audit-Response Review — RAG-Grounded Remark Generation |
| Document type | Staff/Principal-level System Design & Architecture Review |
| Review date | 2026-06-24 |
| Repository root | `gst-audit-review/` |
| Backend | FastAPI (Python 3.11), `backend/app/` (≈4,900 LOC across the app package) |
| Frontend | Next.js 15 / TypeScript, `frontend/` |
| Method | Full source read of every router, service, provider, RAG module, ingest script, schema, prompt, and deployment artifact. No assumptions; every claim below is traceable to a file. |

> **Reading note.** This is not a conventional flat-RAG system. It runs **four independent ingestion pipelines** (statute, guidance, judgment-HTML, per-case context) feeding **one hybrid retriever** that is itself composed of independently-tunable lanes (lexical, statute-dense, judgment-dense, citation-pin, citation-graph). Embedding is deliberately **decoupled** from ingestion and runs offline on GPU. The document treats each of these as a first-class subsystem and never merges them.

---

## 1. Executive Summary

The system reviews **GST audit-response documents**. An auditor uploads an audit-response PDF; the system extracts text (with OCR fallback), segments it into reviewable paragraphs, and — for each paragraph — runs a **hybrid retrieval-augmented generation (RAG)** pass over a corpus of GST statute, rules, circulars/instructions/guidelines, and ~17,662 Taxmann case-law judgments. A hosted large language model then writes a **grounded review remark** that cites a specific section, rule, circular, instruction, or court judgment, constrained to citations that were actually retrieved. The auditor edits, accepts, flags, or regenerates each remark, and on submit the system renders a finalized **reviewed PDF** with a full audit trail.

The engineering centre of gravity is the **retrieval stack**, not the LLM. The LLM is a single hosted call per paragraph; everything that determines answer quality — lexical BM25, dense vectors, reciprocal-rank fusion, typed dense lanes, a regex citation graph, query-citation pinning, cross-encoder reranking with a rank blend, and deterministic slot composition — runs in-process and is gated against two evaluation sets on every change.

Five architectural decisions define the system:

1. **Hybrid flat retrieval, not full Graph RAG.** Legal citations are explicit and regex-parseable, so relationships live in a `citation_edges` SQLite table ("graph-lite") rather than an LLM-extracted knowledge graph.
2. **Provider seams everywhere.** Embedder, lexical index, vector index, reranker, generator, summarizer, and OCR are each abstracted behind a swappable interface resolved from configuration, so the demo stack (local models, free-tier hosted APIs) and the production stack (on-prem GPU box over SSH tunnels) differ only by `.env`.
3. **Vectors decoupled from ingest.** Chunking, classification, metadata, and citation-edge extraction run locally and cheaply; the bge-m3 embedding pass runs offline on a GPU and is re-imported. Qdrant (HNSW) serves the dense leg at corpus scale; sqlite-vec is a demo fallback.
4. **Judgments are isolated.** 52k judgment chunks (≈84% of the corpus) would otherwise flood statute retrieval, so case law gets its own dense lane, its own candidate quota, a similarity-margin "judgment lead" decision, and a hard slot cap.
5. **State stays in SQLite.** Sections, FTS5 lexical index, citation graph, document/paragraph/audit application state, and the incremental-ingest source registry all live in one SQLite database; only the dense vectors live outside it (Qdrant).

---

## 2. System Context

### 2.1 Personas & external actors

| Actor | Role | Interaction |
|---|---|---|
| **Auditor / Reviewer** | GST audit officer | Uploads audit-response PDFs, triggers remark generation, edits/accepts/flags remarks, submits final review, downloads reviewed PDF. |
| **Knowledge-base maintainer** | Engineer / analyst | Runs ingestion of statute, guidance, and judgment corpora; runs the offline embedding pipeline; tunes retrieval knobs against the eval gate. |
| **Generator LLM** | Hosted/remote model | Writes grounded remarks (Llama-3.x 70B via NVIDIA NIM / Groq, or Qwen2.5-14B via on-prem vLLM). |
| **Summarizer LLM** | Hosted model | Writes per-chunk retrieval summaries at ingest (Cerebras / Google AI Studio Gemma in demo). |
| **Reranker GPU service** | Remote vLLM/HTTP service | Scores (query, candidate) pairs with `bge-reranker-v2-m3`. |
| **OCR service** | Local Tesseract / hosted NVIDIA / on-prem Nemotron | Extracts text from scanned/garbled PDF pages. |

### 2.2 System context diagram

```mermaid
flowchart TB
    subgraph Client["Browser (Auditor)"]
        UI["Next.js 15 UI<br/>upload · review table · ref popups · export"]
    end

    subgraph App["Application Tier — FastAPI (app.main)"]
        RDOC["/api/documents/*"]
        RPAR["/api/paragraphs/*"]
        RRAG["/api/rag/*"]
        HEALTH["/api/health"]
    end

    subgraph Core["In-process Core"]
        EXTRACT["PDF Extract + OCR"]
        SEG["Segmenter"]
        RET["Hybrid Retriever"]
        REM["Remark Service"]
        EXP["PDF Export (ReportLab)"]
    end

    subgraph Stores["Storage"]
        SQLITE[("SQLite app.db<br/>sections · FTS5 · citation graph · app state")]
        QDRANT[("Qdrant<br/>dense vectors (HNSW)")]
        FS[("Filesystem<br/>uploads · exports")]
    end

    subgraph External["External / Remote Services"]
        GEN["Generator LLM<br/>(NIM / Groq / vLLM)"]
        RR["Reranker GPU<br/>(bge-reranker-v2-m3)"]
        SUMM["Summarizer LLM"]
        OCRS["OCR (Tesseract / NVIDIA / Nemotron)"]
    end

    UI -->|HTTPS / JSON · multipart| App
    App --> Core
    EXTRACT --> OCRS
    RET --> SQLITE
    RET --> QDRANT
    RET --> RR
    REM --> RET
    REM --> GEN
    EXTRACT --> FS
    EXP --> FS
    Core --> SQLITE
    App -. ingest .-> SUMM
```

---

## 3. Technology Stack — Full Inventory

| Layer | Technology | Source of truth |
|---|---|---|
| Frontend | Next.js 15, TypeScript, Tailwind CSS, shadcn-style UI, TanStack Table, Framer Motion | `frontend/` |
| Frontend↔API | `fetch` through Next rewrite proxy to FastAPI | `frontend/lib/api.ts`, `next.config.mjs` |
| API framework | FastAPI + Uvicorn, CORS middleware | `app/main.py` |
| Config | pydantic-settings + python-dotenv, role-based provider properties | `app/config.py` |
| Embeddings | `BAAI/bge-m3` (1024-dim, 8192-ctx); demo default `bge-small-en-v1.5` (384-dim); query embed local (CPU/MPS), corpus embed offline GPU | `config.py`, `providers/embeddings/` |
| Vector index | Qdrant (HNSW, COSINE) at scale; `sqlite-vec` (brute-force) demo fallback | `providers/index/qdrant.py`, `sqlite_vec.py` |
| Lexical index | SQLite FTS5 (BM25), external-content over `gst_sections` | `providers/index/fts5.py`, `db.py` |
| Reranker | `BAAI/bge-reranker-v2-m3` on remote GPU (HTTP); `ms-marco-MiniLM-L-6-v2` local fallback; CE⊕fused rank blend | `providers/rerank/cross_encoder.py`, `rag/retriever.py` |
| Generator LLM | Llama-3.x 70B (NVIDIA NIM / Groq) or Qwen2.5-14B-Instruct-AWQ (on-prem vLLM), OpenAI-compatible | `providers/generate/openai_compat.py`, `providers/registry.py` |
| Summarizer LLM | Cerebras `gpt-oss-120b` / Google AI Studio Gemma (demo) | `config.py`, `rag/ingest.py` |
| Citation graph | `citation_edges` + `judgment_meta` (SQLite), regex extraction | `rag/citations.py` |
| PDF / OCR | pdfplumber, pdf2image, pytesseract, NVIDIA Nemotron OCR, ReportLab | `services/pdf_extract.py`, `ocr_*.py`, `export_pdf.py` |
| Persistence | SQLite (`backend/data/app.db`) + filesystem + Qdrant (`qdrant_storage/`) | `db.py`, `config.py` |
| Judgment parse | stdlib HTML strip + regex (zero LLM) | `rag/judgments_html.py` |
| Orchestration (bulk gen) | `ThreadPoolExecutor`, FastAPI `BackgroundTasks` | `routers/documents.py` |
| Deployment | Slurm GPU node, tmux, SSH tunnels, Cloudflare tunnel, Docker (Qdrant) | `deployment_runbook.md`, `start_gpu_services.sh` |

**Provider abstraction.** `app/providers/registry.py` exposes `get_embedder`, `get_lexical_index`, `get_vector_index`, `get_generator`, `get_summarizer`, `get_reranker`, each `@lru_cache(maxsize=1)` singletons resolved from `settings`. This is the seam that lets the same code run the demo and production stacks.

---

## 4. Overall Architecture

The runtime is a three-tier application (UI → API → core services) over a polyglot persistence layer (SQLite + Qdrant + filesystem), with all heavy ML work pushed either to in-process local models or to remote/hosted services reached through provider seams. There are two distinct operational planes that share the same storage:

- **Serving plane** — request/response: upload, segment, retrieve, generate, edit, submit, export.
- **Ingestion plane** — batch/offline: parse corpora, classify, chunk, build citation graph, summarize, export embed texts, embed on GPU, import vectors.

```mermaid
flowchart TB
    subgraph FE["Presentation Tier"]
        direction LR
        UZ["UploadZone"]
        RT["ReviewTable / ReviewRow"]
        REF["GstReferenceCell (ref popups)"]
        PT["ProgressTracker (poll)"]
    end

    subgraph API["API Tier — FastAPI routers"]
        direction LR
        DOCR["documents.py"]
        PARR["paragraphs.py"]
        RAGR["rag.py"]
    end

    subgraph SVC["Service / Core Tier"]
        direction TB
        PX["pdf_extract.py<br/>(pdfplumber + OCR)"]
        SG["segment.py"]
        RM["remarks.py<br/>(prompt + citation binding)"]
        EXP["export_pdf.py"]
        ING["rag/ingest.py<br/>(4 pipelines)"]
        JH["rag/judgments_html.py"]
        CIT["rag/citations.py<br/>(graph-lite)"]
        RET["rag/retriever.py<br/>(hybrid + lanes)"]
        ST["rag/store.py<br/>(section store + index helpers)"]
    end

    subgraph PROV["Provider Tier (swappable)"]
        direction LR
        EMB["embedder<br/>local/voyage"]
        LEX["lexical<br/>fts5"]
        VEC["vector<br/>qdrant/sqlite_vec"]
        RR["reranker<br/>cross_encoder/cohere/llm"]
        GEN["generator<br/>openai_compat"]
        SUM["summarizer"]
    end

    subgraph DATA["Persistence Tier"]
        DB[("SQLite app.db")]
        QD[("Qdrant")]
        FS[("uploads/ · exports/")]
    end

    FE --> API
    DOCR --> PX --> SG
    DOCR --> RM
    PARR --> RM
    RAGR --> RET
    RAGR --> ING
    RM --> RET
    RET --> LEX & VEC & RR & EMB
    RM --> GEN
    ING --> JH & CIT & ST & SUM & EMB
    ST --> DB
    LEX --> DB
    VEC --> QD
    PX --> FS
    EXP --> FS
    DOCR --> EXP
```

### 4.1 Request/response lifecycle (serving plane, high level)

1. **Upload** → store PDF on disk → extract text (OCR fallback) → segment into paragraphs → persist document + paragraphs (status `ready`).
2. **Generate** → fan out paragraphs across a thread pool → per paragraph: hybrid retrieve → build prompt with allowed-references whitelist → LLM completion → deterministic citation binding → persist remark (status stays `pending`).
3. **Review** → auditor edits (`PATCH`, auto-save), accepts, flags ("report"), or regenerates individual paragraphs.
4. **Submit** → guard that no paragraph is `pending` → render reviewed PDF → mark document `reviewed` → expose export download.

Every state transition writes an `audit_events` row.

---

## 5. Component Inventory

Every module in the application package, its responsibility, and its dependencies. This is the "rebuild-from-scratch" map.

### 5.1 Entry / cross-cutting

| Module | Responsibility | Key dependencies |
|---|---|---|
| `app/main.py` | FastAPI app, CORS, startup `init_db()`, `/api/health`, router mounting | config, db, routers, registry |
| `app/config.py` | `Settings` (pydantic) + role-based provider resolution properties; path properties; `.env` loading with `override=False` | pydantic-settings, dotenv |
| `app/db.py` | SQLite connection factory, schema DDL, additive migrations, FTS5/vec0 virtual-table creation, sqlite-vec extension loading, `log_event` | sqlite3, sqlite_vec, citations.ensure_schema |
| `app/repo.py` | Data-access for documents/paragraphs/audit; status counts; `doc_as_of_date` | db |

### 5.2 Routers (API surface)

| Module | Endpoints | Notes |
|---|---|---|
| `routers/documents.py` | `POST/GET /api/documents`, `/{id}`, `/{id}/generate`, `/{id}/submit`, `/{id}/export`, `/{id}/audit`, `/{id}/context` (CRUD), `DELETE /{id}` | Bulk generation runs as a `BackgroundTask` over a `ThreadPoolExecutor`. |
| `routers/paragraphs.py` | `PATCH /{id}`, `/{id}/accept`, `/{id}/report`, `/{id}/reopen`, `/{id}/regenerate` | Edits are attributed `source="auditor"`; regenerate re-runs RAG for one paragraph. |
| `routers/rag.py` | `GET /status`, `POST /ingest`, `GET /search`, `GET /reference` | `/reference` resolves a citation label to passages (exact → base → body → BM25 fallback), splitting compound refs. |

### 5.3 Services

| Module | Responsibility | Failure handling |
|---|---|---|
| `services/pdf_extract.py` | pdfplumber text extraction; per-page "bad text" detection (too sparse / mashed token) → OCR fallback; de-hyphenation + whitespace normalization; reports method `text`/`ocr`/`mixed` | OCR exceptions are swallowed; falls back to whatever text exists rather than failing the upload. |
| `services/ocr_nvidia.py`, `ocr_nemotron.py` | Hosted NVIDIA OCR and local GPU Nemotron OCR backends | Each is tried in order; Tesseract is the final offline fallback. |
| `services/segment.py` | Split extracted text into review-sized paragraphs using structural cues (Observation/Reply/Point/Para headings) + sentence grouping with abbreviation protection | Always returns at least the raw paragraphs; never empty when text present. |
| `services/remarks.py` | Orchestrates retrieve → prompt → LLM → JSON parse → **deterministic citation binding** with anti-hallucination guards | Retrieval failure → empty hits; LLM failure → safe placeholder remark; never returns blank remark. |
| `services/export_pdf.py` | ReportLab table render of (paragraph, remark, reference) with flagged-row styling | — |

### 5.4 RAG core

| Module | Responsibility |
|---|---|
| `rag/ingest.py` | The four ingestion pipelines + offline-embed helpers + summarization + incremental source registry. 1,031 LOC; the largest module. |
| `rag/judgments_html.py` | Taxmann judgment HTML → headnote/order chunks + `judgment_meta`. Stdlib + regex only, zero LLM. |
| `rag/citations.py` | Regex citation extraction → `citation_edges`; statute/guidance/case resolution maps; in-degree (PageRank proxy); reverse-hop `judgments_citing`; unresolved-edge gap report. |
| `rag/store.py` | `gst_sections` CRUD; FTS5 rebuild; sqlite-vec primary + child (multi-vector) upserts; scope lifecycle (per-case context delete); reference lookup (`get_by_reference`). |
| `rag/retriever.py` | The hybrid retriever: lexical + typed dense lanes → RRF → citation pin → dedupe → statute CE-rerank + blend → judgment lane + similarity-margin lead → slot composition. |

### 5.5 Providers (swappable seams)

| Seam | Implementations | Selected by |
|---|---|---|
| Embedder | `local_embedder` (sentence-transformers), `voyage_embedder` | `EMBEDDER` |
| Lexical index | `fts5` | `LEXICAL_INDEX` |
| Vector index | `qdrant`, `sqlite_vec` | `VECTOR_INDEX` |
| Reranker | `cross_encoder` (local or remote-GPU HTTP), `cohere`, `llm` | `RERANKER_KIND` |
| Generator | `openai_compat` | role-based resolution + local-vLLM autodetect |
| Summarizer | `openai_compat` | role-based resolution |

---

## 6. Data Model & Storage Layers

### 6.1 Storage map

| Store | What lives here | Why |
|---|---|---|
| **SQLite `backend/data/app.db`** | `gst_sections` (the chunk store), `gst_fts` (FTS5), `gst_vec` + `gst_vec_map` (sqlite-vec, demo), `citation_edges`, `judgment_meta`, `law_sources` (ingest registry), `documents`, `paragraphs`, `audit_events` | One transactional store keeps sections, lexical index, citation graph, and app state consistent — no cross-store drift. |
| **Qdrant `qdrant_storage/`** | Collection `gst_chunks`: dense vectors (1024-dim, COSINE), point_id == section id, payload `{section_id, doc_type}` | sqlite-vec's brute-force scan does not survive ~150k × 1024-dim; HNSW gives bounded latency. `doc_type` payload index powers typed lanes. |
| **Filesystem `backend/data/`** | `uploads/` (raw + context PDFs), `exports/` (reviewed PDFs), `embed_texts*.jsonl` / `embed_vectors*.jsonl` (offline embed handoff), `excluded_section_ids.json` (corpus-hygiene exclusion) | Binary artifacts and offline-pipeline interchange. |

### 6.2 Core schema (from `db.py` + `citations.py` DDL)

```mermaid
erDiagram
    gst_sections ||--o{ citation_edges : "src_node_id"
    gst_sections ||--o| judgment_meta : "node_id"
    gst_sections ||--o{ gst_vec_map : "section_id"
    law_sources ||--o{ gst_sections : "source (filename)"
    documents ||--o{ paragraphs : "document_id"
    documents ||--o{ audit_events : "document_id"
    paragraphs ||--o{ audit_events : "paragraph_id"

    gst_sections {
        int id PK
        text node_id
        int version
        text title
        text parent_node_id
        text level
        int page_num
        text text
        text source
        text doc_type "act|rule|schedule|circular|instruction|guideline|judgment|case_context"
        text scope "global | doc:{id}"
        text summary
        text expansion_text "doc2query"
        text effective_from
        text effective_to
        int superseded_by
        text notification_ref "judgment neutral citation / NTF ref"
    }
    law_sources {
        int id PK
        text filename
        text sha256
        text doc_type
        text effective_from
        int generation
        int sections
        text ingested_at
    }
    citation_edges {
        int id PK
        text src_node_id
        text src_doc_type
        text edge_type "cites_section|rule|circular|notification|instruction|case"
        text target_key "normalized e.g. CGST:S:17"
        text target_node_id "resolved, nullable"
        real weight "mention count"
        text span
    }
    judgment_meta {
        text node_id PK
        text neutral_citation
        text court
        int court_level "0 SC .. 3 AAR"
        text bench_state
        text decision_date
        text outcome
        int in_degree "citations from other judgments"
    }
    documents {
        int id PK
        text original_name
        text stored_name
        text extraction_method
        int page_count
        text status "processing|ready|reviewed"
        text export_path
        text tax_period_start
        text tax_period_end
    }
    paragraphs {
        int id PK
        int document_id FK
        int idx
        text original_text
        text remark
        text gst_reference
        text status "pending|accepted|reported"
        text report_note
    }
    audit_events {
        int id PK
        int document_id FK
        int paragraph_id FK
        text action
        text detail
        text created_at
    }
```

### 6.3 Multi-vector model (sqlite-vec demo path)

A section gets **one primary vector** at `gst_vec.rowid == gst_sections.id`, plus **body-window child vectors** at `rowid >= CHILD_VEC_BASE (10,000,000)`, mapped back to their parent via `gst_vec_map`. This keeps long provisions retrievable on tail content past the primary's ~1,500-char head. At search time both primary and child hits collapse to the best score per parent section. In Qdrant the same idea is expressed as multiple points sharing a `section_id` payload, collapsed in `QdrantIndex.search`.

### 6.4 Versioning & as-of correctness

`gst_sections` is **temporally versioned**: `(node_id, version)` is unique; `effective_from`/`effective_to` bound each version's in-force window; `superseded_by` links replacements. Retrieval filters candidates by `_in_force(section, as_of_date)` where `as_of_date` is the audit's **tax-period end** (`documents.tax_period_end`). This is what lets a FY 2021-22 audit be reviewed against the law **as it stood in 2021-22**, not today's law. ISO date strings compare correctly lexicographically, so the filter is a plain string comparison.

### 6.5 Incremental-ingest registry

`law_sources` records `(filename, sha256, doc_type, effective_from, generation, sections)`. On re-ingest: unchanged files (hash match) are skipped; changed files create a new `generation` and the previous generation's in-force rows are closed (`effective_to = day before new effective_from`); new files are added. This gives idempotent, hash-skipping incremental ingest with temporal succession.

---

## 7. Ingestion Architecture (Overview)

Ingestion is **not one pipeline**. A single dispatcher (`_classify_source` / `_parse_one`) routes each source to one of four parse strategies based on content, not just filename. They share downstream stages (store → citation edges → summarize → index) but differ fundamentally in parsing, chunking, metadata, and where embedding happens. The four pipelines:

| # | Pipeline | Input | Parser | Chunking | LLM at ingest? | Embedding |
|---|---|---|---|---|---|---|
| A | **Statute (Act/Rule/Schedule)** | bare-law + commentary PDFs | `pdfplumber` + `HEADING_RE` section split | whole-section anchoring (1 chunk/provision) + body-window children | summarizer (optional) | inline (sqlite-vec) or offline (Qdrant) |
| B | **Guidance (circular/instruction/guideline/notification)** | CBIC PDFs | `pdfplumber` + size-bounded chunking (no heading split) | `_chunk_unstructured` ~900c | summarizer (optional) | same as A |
| C | **Judgment (case law)** | Taxmann HTML (`cases/`) | stdlib HTML strip + regex (`judgments_html`) | headnote chunk + ~2,400c order windows | **none (headnote is the summary)** | **offline GPU only** |
| D | **Per-case context** | auditor-uploaded PDF | reuses A/B parser | as A/B | no | inline (scoped) |

```mermaid
flowchart TB
    START["Source file"] --> CLASS{"_classify_source<br/>(content-aware)"}
    CLASS -->|"taxmann masthead /<br/>party-vs-party + forum"| J["Pipeline C: Judgment"]
    CLASS -->|"circular/guideline/<br/>notification name or head"| G["Pipeline B: Guidance"]
    CLASS -->|"'GST Act/Rules' head /<br/>≥15 Section/Rule headings"| S["Pipeline A: Statute"]
    CLASS -->|"scope = doc:{id}"| CTX["Pipeline D: Context"]

    S --> CHUNK["chunk + scope node_ids"]
    G --> CHUNK
    J --> JCHUNK["headnote + order windows"]
    CTX --> CHUNK

    CHUNK --> STORE[("upsert gst_sections")]
    JCHUNK --> STORE
    STORE --> EDGES["citation edge extraction<br/>(guidance + judgment only)"]
    EDGES --> SUMM["summarize (optional)"]
    SUMM --> IDX["build indexes:<br/>FTS5 rebuild + embed"]
    IDX --> RESOLVE["resolve_targets +<br/>refresh_in_degree"]
```

### 7.0 Classification dispatcher (`_classify_source`)

Classification reads the **parsed text**, not just the filename, so a misnamed file still routes correctly. Order of decision (first match wins), from `ingest.py`:

1. `_looks_like_judgment(name, body)` — filename judgment tokens, OR a Taxmann neutral citation in the first 600 chars, OR a `<party> v. <party>` cause-title near the top **plus** a named forum (High Court / Supreme Court / AAR). Two structural signals are required so a statute that merely says "respondent" once is not misread.
2. Filename contains `circular` / `guideline` / `notification` (guidance names win over content heuristics, because guidance quotes the title of the rule it interprets and would otherwise be misclassified as a rule).
3. Title-block says "GST Rules" / "Rules, 20xx" → `rule`; says "GST Act" / starts `gst-acts` / `bare-law` / has ≥15 Section+Rule headings → `act` or `rule` (whichever heading type dominates).
4. Else `instruction` (default guidance).

`effective_from` is derived in parallel: judgment decision-date for case law; filename date parsing for guidance (conservative — ambiguous tokens rejected to avoid corrupting as-of filtering); `GST_START` (2017-07-01) for canonical standing law.

---

## 8. Pipeline A — Statute (Act / Rule / Schedule)

### 8.1 Purpose
Convert the GST bare-law book and commentary PDFs into clean, citable, retrievable provision chunks — one chunk per Section/Rule so a section-level query hits the whole provision, never a stray sub-clause fragment.

### 8.2 Data flow & stages

```mermaid
flowchart LR
    A["GST bare-law PDF"] --> B["pdfplumber page extract<br/>(build page_map for page_num)"]
    B --> C["_clean: de-hyphenate, collapse ws"]
    C --> D["HEADING_RE split:<br/>Section/Rule/Chapter/Schedule"]
    D --> E["build Chapter→Section/Rule tree<br/>(parent_node_id links)"]
    E --> F["_chunk_section:<br/>whole-section anchor"]
    F --> G["_scope_node_ids:<br/>src+gen+pos unique ids"]
    G --> H[("upsert gst_sections<br/>doc_type=act/rule")]
    H --> I["citation edges (none — statute is edge TARGET)"]
    H --> J["_generate_summaries (optional)"]
    J --> K["_build_indexes:<br/>FTS5 rebuild + primary + child vectors"]
```

### 8.3 Key processing decisions
- **Heading regex deliberately narrow.** Only real `Section N` / `Rule N` / `Chapter` / `Schedule` headings (optionally bullet-prefixed for Taxmann exports). The old bare-number branch (`9. Levy...`) was removed because it mis-captured amendment footnotes and table rows as fake provisions — the #1 retrieval-noise source.
- **Whole-section anchoring.** `_SECTION_MAX = 100,000` effectively never splits a provision; sub-sections, provisos, explanations, and footnotes stay in one chunk → one clean citation, no `(cont. N)` fragments competing in the pool. Long-section recall is restored by multi-vector embedding, not by splitting.
- **Globally-unique node_ids.** `_scope_node_ids` namespaces by `source + generation + position` because distinct provisions share headings across files, within one file (the bare-law book holds CGST+IGST+UTGST+Cess), and across re-ingested generations.
- **Summary as retrieval surface.** The optional LLM summary carries operational vocabulary statute text omits (e.g., "ITC mismatch between GSTR-2B and GSTR-3B", "180-day reversal") so paraphrased audit queries match. The summary prompt forbids inventing section/rule numbers not literally present.

### 8.4 Storage / indexing
`gst_sections` (doc_type act/rule). FTS5 over `(title, summary, text, expansion_text)`. Vectors: primary (`2×title + summary-stripped-of-xref + text[:1500]`) + up to 6 body-window children.

### 8.5 Dependencies
pdfplumber; summarizer LLM (optional, degrades gracefully); embedder (inline sqlite-vec path) or the offline embed scripts (Qdrant path).

### 8.6 Failure points & mitigations
| Failure | Effect | Mitigation |
|---|---|---|
| False headings in a memo (address list "1. Chairman…") | provisions shredded | If captured text < 40% of document, fall back to unstructured chunking. |
| Summarizer unconfigured / rate-limited | chunks have empty summary | Skipped silently; per-chunk paced fallback; retrieval still works on title+text. |
| sqlite-vec extension missing | no inline vectors | Lexical-only retrieval; logged, not fatal. |
| Page-number bleed into title | dirty citation label | Regex strips trailing 1-4 digit page numbers (except for Section/Rule numbers). |

### 8.7 Scalability
~1.2k statute chunks — trivial. FTS5 rebuild is O(corpus) but cheap at this scale. Inline embedding batched at 64.

---

## 9. Pipeline B — Guidance (Circular / Instruction / Guideline / Notification)

### 9.1 Purpose
Ingest CBIC circulars, instructions, guidelines, and notifications as **labeled, size-bounded chunks** — never heading-segmented, because guidance quotes the provisions it interprets and heading-splitting would manufacture fake statute rows (e.g., `Guidelines_on_Rule_86A.pdf` became bogus `Rule 86` chunks).

### 9.2 Data flow & stages

```mermaid
flowchart LR
    A["Guidance PDF"] --> B["pdfplumber extract + _clean"]
    B --> C["_doc_label:<br/>'Instruction No. X' / Subject: / filename"]
    C --> D["_chunk_unstructured ~900c<br/>(paragraph-packed, shared label)"]
    D --> E["_scope_node_ids"]
    E --> F[("upsert gst_sections<br/>doc_type=circular/instruction/guideline/notification")]
    F --> G["store_edges_for_chunks:<br/>extract cites_* edges"]
    G --> H["_generate_summaries (optional)"]
    H --> I["_build_indexes (FTS5 + embed)"]
```

### 9.3 Key decisions
- **Document identity label.** `_doc_label` prefers "Instruction No. 2/1/2020-GST" or a `Subject:` line over the raw filename, so references read like real citations and resolve in the citation graph (`build_guidance_map`).
- **Guidance is a citation SOURCE.** Unlike statute, guidance chunks feed `citation_edges` (`SOURCE_DOC_TYPES = judgment, circular, instruction, guideline`), so a circular that cites Section 16 creates a `cites_section → CGST:S:16` edge.
- **Authority tier 2.** In `_AUTHORITY`, guidance ranks below statute (tier 0) and below judgment/notification (tier 1), and is capped to 2 slots in final composition (`_GUIDANCE_CAP`), because guidance memos are written in the same operational register as audit queries and the cross-encoder over-ranks them.

### 9.4 Failure points
Wrong date parsed from a filename → corrupted as-of gating (mitigated by conservative `_parse_date_from_name`, which rejects ambiguous tokens). Edge extraction failure is caught and never breaks ingest.

---

## 10. Pipeline C — Judgment (Taxmann Case-Law HTML)

This is the largest and most distinctive pipeline: ~17,662 HTML files in `cases/`, ~10.3k GST-only ingested → ~52k chunks, with **zero LLM calls** and **offline-only embedding**.

### 10.1 Purpose
Turn Taxmann judgment HTML exports into headnote + order chunks with rich metadata (court, level, date, outcome, neutral citation) and citation edges, so case law can be retrieved as precedent without flooding statute retrieval.

### 10.2 Data flow & stages

```mermaid
flowchart TB
    A["cases/*.html"] --> B["html_to_text:<br/>strip script/style, tags→newlines, unescape"]
    B --> C{"law_family == 'GST'?"}
    C -->|no| NG["register as non_gst<br/>(hash-skip on re-run)"]
    C -->|yes| D["parse_case (regex):<br/>citation, court, parties, date, outcome"]
    D --> E["headnote chunk (node __hn,<br/>summary EMPTY — text IS dense surface)"]
    D --> F["order_windows ~2,400c<br/>(node __ordN, '(cont. N)' titles)"]
    E --> G{"dup? citation_exists"}
    F --> G
    G -->|dup| DUP["register duplicate, skip"]
    G -->|new| H[("upsert gst_sections doc_type=judgment")]
    H --> I[("INSERT judgment_meta")]
    H --> J["store_edges_for_chunks on FULL text<br/>(headnote = canonical src,<br/>self-citation excluded)"]
    J --> K["rebuild FTS5 (lexical works immediately)"]
    K --> L["resolve_targets + refresh_in_degree"]
    L --> M["pending_vectors count → OFFLINE EMBED"]
```

### 10.3 Key decisions
- **GST-only filter.** The masthead prefix before the first `:` (`GST` vs `CST & VAT`/`ST`/`EXCISE & CUSTOMS`) gates ingestion. Non-GST files are *registered* so re-runs hash-skip them.
- **Headnote is the summary.** The Taxmann headnote (abstract + masthead + facts-HELD) is the densest retrieval surface and is embedded directly — no summarizer call. Order-body windows carry the headnote as their FTS/display summary but are embedded on their own text.
- **De-dup by neutral citation.** `[YYYY] NN taxmann.com NN` is unique per case and OCR-stable, used as the judgment identity key (`notification_ref`) and to skip the same case ingested under another filename.
- **Court level as authority.** `court_level` 0=SC, 1=HC, 2=Tribunal/Appellate, 3=AAR drives precedent ranking in `judgments_citing`.
- **In-degree = cheap PageRank.** `refresh_in_degree` counts how many *other* judgments cite this one — a landmark-ness proxy used to order precedent.
- **Vectors built offline.** `ingest_judgment_htmls` explicitly does **not** embed; it rebuilds FTS immediately (lexical works at once) and prints the pending-vector count. Embedding happens in the offline GPU pipeline (§12).

### 10.4 Failure points
| Failure | Effect | Mitigation |
|---|---|---|
| No Taxmann masthead | parse aborts | `ValueError` → registered as non_gst, skipped on re-run. |
| Malformed HTML | parse error | caught, counted as error, ingest continues. |
| Duplicate case under new filename | redundant chunks | neutral-citation de-dup. |
| 52k judgment chunks flood statute pool | case law buries statute | **handled at retrieval** — typed dense lanes, judgment quota, slot caps (§14). |

### 10.5 Scalability
The defining scale challenge. ~150k × 1024-dim vectors break sqlite-vec brute-force → Qdrant HNSW. Embedding is the bottleneck (T4 GPU ≈ hours for the full corpus), hence the offline decoupling and hash-skip incrementality.

---

## 11. Pipeline D — Per-Case Context PDF

### 11.1 Purpose
Let an auditor attach case-specific PDFs (local regulations, prior correspondence) that participate in retrieval **only for that case**, never polluting the global corpus.

### 11.2 Data flow
`POST /api/documents/{id}/context` → store `ctx_{id}_*.pdf` → `ingest_context_pdf(path, scope="doc:{id}")` → reuse `_parse_one` → node_ids namespaced `{scope}::...` (so a context file that also exists globally cannot collide on `UNIQUE(node_id, version)`) → `doc_type=case_context`, `scope="doc:{id}"`, `effective_from=None` (always in force) → `_build_indexes` (embeds only new chunks).

### 11.3 Retrieval coupling
The retriever's `allowed` scope set is `{"global"} | {scope}` when a scope is passed, so context chunks compete *with* the global corpus but only for their own case. `_compose` never caps case-scoped context (local regulations must not silently lose to central guidance). Deleting a document (`delete_scope`) removes its sections, primary + child vectors, vec map rows, and rebuilds FTS.

---

## 12. Offline Embedding Pipeline (Decoupled Embed)

Embedding is deliberately separated from ingest: chunking/metadata/edges run locally and cheaply; the bge-m3 pass runs on a GPU box and is re-imported. This is its own data pipeline.

```mermaid
flowchart LR
    A[("gst_sections<br/>(rows missing from gst_vec)")] --> B["t3_export_embed_texts.py<br/>recipe: '{title}. {title}. {body[:1500]}'"]
    B --> C["embed_texts.jsonl"]
    C -->|scp to GPU box| D["bge-m3 embed<br/>(normalize_embeddings=True)"]
    D --> E["embed_vectors.jsonl<br/>{id, v[1024]}"]
    E -->|scp back| F{"target index"}
    F -->|sqlite-vec| G["t3_import_vectors.py<br/>(+ alignment check)"]
    F -->|qdrant| H["t8_qdrant_import.py<br/>(point_id=id, payload doc_type)"]
    H --> I[("Qdrant gst_chunks")]
    G --> J[("gst_vec")]
```

**Critical invariant:** the embed recipe in `t3_export_embed_texts.py` (`'{title}. {title}. {body[:1500]}'`, NO summary, NO child vectors — the "phase3_bgem3_nosum" config) **must exactly match** the query-side embedder, since query and corpus vectors must be produced identically (bge-m3, normalized). Dimension is asserted on import (`len(v) == embed_dim`). `doc_type` per section id is attached at Qdrant import to power the typed-lane filter. Variant export scripts exist for doc2query-dense (`embed_texts_d2q`), retitle, and continuation-fragment re-embeds.

---

## 13. Citation Graph ("Graph-Lite") — Shared Service

### 13.1 Purpose
Carry explicit legal relationships (who cites what) without LLM entity extraction or community detection. Citations in this corpus are explicit and regex-parseable, so a SQLite `citation_edges` table suffices.

### 13.2 Build & resolve flow

```mermaid
flowchart TB
    A["chunk text (judgment/guidance only)"] --> B["extract_refs (regex):<br/>cites_section/rule/circular/<br/>notification/instruction/case"]
    B --> C["normalize keys:<br/>CGST:S:17, NTF:94/2020-CT,<br/>CASE:[2026] 186 taxmann.com 1234"]
    C --> D[("citation_edges<br/>(target_node_id NULL initially)")]
    D --> E["resolve_targets (idempotent):<br/>build_statute_map +<br/>build_guidance_map + build_case_map"]
    E --> F["fill target_node_id<br/>where key maps to ingested row"]
    F --> G["refresh_in_degree<br/>(judgments citing judgments)"]
    F --> H["unresolved_report:<br/>corpus-gap markdown"]
```

### 13.3 Design properties
- **Statute is always a target, never a source** (`SOURCE_DOC_TYPES = judgment, circular, instruction, guideline`). Statute self-citations are footnote noise.
- **Keys normalized even when unresolved.** Unresolved edges *are* the corpus-gap report (e.g. the "Rule 86A stub-only" class surfaces automatically).
- **OCR-robust normalization.** `_ocr_num` fixes `0l/2020` → `01/2020`; ranges expand (`73 to 75` → 73,74,75, capped at 10); act prefix inferred from surrounding text (SGST→CGST numbering).
- **Case-sensitive title resolution** keeps out false lowercase mid-sentence "section 73, …" captures; ambiguous CGST/IGST overlaps resolve first-in-book.

### 13.4 Retrieval coupling
Two ways the graph feeds retrieval: (1) `judgments_citing` reverse-hop — given statute node_ids, return authority-ranked judgments that cite them (pure SQL, no embedder/reranker); (2) the **query-citation pin** reuses `build_statute_map` + `build_guidance_map` to resolve provisions the *query itself* names and force them into the candidate pool (§14.4).

---

## 14. Retrieval Architecture — The Hybrid Retriever

This is the system's research core (`rag/retriever.py`). It is best understood as **multiple independent lanes** fused and composed, not a single pipeline. A global `threading.Lock` serializes retrieval (the local models and SQLite connections are not safe for unbounded concurrency).

### 14.1 Full retrieval flow

```mermaid
flowchart TB
    Q["query (audit paragraph)<br/>+ as_of_date + scope"] --> LEX["Lexical leg:<br/>FTS5 BM25 (denoised OR-bag)<br/>POOL=250"]
    Q --> EMB["embed_query (bge-m3 local)"]
    EMB --> VS["Dense statute lane:<br/>Qdrant judgments=False<br/>POOL=250"]
    EMB --> VJ["Dense judgment lane:<br/>Qdrant judgments=True<br/>JUDG_VEC_POOL=100"]

    LEX --> RRF["RRF fuse (k=60)<br/>rank-based, no score norm"]
    VS --> RRF
    VJ --> RRF

    RRF --> WIDE["fetch wide prefix [:400]<br/>partition by doc_type"]
    WIDE --> ST["statute_ids"]
    WIDE --> JG["judgment_ids"]

    Q --> PIN["query-citation PIN:<br/>resolve named provisions<br/>→ force pool entry (mid-rank)"]
    PIN --> SF["statute pool:<br/>scope+as_of filter,<br/>dedupe_authority, [:40]"]
    ST --> SF
    SF --> CE["Cross-encoder rerank<br/>(remote bge GPU / local MiniLM)"]
    CE --> BLEND["CE⊕fused RRF blend<br/>CE_W=2.25"]

    JG --> JLANE["judgment lane [:6]<br/>scope+as_of filter"]
    VJ --> MARGIN{"top_judg_cos − top_stat_cos<br/>≥ JUDG_LEAD_MARGIN (0.05)?"}
    JLANE --> MARGIN
    MARGIN -->|yes: judgment-seeking| LEAD["judg[0] + statute + judg[1:]"]
    MARGIN -->|no: statute-seeking| TRAIL["statute + judgments(trail)"]
    BLEND --> LEAD
    BLEND --> TRAIL

    LEAD --> COMPOSE["_compose:<br/>slot-key dedupe,<br/>guidance cap 2, judgment cap 2,<br/>deferred backfill"]
    TRAIL --> COMPOSE
    COMPOSE --> OUT["top_k Hits<br/>(text, reference, source, score)"]
```

### 14.2 Stage 1 — Lexical leg (FTS5 BM25)
`Fts5Index.search` turns the raw paragraph into a **denoised OR-bag**: it strips rupee amounts (whose digit fragments collide with section numbers — "3,17,905" → "17" collides with S.17), FY years/dates (high-frequency, non-discriminative), and English stopwords; it preserves instrument numbers with slashes ("13/2020"); and it boosts high-value legal collocations ("personal hearing", "reverse charge", "input tax credit") as exact phrases. `bm25()` scores are sign-flipped so higher = better. Pool depth 250.

### 14.3 Stage 1 — Dense legs (typed lanes)
The query is embedded once (bge-m3, local, normalized) and searched in **two separate typed lanes**:
- **Statute lane** (`judgments=False`) — full pool of 250, excludes judgment vectors.
- **Judgment lane** (`judgments=True`) — bounded `JUDG_VEC_POOL=100`.

Typed lanes are the fix for the "52k judgment vectors starve the statute pool" regression: a Qdrant payload filter on `doc_type` keeps the lanes physically separate. `sqlite_vec` achieves parity with an in-memory `doc_type` post-filter.

### 14.4 Stage 1.5 — Query-citation pin (precision anchor)
`_query_pin_rows` resolves provisions the **paragraph itself names** ("Section 17(5)(a)", "Rule 36(4)") to corpus rows via the citation normalizer, and gives them deterministic **pool entry at a mid-pool rank** (`_RERANK_POOL`). This is pool entry, *not* forced rank-1: forcing 0 displaced correct paraphrased/judgment hits, so the pin guarantees the named provision reaches the cross-encoder without bulldozing the top slot. Judgments are excluded from pinning (auditors cite provisions, not neutral citations).

### 14.5 Stage 1c — RRF fusion
`_rrf_fuse` merges the three ranked lists (lexical, statute-dense, judgment-dense) by reciprocal rank (`1/(k+rank+1)`, `k=60`) — rank-based, so the incomparable score scales (BM25 vs cosine vs distance) never need normalization. A wide fused prefix `[:400]` is fetched and partitioned by `doc_type` into statute vs judgment id lists.

### 14.6 Stage 2 — Statute lane rerank + blend
The statute/guidance candidates (filtered by scope + as-of + exclusion list, deduped to the most authoritative copy of verbatim duplicates, capped at `_RERANK_POOL=40`) go to the cross-encoder. **Judgments are excluded from the cross-encoder entirely** — case law must not compete with statute in the reranker (the `t5_nojudg` probe showed this restores statute-category recall). The CE order is then **blended with the fused (RRF) rank** rather than trusted outright: `score = CE_W/(k+ce_rank) + 1/(k+fused_rank)`, `CE_W=2.25`. The blend dampens the cross-encoder's statute-vs-statute mis-ranks with the stronger fused signal and protects MRR (rank-1 quality).

### 14.7 Stage 2 — Judgment lane + similarity-margin lead
Judgments ride in their **own fused lane** (`[:6]`), never cross-encoder-scored against statute. Whether case law *leads* the result is decided by a **dense-similarity margin**, not fused rank: lead only when `top_judgment_cosine − top_statute_cosine ≥ JUDG_LEAD_MARGIN (0.05)`. A genuinely case-seeking query has its top judgment markedly more cosine-similar than its top statute (large gap); a paraphrased statute query has a tiny/negative gap. This avoids the false leads that tanked MRR when leading on fused rank.
- **Judgment-seeking:** `ordered = [judg[0]] + statute + judg[1:]` (case leads, rest trail).
- **Statute-seeking:** `ordered = statute + judgments` (statute leads, judgments trail as precedent).

### 14.8 Stage 3 — Slot composition (`_compose`)
Deterministic, rank-preserving final assembly: collapse duplicate legal objects to one slot via `_slot_key` ("Rule 37", "rule 37", "Rule 37 (cont. 2)" compete for the same slot, best-ranked wins); enforce `_GUIDANCE_CAP=2` and `_JUDGMENT_CAP=2` on global-scope rows; defer over-cap rows and re-admit them only to backfill empty slots. Case-scoped context is never capped. No score is altered.

### 14.9 Stage 4 — Hit construction & display reference
Each surviving section becomes a `Hit(text, reference, source, score)`. `_display_ref` labels judgments by their Taxmann neutral citation + short court tag (a comma-free token the frontend chip won't split), statute/guidance by title. Score is `1/(fused_rank+1)` — informational for the UI only.

### 14.10 Retrieval tuning knobs (env)
| Knob | Locked value | Effect |
|---|---|---|
| `JUDG_VEC_POOL` | 100 | judgment dense lane depth |
| `JUDG_LEAD_MARGIN` | 0.05 | similarity gap to trigger judgment lead |
| `CE_BLEND` | 1 | enable CE⊕fused blend |
| `CE_W` | 2.25 | CE weight in blend (higher protects MRR) |
| `DROP_JUDGMENTS` | 0 | diagnostic: exclude judgments from pool |
| `RERANKER_REMOTE_URL` | set | delegate scoring to GPU bge-reranker |
| `_POOL` / `_RERANK_POOL` / `_RRF_K` | 250 / 40 / 60 | pool depths and RRF constant |

### 14.11 Graceful degradation
If both legs return nothing → empty result. If the vector index is empty / sqlite-vec unavailable → lexical-only. If the cross-encoder (remote then local) fails → fused order. Every leg is wrapped so a single failure cannot sink retrieval.

---

## 15. Query Processing Flow (Upload → Reviewable Paragraphs)

```mermaid
sequenceDiagram
    participant U as Auditor (UI)
    participant D as documents.py
    participant PX as pdf_extract
    participant OCR as OCR provider
    participant SG as segment
    participant R as repo / SQLite

    U->>D: POST /api/documents (PDF, tax_period_*)
    D->>D: validate .pdf, store uploads/{uuid}.pdf
    D->>PX: extract_pdf(path)
    PX->>PX: pdfplumber per-page; flag bad pages
    alt scanned / mashed pages
        PX->>OCR: OCR pages (Nemotron→NVIDIA→Tesseract)
        OCR-->>PX: page text
    end
    PX-->>D: ExtractResult(text, method, page_count)
    D->>SG: segment_paragraphs(text)
    SG-->>D: [paragraph strings]
    alt no readable text
        D-->>U: 422 No readable text
    else
        D->>R: create_document (status=processing)
        D->>R: add_paragraphs (status=ready) + audit events
        D-->>U: {document, paragraphs}
    end
```

**Extraction detail.** A page is OCR'd if it yields < 40 chars (scanned) or has a token > 45 chars (mashed/merged-column text layer). Method is reported as `text`, `ocr`, or `mixed`. OCR failures (missing poppler/tesseract) are non-fatal.

**Segmentation detail.** Text is fully de-wrapped (line breaks → spaces) so segmentation never depends on source line breaks, then broken at structural cues (`Observation N`, `Reply to`, `Point N`, `Para N`, `Prayer and Conclusion`, `In light of`). Long blocks (>900 chars) are sentence-grouped around a 550-char target with abbreviation protection (No., Rs., v., etc.) so citations and amounts stay intact. Short heading lines lead the next paragraph; other short fragments merge into the previous.

---

## 16. Orchestration Flow (Bulk Remark Generation)

```mermaid
sequenceDiagram
    participant U as Auditor (UI)
    participant D as documents.py
    participant BG as BackgroundTasks
    participant TP as ThreadPoolExecutor (≤ GEN_CONCURRENCY=4)
    participant RM as remarks.generate_remark
    participant RET as retriever
    participant GEN as Generator LLM
    participant R as repo / SQLite

    U->>D: POST /documents/{id}/generate
    D->>R: (force) clear remarks → 0/N progress
    D->>BG: schedule _run_generation(todo)
    D-->>U: 202-style immediate return (poll for progress)
    BG->>TP: submit generate_remark per paragraph
    par each paragraph (up to 4 concurrent)
        TP->>RM: generate_remark(text, as_of, scope)
        RM->>RET: retrieve(text, as_of_date, scope)
        RET-->>RM: hits
        RM->>GEN: complete(system, user) temp=0.2
        GEN-->>RM: JSON {remark, gst_reference}
        RM->>RM: citation binding + guards
        RM->>R: update_remark (source=ai) + audit
    end
    loop until done
        U->>D: GET /documents/{id} (poll counts)
    end
```

**Concurrency model.** Generation is fire-and-poll: the endpoint returns immediately and the work runs in a FastAPI `BackgroundTask` over a `ThreadPoolExecutor` capped at `GEN_CONCURRENCY=4` (caps the burst against the hosted LLM's rate limit; the OpenAI client's retries absorb transient 429s). The frontend polls `GET /documents/{id}` and watches the `counts` to render 0→N progress. Each paragraph's result is written as it completes (`as_completed`), so partial progress is durable. A per-paragraph exception is captured as an error remark, never aborting the batch.

`as_of_date` = the document's `tax_period_end` (law-in-force scoping); `scope` = `doc:{id}` (include this case's context chunks).

---

## 17. Generation & Citation Binding (`services/remarks.py`)

The LLM is tightly constrained; the trustworthy part of the citation is computed **deterministically after** the model returns.

### 17.1 Prompt construction
- **System prompt:** GST audit reviewer persona; ground ONLY in provided context; cite `gst_reference` using ONLY labels from the ALLOWED REFERENCES list, verbatim; case law is valid grounding; faithfulness guardrails (use only facts stated in the paragraph; hedge when facts are insufficient; cite the case/instruction the reasoning rests on, not merely the bare section).
- **User prompt:** the retrieved context block (each hit numbered, label cleaned, text truncated at 8,000 chars to protect the context window) + the ALLOWED REFERENCES whitelist (cleaned, de-duplicated hit labels) + the audit paragraph.
- Generation: `temperature=0.2`, `max_tokens=1024`; reply parsed as strict JSON tolerant of surrounding text and `<think>` blocks.

### 17.2 Deterministic citation binding (`_references`)
The model's free-text `gst_reference` is **not trusted** (it drifts — reasons about S17 but labels S41). Instead the reference chips are computed:
1. Statutory provisions named in the **remark prose**, *if they were actually retrieved* (grounded anchor).
2. **Citation validation:** if the prose names a provision that was NOT retrieved, do not substitute an unrelated top hit — emit the prose ref tagged `(unverified)` and raise a mismatch warning (for the UI / audit log).
3. If prose names nothing → the top retrieved statute/guidance hit.
4. Plus the lead judgment when the paragraph is case-led.
5. Drop bare "Section 16" when "Section 16(2)" is also present.

This is the anti-hallucination core: a citation chip can only name a provision that was retrieved, or is explicitly flagged unverified.

### 17.3 Failure handling
Retrieval failure → empty hits (LLM told "no relevant context"). Generator unconfigured → placeholder remark with top reference. LLM/transport failure → safe failure remark. A blank remark is never returned (it would stall the frontend's done-count poll forever).

---

## 18. Reranking Architecture (Local ⇄ Remote GPU)

```mermaid
flowchart TB
    Q["rerank(query, candidates, top_k)"] --> CHK{"len(candidates) ≤ 1?"}
    CHK -->|yes| PASS["return as-is"]
    CHK -->|no| REM{"RERANKER_REMOTE_URL set?"}
    REM -->|yes| HTTP["POST {url}/rerank<br/>{query, texts} (timeout 30s)<br/>bge-reranker-v2-m3 on GPU"]
    HTTP -->|ok| SCORED["sort by score, take top_k"]
    HTTP -->|fail| LOCAL
    REM -->|no| LOCAL["local CrossEncoder<br/>(MiniLM, MPS/CUDA/CPU)"]
    LOCAL -->|ok| SCORED
    LOCAL -->|fail| FUSED["return fused order"]
```

The reranker input text per candidate is `"{title}. {summary} {text}"[:2000]` (optionally prefixed with doc2query expansion when `CE_EXP=1`). The remote path delegates scoring to a GPU vLLM/HTTP service over an SSH tunnel (the same pattern used against the on-prem CUDA box); local MiniLM is the always-available fallback. The seam is config-only (`RERANKER_KIND`, `RERANKER_REMOTE_URL`).

---

## 19. Database Architecture

```mermaid
flowchart TB
    subgraph SQLITE["SQLite app.db (single transactional store)"]
        direction TB
        subgraph KB["Knowledge base"]
            GS["gst_sections<br/>(chunks, versioned)"]
            FTS["gst_fts (FTS5 external-content)"]
            VEC["gst_vec + gst_vec_map<br/>(sqlite-vec, demo)"]
            CE["citation_edges"]
            JM["judgment_meta"]
            LS["law_sources (ingest registry)"]
        end
        subgraph APP["Application state"]
            DOCS["documents"]
            PARA["paragraphs"]
            AUD["audit_events"]
        end
    end
    subgraph QDRANT["Qdrant (external)"]
        COL["gst_chunks collection<br/>HNSW · COSINE · doc_type payload index"]
    end

    GS -. external content .-> FTS
    GS -. rowid=id .-> VEC
    VEC -. child→parent .-> GS
    GS -. node_id .-> JM
    GS -. src_node_id .-> CE
    LS -. filename .-> GS
    DOCS --> PARA
    DOCS --> AUD
    GS -. id == point_id .-> COL
```

**Consistency model.** Sections, lexical index, citation graph, and app state share one SQLite file and are mutated in single transactions (`get_conn` context manager commits on success, rolls back on exception, `PRAGMA foreign_keys=ON`). The only store that can drift is Qdrant, kept aligned by `point_id == section_id` and the offline import's dimension/alignment checks. `VECTOR_INDEX=qdrant` skips inline sqlite-vec embedding to avoid maintaining two dense copies.

**Migrations.** `db._migrate` is additive and idempotent (column adds + the versioning rebuild that preserves ids so sqlite-vec stays valid). FTS5 columns can't be ALTERed, so adding `expansion_text` drops and rebuilds the index from external content. All run on every startup, safe on fresh and upgraded DBs.

---

## 20. Security Architecture

> The system is a research preview / internal demo; the security posture reflects that. This section documents what exists and the gaps a production hardening would close.

```mermaid
flowchart TB
    subgraph Edge["Edge / exposure"]
        CF["Cloudflare Tunnel → frontend:4000"]
        LOGIN["Frontend demo login<br/>(NEXT_PUBLIC_DEMO_USERNAME/PASSWORD)"]
    end
    subgraph App["Application"]
        CORS["FastAPI CORS<br/>(frontend_origin allow-list)"]
        API["API (no per-request auth/authz)"]
        VAL["Input validation:<br/>.pdf only, JSON schema (pydantic)"]
    end
    subgraph Secrets["Secrets / trust"]
        ENV[".env (API keys: NIM/Groq/Cerebras/<br/>NVIDIA/Cohere/Voyage)"]
        SSH["SSH key (GPU tunnel)<br/>~/Developer/thesis/ssh_key"]
    end
    subgraph Data["Data at rest"]
        SQL["SQLite (unencrypted)"]
        FILES["uploads/ exports/ (local FS)"]
        QD["Qdrant (no auth in demo)"]
    end

    CF --> LOGIN --> CORS --> API --> VAL
    API --> ENV
    App --> SSH
    API --> Data
```

| Control | Present | Notes / gap |
|---|---|---|
| Transport | Cloudflare tunnel (TLS to edge) | Backend↔frontend is localhost on the GPU node. |
| AuthN | Frontend demo username/password (env-baked) | Client-side only; no server-enforced session/token on API routes. |
| AuthZ | None | No per-document ownership; any caller can read any document id. |
| CORS | Allow-list (`frontend_origin` + localhost:3000) | Tight origin list. |
| Input validation | `.pdf` extension check, pydantic bodies, size implicitly bounded by upload | No content-type sniffing / AV scan; large-chunk truncation guards the LLM context. |
| Secrets | `.env` (gitignored), SSH key on disk | Keys in process env; no vault/KMS. |
| Data at rest | Plain SQLite + filesystem; Qdrant unauthenticated in demo | Audit data and uploaded PDFs unencrypted. |
| Auditability | `audit_events` row per state change (upload/segment/generate/edit/accept/report/submit) | Strong application-level audit trail. |
| LLM trust boundary | Allowed-references whitelist + deterministic citation binding + faithfulness guardrails | Prevents the model from inventing citations; prompt-injection from uploaded PDFs into the generator is a residual risk. |

**Hardening recommendations (for production):** server-side session/JWT auth and per-document ownership on every route; Qdrant API key + network policy; encrypt SQLite/exports at rest (or move to a managed DB); content-type + malware scanning on uploads; treat uploaded PDF text as untrusted input to the generator (prompt-injection isolation); secret manager instead of `.env`; rate limiting on the public edge.

---

## 21. Deployment Architecture

Two profiles share one codebase via the provider seams.

### 21.1 Demo / local profile
`setup.sh` (system deps, venvs, node deps, sample PDFs) → `run.sh` (backend `uvicorn app.main:app :8000` + frontend `npm run dev :3000`). `VECTOR_INDEX=sqlite_vec` serves the small statute corpus; optional local Qdrant via Docker for the full corpus. Remark LLM is a hosted free-tier endpoint; reranker is local MiniLM; OCR is Tesseract.

### 21.2 Production profile — Slurm GPU node (`deployment_runbook.md`, `start_gpu_services.sh`)

```mermaid
flowchart TB
    subgraph Mac["Developer Mac"]
        TUN["start_gpu_services.sh<br/>SSH tunnels (jump host)"]
        DOCKER["local Qdrant :6333 (optional)"]
    end
    subgraph Jump["Jump host <jump-host-ip>"]
    end
    subgraph Slurm["slurm-comp01 (GPU node, tmux gst_deploy)"]
        VLLM["W0: vLLM Qwen2.5-14B-AWQ :9001"]
        RERANK["W1: Reranker gpu_server :9080"]
        OCRS["W2: Nemotron OCR :9002"]
        QDR["W3: Qdrant :7333"]
        BE["W4: FastAPI :9000"]
        FEN["W5: Next.js :4000"]
        CFT["W6: Cloudflare tunnel → :4000"]
    end
    PUB["Public trycloudflare.com URL"]

    TUN -->|ProxyCommand| Jump --> Slurm
    BE --> VLLM
    BE --> RERANK
    BE --> QDR
    BE --> OCRS
    FEN --> BE
    CFT --> PUB
    BE -. RERANKER_REMOTE_URL / vLLM :8001 .-> RERANK
```

Seven components run in a tmux session, one window each: vLLM generator, bge reranker HTTP service, Nemotron OCR, Qdrant, FastAPI backend, Next.js frontend, Cloudflare tunnel. `start_gpu_services.sh` from the Mac sets up SSH tunnels (via a jump host, `ExitOnForwardFailure`) mapping local 8080/8001/8002 → remote reranker/vLLM/OCR, auto-starts a local Qdrant container, pins `CUDA_VISIBLE_DEVICES`, and tears down remote PIDs on Ctrl-C. The generator registry **auto-detects** a local vLLM tunnel on port 8001 and switches to Qwen2.5-14B when present, else falls back to the configured hosted endpoint.

### 21.3 Port maps
| | Demo | Production (on node) | Local tunnel |
|---|---|---|---|
| Backend | 8000 | 9000 | — |
| Frontend | 3000 | 4000 | — |
| Qdrant | 6333 | 7333 | 6333 |
| vLLM generator | — | 9001 | 8001 |
| Reranker | — | 9080 / 8000 | 8080 |
| OCR | — | 9002 | 8002 |

---

## 22. Sequence Diagrams (Remaining Paths)

### 22.1 Ingest (knowledge base)
```mermaid
sequenceDiagram
    participant M as Maintainer
    participant RAG as rag.py
    participant ING as ingest.py
    participant ST as store / SQLite
    participant CIT as citations
    participant EMB as embedder/offline

    M->>RAG: POST /api/rag/ingest (reset?)
    RAG->>ING: gather_dataset_pdfs → ingest_pdfs
    loop each PDF
        ING->>ING: sha256; skip if unchanged
        ING->>ING: _parse_one (classify→parse→chunk)
        ING->>ST: upsert_sections + record_source
        ING->>CIT: store_edges_for_chunks (guidance/judgment)
        ING->>ING: _generate_summaries (optional)
    end
    ING->>ST: _build_indexes (FTS rebuild; embed or skip-for-qdrant)
    ING->>CIT: resolve_targets (idempotent)
    RAG-->>M: {processed, skipped, new_sections, total}
```

### 22.2 Reference lookup (citation popup)
```mermaid
sequenceDiagram
    participant U as UI (GstReferenceCell)
    participant RAG as rag.py
    participant ST as store.get_by_reference
    participant RET as retriever

    U->>RAG: GET /api/rag/reference?ref=&as_of=
    RAG->>RAG: _split_refs (compound → parts)
    RAG->>ST: exact → base → authority → body match (as_of filtered)
    alt found
        ST-->>RAG: passages (mode=exact)
    else not found
        RAG->>RET: retrieve(ref, as_of) (mode=bm25)
        RET-->>RAG: passages
    end
    RAG-->>U: {reference, mode, passages}
```

### 22.3 Submit & export
```mermaid
sequenceDiagram
    participant U as Auditor
    participant D as documents.py
    participant R as repo
    participant EXP as export_pdf

    U->>D: POST /documents/{id}/submit
    D->>R: get_document → counts
    alt pending > 0
        D-->>U: 409 (must accept all)
    else
        D->>EXP: build_export_pdf(doc, paragraphs)
        EXP-->>D: exports/review_{id}.pdf
        D->>R: finalize_document (status=reviewed) + audit
        D-->>U: {document, export}
    end
    U->>D: GET /documents/{id}/export
    D-->>U: FileResponse (application/pdf)
```

---

## 23. Component Interaction Diagram

```mermaid
flowchart LR
    subgraph Routers
        DOC[documents] 
        PAR[paragraphs]
        RAG[rag]
    end
    subgraph Services
        PX[pdf_extract]
        SEG[segment]
        REM[remarks]
        EXP[export_pdf]
    end
    subgraph RAGcore
        ING[ingest]
        RET[retriever]
        ST[store]
        CIT[citations]
        JH[judgments_html]
    end
    subgraph Providers
        REG[registry]
        EMB[embedder]
        LEX[fts5]
        VEC[qdrant/sqlite_vec]
        RR[reranker]
        GEN[generator]
        SUM[summarizer]
    end
    subgraph Data
        DB[(SQLite)]
        QD[(Qdrant)]
        FS[(files)]
    end

    DOC --> PX --> SEG
    DOC --> REM
    PAR --> REM
    DOC --> EXP --> FS
    RAG --> ING
    RAG --> RET
    REM --> RET --> REG
    RET --> ST --> DB
    RET --> LEX --> DB
    RET --> VEC --> QD
    RET --> RR
    REM --> GEN
    ING --> JH
    ING --> CIT --> DB
    ING --> ST
    ING --> SUM
    REG --> EMB & LEX & VEC & RR & GEN & SUM
    PX --> FS
```

---

## 24. End-to-End PDF Walkthrough (15-Stage Trace)

This traces the project's own `Sample-GST-Audit-Report-ADT-02.pdf` (a Kanpur CGST audit report, FY 2021-22), focusing on **Observation 1** ("input tax credit of Rs. 8,42,360 on the purchase of a passenger motor vehicle … blocked under section 17(5)(a)"). The document declares its audit period as FY 2021-22 (01.04.2021–31.03.2022), so the auditor uploads with `tax_period_end = 2022-03-31`, which becomes the `as_of_date`.

### Stage 1 — Upload & validation
- **Input:** multipart PDF + `tax_period_start=2021-04-01`, `tax_period_end=2022-03-31`.
- **Service:** `documents.upload_document`.
- **Action:** `.pdf` extension validated (else HTTP 400); bytes written to `uploads/{uuid}.pdf`.
- **Output:** stored file path.
- **DB:** none yet.
- **Failure:** non-PDF → 400.

### Stage 2 — Extraction & OCR fallback
- **Input:** stored PDF.
- **Service:** `pdf_extract.extract_pdf`.
- **Action:** pdfplumber extracts per page; this PDF is digital text, so no page trips the < 40-char / > 45-token "bad text" test → no OCR. De-hyphenation + whitespace normalization applied.
- **Output:** `ExtractResult(text, method="text", page_count=4)`.
- **APIs:** none (OCR providers not invoked here).
- **Failure:** scanned pages would route to Nemotron→NVIDIA→Tesseract; total OCR failure degrades to available text.

### Stage 3 — Segmentation
- **Input:** full extracted text.
- **Service:** `segment.segment_paragraphs`.
- **Action:** de-wrap; insert breaks at `Observation N` cues; Observation 1's text becomes one ~360-char paragraph (under the 900 cap, not sentence-split). Eval-tag stripping and heading-merge applied.
- **Output:** ordered list of paragraph strings; Observation 1 = *"On verification of the credit register, the registered person availed input tax credit of Rs. 8,42,360/- on the purchase of a passenger motor vehicle … blocked under section 17(5)(a) of the CGST Act, 2017 and is liable to be reversed along with interest under section 50."*
- **DB:** `documents` row (status `processing`→`ready`), `paragraphs` rows (`pending`), `audit_events` (upload, segment).
- **Metadata generated:** `extraction_method=text`, `page_count`, tax period.

### Stage 4 — (Knowledge already ingested)
The statute/guidance/judgment corpus was ingested ahead of time (Pipelines A–C). For Observation 1 the relevant chunks already exist: `Section 17` (CGST Act, doc_type `act`, in force since GST_START) and `Section 50` (interest). This stage is a no-op at review time; it is shown to anchor the trace in the corpus the retriever will query.

### Stage 5 — Generation trigger / orchestration
- **Input:** `POST /documents/{id}/generate`.
- **Service:** `documents.generate_remarks` → `_run_generation` over `ThreadPoolExecutor(≤4)`.
- **Action:** Observation 1 is submitted as one task: `generate_remark(text, as_of="2022-03-31", scope="doc:{id}")`.
- **Output:** immediate return; UI polls.

### Stage 6 — Retrieval: lexical + dense legs
- **Service:** `retriever.retrieve` (under lock).
- **Lexical (FTS5):** the paragraph is denoised — "8,42,360" (amount) and "2017"/"50" handling: rupee amount stripped, but "section 17(5)(a)" and "section 50" tokens survive; phrases like "input tax credit" boosted. BM25 returns Section 17, Section 50, and ITC-related guidance.
- **Dense statute lane (bge-m3, Qdrant `judgments=False`):** the paraphrased facts ("passenger motor vehicle … office commute … blocked credit") map semantically to Section 17(5) via its operational summary.
- **Dense judgment lane (`judgments=True`, pool 100):** motor-vehicle-ITC precedents surface but with cosine close to the statute top.
- **Output:** three ranked id lists.

### Stage 7 — RRF fusion + partition
- **Service:** `_rrf_fuse` (k=60) merges the three lists; `rank_of` recorded. Wide prefix `[:400]` fetched (`get_sections_by_ids`) and partitioned into `statute_ids` (Section 17, Section 50, ITC guidance) and `judgment_ids` (motor-vehicle cases).

### Stage 8 — Query-citation pin
- **Service:** `_query_pin_rows`. The paragraph explicitly cites "section 17(5)(a)" and "section 50". `extract_refs` normalizes these to `CGST:S:17` and `CGST:S:50`; `_pin_maps` resolves them to the corpus rows for Section 17 and Section 50, which are forced into the pool at a mid rank (`_RERANK_POOL`). This guarantees Section 17 reaches the cross-encoder even if amount/year digit noise had diluted the lexical leg (the exact failure mode the pin was built for).

### Stage 9 — Filtering (scope + as-of + exclusion)
- **Service:** `_filt`. Allowed scope = `{global, doc:{id}}`. `as_of=2022-03-31` keeps only versions in force on that date (Section 17 v1, in force since GST_START, passes). Excluded TOC-stub ids dropped. `_dedupe_authority` collapses any verbatim-duplicate copies of Section 17 across PDF editions, keeping the most authoritative (act > guidance).

### Stage 10 — Cross-encoder rerank + blend (statute lane)
- **Service:** `get_reranker().rerank` (remote bge-reranker-v2-m3 GPU, MiniLM fallback) over ≤40 statute/guidance candidates. Section 17 scores highest for this query.
- **Blend:** `score = 2.25/(60+ce_rank) + 1/(60+fused_rank)` re-orders, fusing CE judgment with the RRF signal. Section 17 leads; Section 50 follows.

### Stage 11 — Judgment lane + similarity-margin lead
- **Service:** judgment lane `[:6]`. `top_judg_cos − top_stat_cos` is small/negative (Section 17 is the most-similar hit, not a case), so `judgment_lead = False` → **statute leads**, motor-vehicle judgments trail as precedent (capped at 2).

### Stage 12 — Slot composition
- **Service:** `_compose`. Final top_k (default 4): `[Section 17, Section 50, <ITC guidance ≤2>, <motor-vehicle judgment ≤2>]`, duplicates collapsed by slot-key, guidance/judgment capped. Each becomes a `Hit`; `_display_ref` keeps "Section 17(5)" as the statute label and a neutral-citation token for any judgment.

### Stage 13 — Context assembly & prompt
- **Service:** `remarks.generate_remark`. Context block = numbered, cleaned, length-bounded hit texts. ALLOWED REFERENCES whitelist = `["Section 17(5)", "Section 50", …]`. User prompt = context + whitelist + the Observation 1 paragraph.

### Stage 14 — LLM processing & citation binding
- **API:** generator `complete` (Llama-3.x 70B / Qwen2.5-14B), `temp=0.2`, JSON out.
- **Model output:** `{"remark": "The input tax credit of Rs. 8,42,360 on the passenger motor vehicle is blocked under Section 17(5)(a); reversal with interest under Section 50 appears warranted, subject to verification.", "gst_reference": "Section 17(5)(a)"}`.
- **Binding (`_references`):** prose names "Section 17(5)(a)" and "Section 50"; both were retrieved → both bound as grounded chips. No `(unverified)` tag, no mismatch warning (the happy path the guards protect). Bare-vs-specific dedupe keeps "Section 17(5)(a)".
- **Output:** `{remark, gst_reference="Section 17(5)(a), Section 50", sources, citation_warning=""}`.
- **DB:** `update_remark` (source=ai) + `audit_events(generate)`.

### Stage 15 — Review, citation generation, final response
- **Review:** auditor sees the remark + reference chips; can edit (`PATCH`, auto-save, `source=auditor`), accept, flag (`report`), or regenerate.
- **Reference popup:** clicking a chip calls `GET /api/rag/reference?ref=Section 17(5)&as_of=2022-03-31` → `get_by_reference` returns the in-force Section 17 passage.
- **Submit:** once no paragraph is `pending`, `build_export_pdf` renders `exports/review_{id}.pdf` (paragraph | remark | reference table, flagged rows styled); document → `reviewed`; `audit_events(submit)`.
- **Final response:** `GET /documents/{id}/export` streams the reviewed PDF.

### 24.1 Per-stage summary table (Observation 1)

| Stage | Input | Output | Service | DB interaction | APIs | Metadata | Failure scenario |
|---|---|---|---|---|---|---|---|
| 1 Upload | PDF + period | stored file | documents.py | — | — | stored_name | non-PDF → 400 |
| 2 Extract | PDF | text, method | pdf_extract | — | OCR(Nemotron/NVIDIA/Tesseract) | method, page_count | OCR fail → degrade |
| 3 Segment | text | paragraphs | segment | insert documents/paragraphs | — | idx, status | no text → 422 |
| 4 (KB ready) | corpus | chunks | ingest (prior) | gst_sections | summarizer | doc_type, eff_from | — |
| 5 Orchestrate | doc id | tasks | documents._run_generation | read paragraphs | — | — | per-para isolated |
| 6 Retrieve legs | paragraph | 3 ranked lists | retriever, fts5, qdrant | read gst_sections | embed_query | rank lists | leg fail → degrade |
| 7 RRF | lists | fused ids | _rrf_fuse | get_sections_by_ids | — | rank_of | — |
| 8 Pin | paragraph | pinned rows | _query_pin_rows, citations | read maps | — | CGST:S:17/50 | unresolved → skip |
| 9 Filter | candidates | filtered | _filt, _dedupe_authority | — | — | in-force set | over-filter → fewer hits |
| 10 Rerank+blend | ≤40 statute | ordered | cross_encoder | — | remote GPU rerank | CE/blend scores | rerank fail → fused |
| 11 Judg lead | cos margins | lead flag | retriever | — | — | judgment_lead | — |
| 12 Compose | ordered | top_k Hits | _compose | — | — | slot caps | — |
| 13 Assemble | hits | prompt | remarks | — | — | allowed refs | — |
| 14 Generate+bind | prompt | remark+refs | remarks, generator | update_remark, audit | LLM complete | gst_reference, warning | LLM fail → safe remark |
| 15 Review/Export | accepts | reviewed PDF | paragraphs, export_pdf | finalize, audit | — | export_path | pending>0 → 409 |

---

## 25. Failure Modes & Resilience (System-Wide)

| Subsystem | Failure | Behavior |
|---|---|---|
| Upload | non-PDF / empty text | 400 / 422; no partial document. |
| OCR | provider down / missing binaries | Nemotron→NVIDIA→Tesseract chain; then degrade to existing text. |
| Embedder | sqlite-vec missing | lexical-only retrieval (logged). |
| Vector index | Qdrant unreachable | leg returns []; lexical + other dense leg carry. |
| Reranker | remote GPU down | local MiniLM; then fused order. |
| Generator | unconfigured / 429 / transport | placeholder/safe remark; OpenAI client retries; batch never aborts. |
| Summarizer | unconfigured / rate-limited | summaries skipped; paced per-chunk fallback; retrieval unaffected. |
| Citation extraction | regex/transport error | caught; ingest proceeds; retrieval reads none of these tables. |
| Bulk generation | one paragraph throws | captured as error remark; others complete. |
| DB | exception in transaction | rollback (context manager); no partial writes. |

---

## 26. Scalability Considerations

| Dimension | Current | Limit / next step |
|---|---|---|
| Corpus size | ~52k+ judgment chunks + ~1.2k statute | Qdrant HNSW handles the dense leg; FTS5 scales to millions. sqlite-vec is demo-only (brute force). |
| Embedding throughput | offline GPU, hash-skip incremental | T4 ≈ hours for full corpus; incremental thereafter. The decoupling is the scalability mechanism. |
| Query latency | ~1.1 s/query with remote-GPU reranker | Dominated by rerank + single LLM call; retrieval legs are pooled/bounded. |
| Concurrency | retrieval serialized by a global lock; generation capped at 4 | Lock protects local models/SQLite; horizontal scaling would need a shared vector store (Qdrant, already external) + read-replica or server DB for SQLite. |
| LLM cost | one hosted 70B call per paragraph | The only per-request external cost; retrieval/rerank/OCR are local or amortized. |
| Hot path data | wide fused prefix `[:400]` fetched per query | Single `IN (...)` lookup; bounded. |

**Principal-level scaling notes.** The two architectural choke points to a true multi-tenant production system are (1) **SQLite as the application + knowledge store** — fine for single-node, but concurrent writers and multi-instance serving would require migrating app state to a server DB (Postgres) while keeping the knowledge base read-mostly; and (2) the **global retrieval lock** — acceptable because the local embedder/reranker and SQLite connections are the contended resources, but it serializes throughput. Moving the embedder and reranker fully to remote GPU services (already supported by the seams) and the dense leg entirely to Qdrant (already done) would let the lock be removed and the API tier scaled horizontally behind a load balancer.

---

## 27. Appendix A — Configuration Surface (`backend/.env`)

| Key | Role |
|---|---|
| `GENERATOR_*` / `OPENROUTER_*` | remark LLM (legacy names point at NVIDIA NIM) |
| `SUMMARIZER_*` / `CEREBRAS_*` | ingest summarizer |
| `RERANKER_KIND` / `RERANKER_REMOTE_URL` / `RERANKER_MODEL` | reranker selection + remote-GPU delegation |
| `EMBEDDER` / `EMBED_MODEL` / `EMBED_DIM` / `EMBED_DEVICE` | embedding |
| `VECTOR_INDEX` / `QDRANT_URL` / `QDRANT_COLLECTION` | dense index |
| `LEXICAL_INDEX` | lexical index |
| `OCR_PROVIDER` / `NVIDIA_API_KEY` / `NVIDIA_OCR_URL` / `OCR_DPI` | OCR |
| `GST_PDF` / `DATASET_DIR` / `DATA_DIR` | corpus + storage paths |
| `TOP_K` / `GEN_CONCURRENCY` / `FRONTEND_ORIGIN` | serving params |
| `JUDG_VEC_POOL` / `JUDG_LEAD_MARGIN` / `CE_BLEND` / `CE_W` / `DROP_JUDGMENTS` / `CE_EXP` | retrieval tuning |

## 28. Appendix B — API Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | LLM model/config + indexed chunk count |
| GET | `/api/rag/status` | corpus + index status |
| POST | `/api/rag/ingest` | (re)index dataset PDFs |
| GET | `/api/rag/search?q=&k=` | inspect retrieval |
| GET | `/api/rag/reference?ref=&as_of=` | resolve a citation label to passages |
| GET / POST | `/api/documents` | list / upload+extract+segment |
| GET / DELETE | `/api/documents/{id}` | detail / delete |
| POST | `/api/documents/{id}/generate` | bulk remark generation (background) |
| POST | `/api/documents/{id}/submit` | finalize → reviewed PDF |
| GET | `/api/documents/{id}/export` | download reviewed PDF |
| GET | `/api/documents/{id}/audit` | audit trail |
| POST/GET/DELETE | `/api/documents/{id}/context` | per-case context PDFs |
| PATCH | `/api/paragraphs/{id}` | edit remark (auto-save) |
| POST | `/api/paragraphs/{id}/accept` `/report` `/reopen` `/regenerate` | review actions |

## 29. Appendix C — Evaluation Harness (Quality Gate)

Two query sets in `eval/` gate every retrieval change: **`golden.json`** (133 queries — exact_citation, date_sensitive, notification, judgment, semantic, paraphrased; dev/regression) and **`holdout.json`** (45 production-shaped audit-paragraph queries; gate-only, never tuned against). Run via `backend/scripts/run_eval.py`. The locked config (`bge_w2.25 + doc2query-dense + stub-exclusion + retitle`) passes the full golden gate including MRR (R@5 0.925, MRR 0.764) at ~50× the original corpus. The one tracked miss (holdout judgment 0.000) is documented as an eval-specificity limit (the system retrieves correct-type precedents; the golden demands one exact case), not a retrieval-logic defect — the fix path is a precedent-pair eval set.

---

*End of document. Every architectural claim above is grounded in the source files listed in §3 and §5; no behavior was inferred beyond what the code implements.*

