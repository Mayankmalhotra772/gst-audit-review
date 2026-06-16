# GST Audit-Remark System — Architecture Design

> Status: **implemented** (Phases 0–4 built and running on a Mac). Builds on the FastAPI + Next.js + SQLite codebase.
> Goal: paragraph-wise, law-grounded, date-correct audit remarks. Demo runs on a Mac with **embedded indexes (FTS5 + sqlite-vec) + local embeddings**, hosted LLMs only for summarize/rerank/generate; production is fully self-hosted open-source on an on-prem GPU box.

> **Corpus today:** 2,342 chunks across three document families — **acts/rules** (statute), **judgments** (Taxmann court rulings), and **instructions/circulars/guidelines** (CBIC guidance) — ingested from `dataset/` (recursive). See §6 for classification and §6a for judgment handling.

> **Demo API note:** lexical + vector search cost **zero API calls** (embedded in SQLite, embeddings run local on Apple-Silicon MPS). Hosted LLMs are used only for ingest summaries (**OpenRouter Llama 3.3 70B**, paid — chosen after free Gemma returned empty completions under load), reranking (Google AI Studio), and remark generation (NVIDIA NIM). These carry rate limits; the pipeline tolerates them with bounded concurrency, retry-with-backoff, batched requests, and graceful degradation. Production removes the constraint by running models locally on the GPU box.

---

## 0. What exists today (implemented)

The full end-to-end auditor workflow plus the hybrid RAG pipeline are built.

| Area | File | Status |
|------|------|--------|
| FastAPI app + CORS + startup `init_db` | `backend/app/main.py` | **Done** |
| Settings via pydantic-settings + `.env` (role-based provider keys) | `backend/app/config.py` | **Done** |
| SQLite schema + additive migrations (versioned law, tax period, sources) | `backend/app/db.py` | **Done** |
| Document/paragraph/audit-event data access | `backend/app/repo.py` | **Done** |
| Upload → extract → segment → generate → review → export (+ tax period, per-case context) | `backend/app/routers/documents.py` | **Done** |
| PDF extract + OCR dispatch (tesseract / NVIDIA) | `backend/app/services/pdf_extract.py`, `ocr_nvidia.py` | **Done** |
| Paragraph segmentation | `backend/app/services/segment.py` | **Done** |
| Remark generation (RAG → LLM → JSON) behind provider layer | `backend/app/services/remarks.py` | **Done** |
| Hybrid retrieval: FTS5 + sqlite-vec → RRF → rerank | `backend/app/rag/retriever.py` | **Done** |
| Versioned + dual-index store | `backend/app/rag/store.py` | **Done** |
| Incremental, content-classified ingest pipeline | `backend/app/rag/ingest.py` | **Done** |
| RAG endpoints (`/status`, `/ingest`, `/search`, `/reference`) with as-of date | `backend/app/routers/rag.py` | **Done** |
| Provider abstraction (registry + concrete impls) | `backend/app/providers/` | **Done** |
| Next.js review UI | `frontend/app/page.tsx`, components | **Done** |

**Core insight that held:** the section "tree" (`parent_node_id` / `level`) is never traversed for search — only display and reference lookup. It is **metadata columns to filter on**, not a structure. Retrieval is a flat scored search; we upgraded *how* it scores (added vectors) and *what* it filters (added effective-date + scope + doc-type authority).

---

## 1. High-level architecture

Two paths share one set of provider-abstracted components.

### Ingest path (background, batch, incremental)

```
GST law / reference docs (25k+, multi-source, unstructured)
        │
        ▼
 [Parser]  layout-aware → text + structure + tables
        │   (pluggable: pdfplumber/tesseract now → Docling/Unstructured later)
        ▼
 [Chunker] structural + size-bounded chunks  (reuse segment.py ideas)
        │   carries metadata: act, chapter, section_no, source_file, page,
        │                     effective_from, effective_to, notification_ref
        ▼
 [Amendment diff]  compare to in-force version → unchanged / changed / new
        │   (append-only: close old version, insert new — never destructive reset)
        ▼
 [Embedder]  batch embeddings  (provider-abstracted)
        │
        ├──────────────► Lexical index  (BM25: SQLite FTS5 → OpenSearch at scale)
        └──────────────► Vector index   (sqlite-vec → Qdrant/pgvector at scale)
```

### Query path (per paragraph, online)

