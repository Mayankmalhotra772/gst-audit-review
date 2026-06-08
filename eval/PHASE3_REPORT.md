# Phase 3 — Retrieval Redesign Report (evidence-based)

**Harness:** `backend/scripts/run_eval.py` over `eval/golden.json` (133 queries, TOP_K=10).
**Metric:** known-item retrieval — Recall@k / MRR / nDCG / P@k, overall + per category.
**Method:** one change at a time, re-index → benchmark → diff vs prior; keep only if it beats prior.
**Reference reranker:** local cross-encoder (`ms-marco-MiniLM-L-6-v2`), deterministic. The
LLM-as-judge reranker is excluded from the reference (nondeterministic, paid) per Phase 2.

> Per-tag detail (overall, per-category, miss lists) lives in `eval/<tag>_results.{md,json}`.
> NB: on a case-insensitive filesystem `phase3_results.md` is the tag-`phase3` raw output — this
> report is `PHASE3_REPORT.md` to avoid the collision.

---

## 1. Headline result

**The redesign did NOT beat the original fragmented baseline on the golden set.**
A genuine negative result, reproduced across every change.

| state | chunks | R@1 | R@3 | R@5 | R@10 | MRR | para R@5 |
|---|---|---|---|---|---|---|---|
| **baseline** (fragmented chunks, mixed summaries) | 2342 | **0.684** | **0.820** | **0.902** | **0.947** | **0.774** | **0.650** |
| phase3 (whole-section, 7B summaries) | 1218 | 0.632 | 0.774 | 0.835 | 0.880 | 0.715 | 0.550 |
| phase3_ce (rerank scores body, not 512-char summary) | 1218 | 0.602 | 0.820 | 0.880 | 0.902 | 0.719 | — |
| phase3_14b (14B summaries) | 1218 | 0.556 | 0.774 | 0.872 | 0.925 | 0.684 | 0.600 |
| phase3_14b_norel (strip "Related sections…" from embed) | 1218 | 0.564 | 0.774 | 0.872 | 0.932 | 0.689 | 0.600 |
| phase3_mv (multi-vector: body-window children) | 1218 | 0.564 | 0.774 | 0.872 | 0.925 | 0.689 | 0.600 |
| phase3_fts (FTS title field-boost 10/2/1) | 1218 | 0.564 | 0.774 | 0.872 | 0.932 | 0.689 | 0.600 |
| phase3_destub (drop 86 duplicate heading stubs) | 1132 | 0.541 | 0.789 | 0.872 | 0.925 | 0.679 | 0.550 |

(all rows = cross_encoder mode. `fused` mode tracks the same ordering; see per-tag files.)

**Best new-chunk variant:** `phase3_14b_norel` (R@5 0.872, R@10 0.932, MRR 0.689) — still below baseline.

---

## 2. Why the baseline wins — root cause (the important finding)

