# Phase 0 — Current Retrieval Architecture Report

**Date:** 2026-06-06
**DB inspected:** `backend/data/app.db` (live corpus)
**Scope:** audit only. No code modified.

---

## 0. Corpus snapshot (measured, not assumed)

| Metric | Value |
|---|---|
| Total chunks (`gst_sections`) | **2342** |
| Distinct source files | 45 |
| Vector rows (`gst_vec`) | 2342 (aligned) |
| FTS rows (`gst_fts`) | 2342 (aligned) |
| Chunks with a summary | 2334 / 2342 (99.7%) |
| Avg chunk text length | 1104 chars |
| Max chunk text length | 5009 chars |

**By doc_type:** act 1569 · rule 649 · instruction 110 · judgment 11 · guideline 3
**By level:** section 1663 · rule 581 · chapter 42 · schedule 17 · document 39

**Noise / fragmentation (the headline problem):**

| Pattern | Count | % of corpus |
|---|---|---|
| `(cont. N)` continuation fragments | **796** | 34% |
| Bare-number titles (`2. For every 100 km…`) | **516** | 22% |
| Combined fragment/noise (approx, some overlap) | **~1300** | **~56%** |

Worst offenders (fragment+bare chunks per file):
`GST-Acts-and-Rules-Bare-Law.pdf` 559 · `download (2).pdf` 329 · `download (1).pdf` 152.

**Concrete fragmentation evidence:**
- `Section 16` → stored as **5 chunks** (`Section 16` + `(cont. 1..4)`).
- `Rule 89` → stored as **12 chunks** (`Rule 89` + `(cont. 1..11)`).
- `Section 2` (definitions) → **6+ chunks**.

So a single provision competes against itself as many fragments in the candidate pool, and continuation fragments carry an **empty summary** (set to `""` in `_chunk_section`).

---

## 1. Chunking strategy

**File:** `backend/app/rag/ingest.py`

- Extract: `pdfplumber` page-by-page → `_clean()` (de-hyphenate, collapse whitespace).
- Classify first (`_classify_source`) → routes parse strategy.
- **Statute (act/rule):** `HEADING_RE` regex splits on `Section/Rule/Chapter/Schedule N` and bare `N. Title`. Each heading→next-heading span becomes one section node.
  - `_chunk_section`: keeps a section whole **up to `_SECTION_MAX=2400` chars**; longer sections are split into `~_WINDOW=1800`-char windows titled `Section X (cont. i)` with `summary=""`. ← source of the 796 continuation fragments.
  - Page-number bleed stripped from bare-number titles.
  - Guard: if captured sections cover < 40% of the doc, fall back to unstructured chunking.
- **Judgments:** never heading-segmented (embedded "Rule 22" are citations, not structure). `_chunk_unstructured` packs ~900-char blocks under the case-name title.
- **Instructions/circulars/guidelines:** `_chunk_unstructured` ~900-char blocks under an `Instruction No. X` / `Subject:` label.
- node_ids made globally unique via `_scope_node_ids` (`{src}__g{gen}__{title}__{i}`).

**Assessment:** the *intent* is whole-section anchoring, but `_SECTION_MAX=2400` shreds every long/important provision (16, 17, 89, 2…) into `(cont.)` fragments — defeating the intent exactly where it matters most. Bare-number heading detection misfires on tables/lists (`2. For every 100 km…`), producing 516 junk "provisions".

---

## 2. Embedding pipeline

**Files:** `ingest._build_indexes`, `providers/embeddings/local_embedder.py`

- Model: **`BAAI/bge-small-en-v1.5`**, 384-dim, normalized, local (MPS/CPU). sentence-transformers, ~512-token max sequence.
- **Embedded text per chunk:**
  ```
  "{title}. {title}. {summary or ''} {text[:1500]}"
  ```
  Title duplicated (recall boost), then summary, then body **truncated to 1500 chars**.