```
Audit PDF upload  ── auditor picks Tax Period ──► stored on documents row
        │
        ▼
 [Extract + Segment]  (existing pdf_extract.py + segment.py)
        │
        ▼  for each paragraph:
 resolve as_of_date = paragraph_date(extracted) ?? document.tax_period_end
        │
        ▼
 [Hybrid retrieve]
     ├─ Lexical (BM25)  → top-N   (exact "Section 16(2)(b)", "Rule 36")
     └─ Vector  (ANN)   → top-N   (paraphrased facts → law)
        │
        ▼
 [Filter]  effective_from ≤ as_of_date ≤ effective_to   (+ per-case context scope)
        │
        ▼
 [RRF fuse]  merge two ranked lists
        │
        ▼
 [Rerank]  legal-relevance reranker (LLM-as-judge now → cross-encoder later)
        │
        ▼
 [Generate]  LLM writes {remark, gst_reference, cited_version}  (remarks.py)
        │
        ▼
 Auditor reviews / edits / accepts / flags ──► export reviewed PDF (export_pdf.py)
```

Same boxes in demo and production — only the **providers inside the boxes** change.

---

## 2. Demo stack vs Production stack

Architecture is identical. Only provider implementations swap.

| Component | DEMO (Mac, no GPU, free-tier rate-limited APIs) | PRODUCTION (on-prem GPU, open-source, no subscriptions) |
|-----------|----------------------------------|----------------------------------------------------------|
| **Parser / OCR** | pdfplumber + Tesseract; NVIDIA OCR free API optional | Docling / Unstructured.io (self-hosted), PaddleOCR / Tesseract |
| **Chunker** | existing `segment.py` logic | same (pure Python, no model) |
| **Embeddings** | free-tier hosted API **or** small local `bge-small` via `sentence-transformers` (runs CPU on Mac — *no rate limit, recommended for embedding 25k chunks*) | local `bge-m3` / `e5-large` / `nomic-embed` on GPU |
| **Lexical index** | **SQLite FTS5** (built-in, zero infra, no API) | OpenSearch / Elasticsearch (self-hosted) at scale; FTS5 fine up to low-millions |
| **Vector index** | **sqlite-vec** (embedded, runs on Mac, no API) | Qdrant / Milvus / pgvector (self-hosted) |
| **Reranker** | **cross-encoder `ms-marco-MiniLM-L-6-v2`** local on MPS (default, `reranker_kind="cross_encoder"`); LLM-as-judge via Google AI Studio is the `"llm"` alternative | self-hosted cross-encoder `bge-reranker-v2-m3` on GPU |
| **Generation LLM** | free-tier **NVIDIA NIM `meta/llama-3.1-70b-instruct`** (`remarks.py`) — rate-limited | local open-source LLM via vLLM/Ollama/TGI — *specific model chosen later per GPU* |
| **Ingest summaries** | **OpenRouter `meta-llama/llama-3.3-70b-instruct`** (paid, ~$0.41 for full corpus) — batched JSON, paced; falls back to Cerebras if unset | local LLM on GPU (provider layer) |
| **DB / app / UI** | SQLite + FastAPI + Next.js (unchanged) | same (Postgres optional if SQLite outgrown) |

Demo deliberately uses **SQLite FTS5 + sqlite-vec** because both are embedded in SQLite — no servers, **no API quota**, runs on the Mac, and proves the hybrid pipeline. Lexical + vector search themselves cost **zero API calls**, so rate limits only touch embedding (one-time, batchable — or done fully local), reranking, and generation. Production swaps the index engines and points the provider layer at local models. **No architectural change between the two.**

### Living within free-tier rate limits (demo only)

The current code already does most of this — keep and formalize it:

- **Bounded concurrency** — existing `GEN_CONCURRENCY` cap in `documents.py` (`ThreadPoolExecutor`) prevents firing all paragraphs at once. Tune per provider RPM.
- **Retry with backoff** — existing `OpenAI(max_retries=...)` honours `Retry-After` / 429s (`remarks.py`, `retriever.py`). Keep.
- **Throttle ingest embedding** — embedding 25k chunks over a free API will blow daily caps; **embed locally with `bge-small` on the Mac** for ingest (CPU, slow but unlimited), reserve the free API only for the small per-query embedding if at all.

  **Local embedding footprint (Mac demo).** Use **`bge-small-en-v1.5` (~130 MB)** — negligible for a Mac, and the model itself runs on CPU or Apple-Silicon MPS, no external GPU. Size breakdown:

  | Item | Disk | Notes |
  |------|------|-------|
  | `bge-small-en-v1.5` weights | **~130 MB** | auto-downloaded first run → `~/.cache/huggingface` |
  | PyTorch (`pip install sentence-transformers`) | ~2–3 GB | the real space cost, one-time |
  | Vectors in sqlite-vec | ~1.5 KB/chunk (384 dims × 4 B) | e.g. ~500k chunks ≈ ~750 MB |

  Runtime: per-query embed is milliseconds; embedding the full 25k-file corpus is a one-time minutes-to-hours CPU job, but **free and unlimited** (no rate limit) — which is the whole reason ingest stays off the API. Alternatives if needed: `all-MiniLM-L6-v2` (~90 MB, smallest) or `bge-base-en-v1.5` (~440 MB, higher quality). Production swaps to `bge-m3` / `e5-large` on the GPU via the provider layer — no code change.
- **Graceful degradation** — if the rerank API hits its limit, fall back to fused-rank order (current `_groq_rerank` already falls back to BM25 order on failure). If generation hits its limit, queue/retry rather than failing the paragraph.
- **Provider failover (optional)** — the provider layer (§3) can round-robin across multiple free keys/providers to spread load, since all are OpenAI-compatible.

---

## 3. Provider-abstraction layer (the swap mechanism)

The one thing that makes demo→production a config change, not a rewrite. Today model calls are hardcoded to OpenAI-compatible clients in `remarks.py`, `retriever.py`, `ingest.py`. We hoist them behind interfaces.

```
backend/app/providers/
    base.py          # Protocols: Embedder, Reranker, Generator, Parser, LexicalIndex, VectorIndex
    registry.py      # build_from_settings() — reads config, returns concrete impls
    embeddings/      # api_embedder.py (Voyage/OpenAI) | local_embedder.py (sentence-transformers/vLLM)
    rerank/          # llm_reranker.py (current logic) | cross_encoder.py (bge-reranker)
    generate/        # openai_compat.py (covers OpenRouter/NIM/Ollama/vLLM/TGI — all OpenAI-compatible!)
    parse/           # pdfplumber_parser.py | docling_parser.py
    index/           # fts5.py | opensearch.py    and    sqlite_vec.py | qdrant.py
```

> **Role-based config (done):** providers are configured by **role**, not vendor — `GENERATOR_*` (NVIDIA NIM), `RERANKER_*` (Google AI Studio, when `reranker_kind="llm"`), `SUMMARIZER_*` (OpenRouter Llama 3.3 70B). Legacy vendor-named vars (`OPENROUTER_*`→NIM, `GROQ_*`→Google, `CEREBRAS_*`→summarizer) remain as fallbacks in `config.py` so old `.env` files still work, but role keys take precedence.

Driven entirely by `config.py` (extends existing `Settings`):

```
PROVIDER_PROFILE = "demo" | "production"

EMBEDDER  = "api" | "local"          EMBED_MODEL = "..."   EMBED_BASE_URL = "..."
RERANKER  = "llm" | "cross_encoder"  RERANK_MODEL = "..."
GENERATOR = "openai_compat"          GEN_MODEL = "..."     GEN_BASE_URL = "..."   (Ollama/vLLM = OpenAI-compatible)
LEXICAL_INDEX = "fts5" | "opensearch"
VECTOR_INDEX  = "sqlite_vec" | "qdrant"
PARSER = "pdfplumber" | "docling"
```

Key enabler: **vLLM, Ollama, TGI all expose OpenAI-compatible APIs.** The existing `OpenAI(base_url=...)` client pattern in `remarks.py` already works against a local model — just point `base_url` at `http://localhost:11434/v1` (Ollama) or the vLLM server. So generation needs almost no new code; only embeddings + rerank + index engines get concrete swappable implementations.

`build_from_settings()` is called once at startup (`main.py`); the rest of the code depends only on the protocols.

---

## 4. Retrieval — hybrid (lexical + vector), justified for legal text

A GST audit paragraph contains **two query types simultaneously**, and each needs a different matcher:

1. **Exact statutory references** — "Section 16(2)(b)", "Rule 36(4)", "Notification 13/2017".
   → **Lexical/BM25 wins.** Embeddings blur "Section 16" vs "Section 160" and lose exact tokens. This is the current system's genuine strength — we keep it.
2. **Paraphrased facts** — taxpayer writes "credit taken on a supplier whose registration was cancelled"; the law says "input tax credit is ineligible where the supplier's registration is cancelled". Near-zero keyword overlap.
   → **Vector/semantic wins.** BM25 alone misses this entirely.

Vectorless (current) handles (1), fails (2). Pure-vector handles (2), fumbles (1). **Legal text needs both → hybrid is not optional.**

### Mechanism (extends current two-stage `retriever.py`)

```
query ─┬─ lexical search (FTS5/OpenSearch bm25)  → top-50
       └─ vector search  (sqlite-vec/Qdrant ANN) → top-50
            │
            ▼ apply metadata filter: as_of_date + scope (see §5, §7)
            ▼ RRF fuse (reciprocal rank fusion — rank-based, no score normalization)
            ▼ rerank top-N for legal relevance (LLM-judge now → cross-encoder later)
            ▼ return top_k Hits  (text, reference, source, score, cited_version)
```

The existing `retrieve()` signature and `Hit` dataclass stay; we add a `as_of_date` parameter and a vector leg. The `/reference` exact-lookup endpoint (`get_by_reference`) stays as a fast path for known citation labels.

RRF over score-weighting because the two engines produce non-comparable scores (BM25 magnitudes vs cosine); rank fusion is robust and parameter-light.

---

## 5. Effective-date / version handling

The legal-correctness requirement most RAG systems miss. A remark for a March 2021 transaction must cite Section 16 **as it stood in 2021**, not the 2023 amended text.

### Schema (extends current `gst_sections` in `db.py`)

Today `gst_sections.node_id` is **UNIQUE** — one row per section, destructive `reset_sections()` on re-ingest. Production needs **temporal versioning** (one row per section *version*):

```sql
CREATE TABLE gst_sections (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    node_id         TEXT NOT NULL,         -- "section_16"  (NO LONGER UNIQUE)
    version         INTEGER NOT NULL,      -- 1, 2, 3...
    title           TEXT NOT NULL,
    parent_node_id  TEXT,                  -- kept: metadata for filtering/display
    level           TEXT NOT NULL,         -- kept
    text            TEXT NOT NULL,
    summary         TEXT DEFAULT '',
    effective_from  DATE NOT NULL,         -- "2019-01-01"
    effective_to    DATE,                  -- "2023-06-30"; NULL = currently in force
    superseded_by   INTEGER,              -- id of next version (audit trail)
    notification_ref TEXT DEFAULT '',     -- amending notification number
    source          TEXT NOT NULL DEFAULT '',
    page_num        INTEGER DEFAULT 0,
    UNIQUE(node_id, version)
);
CREATE INDEX idx_gst_node_eff ON gst_sections(node_id, effective_from, effective_to);
```

The existing additive `_migrate()` in `db.py` is the right place to add the new columns; the `UNIQUE(node_id)` → `UNIQUE(node_id, version)` change needs a one-time table rebuild migration.

### As-of query

```sql
SELECT * FROM gst_sections
WHERE node_id = :node_id
  AND effective_from <= :as_of_date
  AND (effective_to IS NULL OR effective_to >= :as_of_date);
```

Returns exactly one version per section. In the hybrid pipeline, this becomes a **post-search metadata filter** on candidates (both indexes store `effective_from/to` as chunk metadata), so old and new versions can coexist in the indexes and the date decides which surfaces.

### Update management — append-only, never destructive

The current `reset_sections()` (wipe-all) is **fatal** at scale and for legal history. Replace with versioned upsert. When an amendment arrives (e.g. Section 16 changes effective 2023-07-01):

```sql
-- 1. Close the currently-in-force version (do NOT delete)
UPDATE gst_sections
   SET effective_to = '2023-06-30', superseded_by = :new_id
 WHERE node_id = 'section_16' AND effective_to IS NULL;

-- 2. Insert the new version
INSERT INTO gst_sections (node_id, version, text, effective_from, effective_to, notification_ref, ...)
VALUES ('section_16', 2, :new_text, '2023-07-01', NULL, 'Notif 13/2023', ...);
```