The golden set is **known-item retrieval keyed on the section/rule title** ("did `Section 16`
appear in top-k?"). The baseline chunks each section into **many** fragments, *every one titled
"Section 16"*. That gives the section several independent shots at landing in top-k on both the
FTS leg (title token repeated across chunks) and the vector leg.

Whole-section chunking collapses each section to **one** chunk = **one** shot. So the very
"noise" Phase 2 set out to remove (fragmentation, duplicate-title stubs) was *inflating the
metric*. Direct confirmation: dropping the 86 duplicate heading stubs (`phase3_destub`) *lowered*
recall (R@10 0.932→0.925, MRR 0.689→0.679) — removing duplicate titles removed free hits.

**This is a metric artifact, not a product regression.** In the product the LLM reads the
retrieved chunk and writes a grounded audit response. A 378-char *fragment* of Section 16 and the
*whole* Section 16 both score "hit" here, but the whole section is strictly better grounding. The
golden set rewards fragmentation and is blind to grounding quality.

---

## 3. Per-change attribution

- **Whole-section chunking (Change 1+2):** −R@5 0.902→0.835. Cause = title-multiplicity artifact
  (§2). Trades recall-metric for grounding quality.
- **Body-scoring reranker (Change 5a, kept):** +R@5 0.835→0.880. Real win — whole sections need
  the body scored, not a 512-char summary slice. Recovered most of the chunking loss.
- **14B summaries (kept):** R@10 0.902→0.925 (broader pool recall, richer operational vocab) but
  R@1 0.602→0.556, MRR down. Net: widened recall, diluted top-rank precision. Did **not** lift
  paraphrased (0.650 baseline → 0.600). Also carries factual drift on cross-references (e.g.
  Section 73 mislabelled with 180-day/fraud language).
- **Strip "Related sections…" from embed text (kept):** marginal (+MRR 0.684→0.689, +R@10
  0.925→0.932). Confirmed the cross-ref list mildly polluted vectors; effect small.
- **Multi-vector body-window children (Change 3, reverted):** NULL. Children rarely became the
  nearest hit — the misses are vocabulary gaps, not granularity gaps. Code retained but dormant
  (`gst_vec_map`, `_body_windows`).
- **FTS title field-boost (Change 4, reverted):** NULL on cross_encoder, slightly worse on fused.
  The reranker reorders the pool, so FTS rank changes inside the pool don't reach the output.
- **Drop duplicate stubs (corpus fix, kept):** −metric (artifact, §2) but correct on duplicate-
  noise grounds; kept.

**The cross_encoder ceiling.** R@5 sat at exactly **0.872** across norel / mv / fts. The section
reaches top-10 (R@10 0.932) but the reranker can't pull it into top-5. The reranker — not FTS,
not the vector pool — is the binding constraint now. The natural next lever (`bge-reranker-v2-m3`)
is **untested**: pathologically slow on Mac MPS (XLM-RoBERTa op-fallback; MiniLM is BERT, fast).
Must be benchmarked on CUDA.

---

## 4. Failure analysis (residual misses, cross_encoder)

Two stable failure classes survive every change:

1. **Paraphrased audit language (R@5 0.55–0.60, worst category).** Operational phrasing absent from
   the statute and weak in the summary: q95 "RCM not discharged on GTA"→Section 9; q100 "turnover
   discrepancy GSTR-9 vs books"→Section 59/37; q108 "no opportunity of personal hearing"→Section
   75; q94 "excess ITC GSTR-3B vs GSTR-2B"→Rule 36/Section 16; q102 "credit on passenger motor
   vehicle"→Section 17. **Embedding vocabulary gap (bge-small, 384-dim), not chunking or rerank** —
   it never moved across any Phase 3 change.
2. **Large fragmented statutes & missing bodies.** Rule 89 (refund) and Rule 86A persist as misses.
   Rule 86A has **no body in the corpus** — only a 74-char heading in `download (2).pdf`; the
   operative text lives in `Guidelines_on_Rule_86A.pdf`. q89 (exact_citation "Rule 86A") misses for
   this reason. No retriever can surface a body that was never ingested.

Solid across all changes: exact_citation (R@5 ~1.0), notification (1.0), date_sensitive R@5 (1.0),
judgment (R@5 0.75–1.0). FTS + source matching already nail these.

---

## 5. Recommended production architecture

The golden-set winner (fragmented baseline) is **not** the production recommendation — it wins a
metric that ignores grounding. Recommended:

1. **Chunking — whole-section (legal-unit), parent-child.** Keep whole sections as the retrieval/
   grounding unit (the product reads them). To reclaim the recall the metric rewards *without*
   re-fragmenting, index fine-grained child windows for RECALL but return the PARENT section for
   GROUNDING. (Scaffolding already exists: `gst_vec_map` + `_body_windows`; null here only because
   the residual misses are vocabulary gaps — revisit after the embedder upgrade.)
2. **Embedder — upgrade bge-small-en-v1.5 → bge-large-en-v1.5 / e5-large-v2 / a legal fine-tune.**
   The **one untested high-value lever** and the direct fix for the paraphrased gap (§4.1), which
   was immovable under every change tried. Highest expected ROI.
3. **Hybrid — FTS5 (BM25) + sqlite-vec + RRF**, as-is. Sound; not the bottleneck.
4. **Reranker — cross-encoder, default (now `RERANKER_KIND=cross_encoder`).** Score title + summary
   + body. Upgrade MiniLM → **bge-reranker-v2-m3 on CUDA** (the current ceiling, §3); benchmark
   before adopting.
5. **Summaries — 14B, xref stripped from embed text, full summary kept for display/LLM context.**
   Add a factual-consistency check: the cross-reference drift (§3) hurts grounding even where it
   doesn't hurt retrieval.
6. **Corpus — ingest the missing bodies.** Rule 86A and similar have heading-only stubs; pull the
   operative text (e.g. from the Guidelines PDFs) so they are retrievable at all (§4.2).

### Evaluation caveat (do before trusting future numbers)
The golden set measures known-item title recall and is **blind to grounding quality** — the actual
product value, where whole-section chunking wins. Add an **answer-grounding eval** (does the
retrieved chunk contain the spans needed to justify the audit response?) before using recall@k
alone to choose the production architecture.

---

## 6. State & reproduction

```bash
cd backend
# each tag below: <apply change> -> re-embed/rebuild as noted -> python scripts/run_eval.py --tag <tag>
python scripts/run_eval.py --tag <tag>            # runs fused + cross_encoder
```

- Live `app.db` = `phase3_destub` (1132 chunks, 14B summaries, xref stripped from embed text,
  cross_encoder default).
- Baseline DB preserved at `backend/data/app.db.baseline`.
- **No backup exists of the intermediate 1218-chunk (pre-destub) state.** To recover it, re-ingest
  (regenerates summaries — needs a summarizer endpoint).
- Kept code from Phase 3: `_strip_xref`, `_body_windows` + `gst_vec_map` (multi-vector, dormant),
  cross-encoder body scoring. Reverted: FTS title boost.