- Batch 64, written to `gst_vec`.

**Assessment (correction to a common assumption):** the system is **not** summary-only — it embeds title + summary + body. But:
1. **Body truncated to 1500 chars** *and* the model truncates to ~512 tokens (~2000 chars). For a 5009-char section, the tail (e.g. the back half of Section 17(5)'s blocked-credit list, later definitions in Section 2) is **never embedded** → semantically unretrievable.
2. Continuation fragments have **empty summary**, so they embed as title+body only — weak vectors with no semantic gloss.
3. One vector per chunk; multi-topic sections get a blurred centroid.

---

## 3. Retrieval strategy

**File:** `backend/app/rag/retriever.py`

1. **Lexical (FTS5/BM25):** `_POOL=60` candidates.
2. **Vector (sqlite-vec KNN):** `_POOL=60` candidates.
3. **RRF fuse** (`_RRF_K=60`), rank-based, no score normalization.
4. Pull `pool_n = _RERANK_POOL*(2 or 3)` = 80–120 fused ids → fetch rows.
5. Filter: `scope` (global + case scope) → `as_of_date` (`_in_force`) → `_dedupe_authority` → trim to `_RERANK_POOL=40`.
6. Rerank → `top_k` (default **4**).

**FTS query construction (`providers/index/fts5.py`):**
```python
tokens = re.findall(r"[A-Za-z0-9]+", text.lower())   # "Section 16(2)(b)" → section,16,2,b
return " OR ".join(f'"{t}"' for t in tokens)
```
- Pure **OR** of bare tokens, including numbers. `"16"`, `"2"` match hundreds of chunks. No phrase, no AND, no field boosting (title vs body weighted equally). Sub-section structure `(2)(b)` is destroyed → cannot pin `Section 16(2)`.
- Default `unicode61` tokenizer splits on all punctuation → `RFD-01`, `17(5)` lose structure.

**Vector:** sqlite-vec brute-force KNN over normalized vectors (cosine via L2).

**Assessment:** hybrid skeleton is sound (FTS+vector+RRF+rerank). Weaknesses: noisy lexical leg (token-OR), no field weighting, recall capped upstream by fragmentation + embed truncation.

---

## 4. Reranking strategy

**Files:** `providers/rerank/{cross_encoder,llm_reranker}.py`, `config.py`, `.env`

- **Config default:** `cross_encoder` (`cross-encoder/ms-marco-MiniLM-L-6-v2`).
- **Live `.env`:** `RERANKER_KIND=llm` → **LLM-as-judge is what actually runs** (OpenRouter/NVIDIA endpoint). Non-deterministic; observed 500/429 failures this session; fails soft to fused order.
- Cross-encoder scores `(query, (summary or text)[:512])` — i.e. ranks on **summary when present, truncated to 512 chars**, not full body.
- LLM reranker scores on `summary or text[:200]`, returns node_id JSON.

**Assessment:** reranker only reorders the pool — cannot recover a provision that fragmentation/truncation kept out. Live LLM reranker is the weakest production choice (latency, nondeterminism, parse failures). Cross-encoder should rank on **body**, not truncated summary.

---

## 5. Citation generation

**Files:** `services/remarks.py`, `routers/rag.py`

- Generation grounded: model may cite **only** `_allowed_refs(hits)` (cleaned retrieved titles), verbatim.
- `_clean_ref` strips `(cont. N)`, `.pdf` tails, leading bare numbers, normalizes `Section/Rule` case, reduces `Notification No. X`.
- `_references()` extracts `Section/Rule N(...)` from remark prose + model's ref, **grounds against retrieved refs** (drops phantom citations), de-dupes, drops bare `Section 16` when `Section 16(2)` present.
- `routers/rag.py` `_split_refs` resolves compound refs (`Section 17(1) and Rule 42`); `get_by_reference` strips sub-section → base title match → body LIKE, with `as_of` filter.

**Assessment:** grounding + cleaning is solid and is the system's strongest part. But citation granularity = **chunk title**, which is `Section 16` even when the body is `16(2)`-specific; sub-section precision is reconstructed at display time from prose, not from retrieval metadata.

---

## 6. Effective-date handling

**Files:** `retriever._in_force`, `store.get_by_reference`, `ingest._classify_source`, `db.py`

- Columns: `effective_from`, `effective_to`, `version`, `superseded_by`.
- `effective_from`: acts/rules → `GST_START` (2017-07-01); judgments → decision date; instructions → filename date.
- Retrieval `_in_force(as_of_date)` filters by ISO-string date comparison; `get_by_reference` honors `as_of`.
- Incremental ingest: changed file → new generation, previous generation's in-force rows closed (`supersede_source`) the day before new effective date.

**Assessment:** mechanism present and correct in shape, but **untested** by any benchmark, and most law sits at a single `GST_START` version (no real amendment history ingested yet), so date-correctness is largely unexercised.

---

## 7. Judgment & notification ingestion

- **Judgments (11 chunks, 4 cases):** `_looks_like_judgment` (filename keyword / Taxmann citation / cause-title+forum). Title = `Parties (Court)`, never the Taxmann citation. Decision date extracted. De-dup by Taxmann neutral citation (`citation_exists`). Chunked unstructured ~900 chars.
- **Notifications/instructions/circulars/guidelines (113 chunks):** classified by filename/title; unstructured chunking; label from `Instruction No.`/`Subject`. Authority tier 1–2.

**Assessment:** judgment handling is well-designed (display name vs metadata citation). But notifications that **amend a section** are stored as separate documents — retrieving the section does **not** surface the amending notification (no cross-link).

---

## 8. Metadata schema (`gst_sections`)

`id, node_id, version, title, parent_node_id, level, page_num, text, source, doc_type, scope, summary, effective_from, effective_to, superseded_by, notification_ref`.
Indexes: `level`; `(node_id, effective_from, effective_to)`.
Virtual: `gst_fts(title, summary, text)` external-content; `gst_vec(embedding float[384])`.

`parent_node_id` exists but only links chapter→section — **not used for parent-child retrieval** (continuation fragments are siblings with mangled ids, not children of a parent section).

---

## 9. Known weaknesses (ranked by likely retrieval impact)

1. **Fragmentation (~56% noise).** 796 `(cont.)` + 516 bare-number chunks. Key provisions split (16→5, 89→12, 2→6). Provisions compete against their own fragments; continuation fragments have empty summaries and weak vectors. **Primary recall suspect.**
2. **Embed truncation.** body `[:1500]` + 512-token model cap → tails of long provisions unretrievable by vector (17(5) list, 2 definitions).
3. **Noisy lexical leg.** FTS = OR of bare tokens incl. numbers; no phrase/AND/field-boost; sub-section structure destroyed; default tokenizer mangles `17(5)`, `RFD-01`.
4. **LLM reranker live** (`.env`), nondeterministic + failure-prone; reorders only. Cross-encoder ranks on truncated summary, not body.
5. **No real eval coverage.** `eval_retrieval.py` GOLDEN = 12 generic queries, substring match, no judgment/notification/date/paraphrase cases.
6. **Authority dedupe is full-text md5** → never collapses fragments of the same provision (each `(cont.)` has different text).
7. **No parent-child / cross-reference / amendment linkage.**
8. **Single vector per multi-topic section** → centroid blur.

---

## 10. Baseline metric targets (set in Phase 1)

The existing harness reports Recall@5 / MRR / nDCG over 12 queries with substring matching. Phase 1 replaces it with: Recall@{1,3,5,10}, MRR, Precision@k, nDCG@k over a **≥100-question golden set** spanning semantic / exact-citation / paraphrased / date-sensitive / judgment / notification queries. That run is the frozen **baseline** all Phase-3 changes are measured against.