Old versions remain queryable forever. 2021 transaction → v1. 2024 → v2. Both correct. Vector/lexical indexes are updated to **add** the new version's chunks (append), never to remove old ones — the date filter handles correctness.

---

## 6. Incremental ingest pipeline (25k+, growing, unstructured, multi-source)

The current `ingest_pdfs(reset=True)` re-parses everything and wipes the table — unusable at 25k and incompatible with versioning. New pipeline:

1. **Source registry** — track each source file: hash, ingested_at, effective dates, jurisdiction. Re-ingest only changed/new files (hash diff). Add a `law_sources` table.
2. **Layout-aware parse** — replace regex-only splitting (`HEADING_RE`) with a pluggable parser (`pdfplumber` for the demo; Docling/Unstructured for varied/scanned/tabular production docs). Output: structured blocks with section/rule boundaries + tables preserved.
3. **Structural chunking** — reuse `segment.py`-style size-bounded chunking; attach metadata (act, chapter, section_no, source, page, effective dates, notification_ref).
4. **Amendment diff** — for each parsed section, compare against the in-force DB version: unchanged → skip; changed → close old + insert new (§5); brand new → insert v1. This is what makes ingest *incremental*.
5. **Batch embed** — embed only new/changed chunks via the provider-abstracted embedder; write to the vector index.
6. **Dual-index sync** — write the same new/changed chunks to both lexical (FTS5/OpenSearch) and vector (sqlite-vec/Qdrant) indexes in one transaction-guarded step so the two never drift. A `chunk_id` ties a row in `gst_sections` to its lexical + vector entries.
7. **Orchestration** — run as a background job (FastAPI BackgroundTasks for the demo, a real queue/worker — RQ/Celery/Arroyo — in production). Idempotent and resumable; re-running skips already-ingested unchanged sources.

Keep the optional **LLM summary per chunk** (improves lexical recall + feeds the embedding text) but generate it only for new/changed chunks. Summaries are **batched** (15 chunks/request, JSON array mapped back by index, per-chunk fallback on parse failure) and **paced** to the summarizer's rate limit — turning ~2,300 calls into ~160 requests (~$0.41 on OpenRouter Llama 3.3 70B).

**CLI** (`scripts/ingest_gst.py`): `--reset` (full re-chunk+summarize+embed), `--no-summary` (fast, skip LLM), `--summaries-only` (backfill missing summaries, no re-chunk), `--resummarize-judgments` (whole-doc judgment summaries). Adding a new file = run with no flags (incremental). **Never run two ingests concurrently** — racing `--reset` runs corrupt the table.

### 6a. Document-type classification, judgment handling, de-duplication

The corpus is not one homogeneous "law" set — it has three families that need different parsing, labelling, and authority. Classification is **content-aware** (`_classify_source(filename, full_text)`), run *before* chunking because doc_type drives the chunking strategy:

| doc_type | Detection | Chunking | Reference label | Authority |
|----------|-----------|----------|-----------------|-----------|
| **act / rule** | title block "…Goods and Services Tax Act/Rules, 2017", or line-start `Section N`/`Rule N` heading density | `HEADING_RE` segmentation (handles `* Section 1.` and bare `9. …`) | `Section N` / `Rule N` | 0 (canonical) |
| **judgment** | Taxmann filename (`taxmann`/`_vs_`), or neutral citation `[YYYY] N taxmann.com N`, or `X v. Y` cause-title + forum | **unstructured** (embedded `Rule 22`/`Section 29` are *citations*, not headings — heading-segmenting would shred the case) | case name → `Parties (Court)`, **never** the Taxmann citation | 1 |
| **instruction / circular / guideline** | filename keyword | unstructured | `Instruction No. X` / Subject line / filename | 1–2 (guidance) |

**Judgment specifics:** title from `_judgment_title` (parties + court); `effective_from` = the **decision date** (`_judgment_date`: citation bracket → month-name → filename token) so a 2026 ruling doesn't surface for a 2019-period audit; whole-case summary (one summary applied to every chunk of the case) avoids thin "holding not in this excerpt" continuation summaries.

**De-duplication, two layers:**
1. **Retrieval** (`_dedupe_authority`): collapses only **whole-text** normalized-hash duplicates, keeping the most authoritative copy (act > circular > instruction). Genuinely-different same-numbered provisions (CGST vs IGST Section 16) **both survive** — keep-both by design for legal accuracy.
2. **Ingest-time, judgments only** (`citation_exists`): skips a judgment whose Taxmann neutral citation already exists under a different filename (the citation is stored in `notification_ref` as an OCR-stable identity key). Same-filename re-adds are already caught by the sha256 hash-skip.

**Dataset scan is recursive** (`gather_dataset_pdfs` → `rglob`, de-duped by filename) so sub-folders (`acts/`, `rules/`, `judgments/`) are picked up automatically.

---

## 7. Per-case local-context upload (auditor's extra PDFs)

The auditor may attach a few PDFs (e.g. state notifications) relevant to **one case only**, not the global corpus.

- **Scope by document.** Reuse the upload flow in `documents.py`. Extra PDFs are parsed + chunked + embedded into a **session/document-scoped namespace** (e.g. `scope = "doc:{document_id}"`), not the global `scope = "global"` law corpus.
- **Storage.** Same `gst_sections`-style structure (or a parallel `case_context_chunks` table) tagged with `document_id` and `scope`. Lightweight, lives only as long as the case.
- **Merge at query time.** Hybrid retrieval runs over `scope IN ('global', 'doc:{document_id}')`. Case-specific provisions thus compete with — and can outrank — the global corpus for that document's paragraphs, but never leak into other cases.
- **Lifecycle.** When the document is deleted (`delete_document`), its scoped chunks and vectors are removed too (cascade), keeping the global index clean.
- **Date rules still apply.** Case-context chunks also carry `effective_from/to` (or "always applicable" if undated) and pass through the same as-of filter.

---

## 8. Phased path (status)

**Phase 0 — provider abstraction. ✅ Done.**
`providers/registry.py` builds concrete impls from config; LLM calls go through `openai_compat`. Demo↔production is a config change.

**Phase 1 — hybrid retrieval on the Mac. ✅ Done.**
`rank_bm25` replaced with **SQLite FTS5**; **sqlite-vec** vector leg + local `bge-small` embedder (MPS); RRF fusion; reranker (cross-encoder default). Runs entirely on the Mac.

**Phase 2 — effective-date versioning. ✅ Done.**
`gst_sections` migrated to versioned schema (§5); `tax_period` on documents + upload UI; `as_of_date` threaded through `retrieve()`; cited version shown in the UI.

**Phase 3 — incremental ingest. ✅ Done.**
`law_sources` registry + sha256 hash-skip + generation/supersede; destructive `reset` is now opt-in (`--reset`). Plus content-aware doc-type classification and judgment de-dup (§6a).

**Phase 4 — per-case context upload. ✅ Done.**
Scoped namespaces (`scope="doc:{id}"`) in retrieval + UI to attach case PDFs; cascade cleanup on document delete.

**Phase 5 — production hardening (when GPU box arrives). ⏳ Pending.**
Flip config: local embedder, `bge-reranker-v2-m3` cross-encoder, local LLM via vLLM/Ollama; swap FTS5→OpenSearch and sqlite-vec→Qdrant **only if** the embedded engines hit latency limits. The eval harness exists (`scripts/eval_retrieval.py` — Recall@k / MRR / nDCG); extend `GOLDEN` with real audit-paragraph→section pairs and add retrieval observability before field use.

**Known scale caveat:** ingest summaries are sequential + rate-paced; at 10k+ judgments (~50k chunks) a full `--reset` summarize is hours. Mitigations in place: skip/whole-doc judgment summaries, batching, `--summaries-only` incremental backfill. True scale needs concurrency or local GPU summaries (Phase 5).

---

## Open questions (please confirm before finalizing)

1. **Tax period granularity** — is one period per uploaded audit document sufficient as the default, with optional per-paragraph date override? Or do single documents routinely span many periods?
2. **Amendment source format** — will law updates arrive as dated official notification PDFs (parseable), or as a structured feed/spreadsheet? This decides how automated the §6 diff step can be.
3. **Corpus composition** — of the 25k+ files, roughly what split is clean text PDFs vs scanned/OCR-needed vs tables-heavy? Drives parser choice (pdfplumber vs Docling/Unstructured) for production.
4. **Concurrency** — expected number of simultaneous auditors? Affects whether SQLite suffices in production or Postgres is warranted.
5. **Citation strictness** — must every remark cite at least one provision, or is "needs manual review / no applicable provision" an acceptable terminal state (current behavior)?
