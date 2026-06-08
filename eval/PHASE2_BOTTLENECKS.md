# Phase 2 — Bottleneck Analysis (evidence-based)

**Source:** `eval/baseline_results.{json,md}` over 133 golden queries.
Harness: `backend/scripts/run_eval.py`. No code changed (measurement only).

---

## Baseline metrics (frozen)

| config | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 | time |
|---|---|---|---|---|---|---|---|---|
| **fused** (no rerank) | 0.654 | 0.827 | 0.865 | 0.910 | 0.750 | 0.775 | 0.466 | 26s |
| **cross_encoder** | 0.684 | 0.820 | **0.902** | **0.947** | 0.774 | 0.801 | 0.469 | 117s |

LLM reranker (live `.env`) deliberately excluded from baseline — nondeterministic, paid, was failing with 500s this session. It is a Phase-3 variable (Change 5), not the reference.

### Per-category R@5 (cross_encoder)

| category | n | R@1 | R@5 | R@10 | MRR |
|---|---|---|---|---|---|
| exact_citation | 15 | 0.867 | 1.000 | 1.000 | 0.917 |
| judgment | 4 | 1.000 | 1.000 | 1.000 | 1.000 |
| notification | 13 | 1.000 | 1.000 | 1.000 | 1.000 |
| semantic | 76 | 0.697 | 0.934 | 0.961 | 0.792 |
| date_sensitive | 5 | 0.400 | 0.800 | 0.800 | 0.540 |
| **paraphrased** | 20 | 0.300 | **0.650** | 0.850 | 0.468 |

---

## Where failures come from (attribution)

The 7 hard misses (not in top-10, cross_encoder) and the weak categories all trace to **two** root causes — both identified in Phase 0 and now confirmed empirically. **Reranking and version-selection are NOT bottlenecks.**

### Bottleneck A — Chunk noise & fragmentation (PRIMARY)

The retrieved top-3 for the misses is dominated by junk fragments instead of the real provision:

- **q69 "Blocking of electronic credit ledger" → Rule 86A: MISS.** Top hits:
  `1. Inserted (w.e.f. 01.01.2021) vide Notification No. 94/2020 - CT…`,
  `1. Inserted vide Notification No. 75/2019 - CT…`, `Rule 86 (cont. 4)`.
  → **Footnote fragments** ("Inserted vide…") and **continuation fragments** outrank the actual rule.
- **q74 / q130 "E-way bill validity" → Rule 138: MISS (twice).** Top hits:
  `2. For every 100 km. or part thereof thereafter One additional day:`,
  `4. For every 20 km. … (cont. 2)` — the **validity table got shredded into bare-number junk chunks** that outrank Rule 138 itself.
- **q19 "Reverse charge mechanism" → Section 9: MISS.** Section 9 (levy & collection) is a large, fragmented section; an instruction fragment (`8. Reporting and Monitoring (cont. 2)`) and Sections 7/13 surface instead.

**Attribution:** these are *retrieval-pool* failures — the right provision never reaches the candidate pool because ~56% of the corpus (796 `(cont.)` + 516 bare-number + footnote chunks, Phase 0 §0) competes for the same slots and the provision is split across many weak fragments. **A reranker cannot fix this — it only reorders what's retrieved.** This is the dominant lever.

### Bottleneck B — Embedding vocabulary gap / truncation (SECONDARY)

Paraphrased audit-language is the worst category (R@5 0.650, R@1 0.300):

- **q92 "claimed ITC but supplier didn't file GSTR-1 → not in GSTR-2B": MISS** (got Rule 40, instruction fragment, Rule 138).
- **q94 "Excess ITC in GSTR-3B vs GSTR-2B": MISS** (got Section 31, 17, 42).

The statute text for Rule 36(4)/Section 16 doesn't contain operational vocabulary ("GSTR-2B", "GSTR-3B", "auto-populated"), and the section body is truncated (`text[:1500]` + bge 512-token cap), so the **summary is the only place that vocabulary could live** — and continuation fragments have empty summaries. This is a recall gap on real-world phrasing, not a ranking gap.

- **q108 "no opportunity of personal hearing → Section 75": MISS** — semantic drift; "opportunity of being heard" phrasing not surfaced. Same class (embed text doesn't carry the operative phrase).

### NOT bottlenecks (ruled out by evidence)

- **Reranking:** cross-encoder *improves* R@5 0.865→0.902 and R@10 0.910→0.947 over fused. It helps; it is not the problem. (Cost: 117s vs 26s — latency is the only downside.)
- **Version / effective-date selection:** 4 of 5 date-sensitive queries pass; the one miss (q130) is the *same Rule 138 fragmentation* that fails without any date (q74). So the as-of filter is correct and not over-filtering. Effective-date is sound.
- **Exact-citation, judgment, notification retrieval:** R@5 = 1.000 across all three. Lexical (FTS) + source matching already nail these.
- **Citation generation:** not exercised by retrieval eval; Phase-0 review found it solid.

---

## Bottleneck ranking (what to fix, in order)

1. **Chunk noise + fragmentation (Bottleneck A)** — biggest, cheapest, highest-confidence win. Targets: drop footnote (`Inserted/Substituted/Omitted vide…`) chunks; drop/merge bare-number table fragments; merge `(cont.)` windows back into one whole-section chunk. Predicted gains: q69, q74, q130, q19 + lifts of low-ranked semantic hits.
2. **Embedding vocabulary/truncation (Bottleneck B)** — multi-vector (raw body windows + summary) and/or richer summary so operational phrasing (GSTR-2B/3B, "opportunity of hearing") is retrievable. Targets: paraphrased category.
3. **Reranker choice** — keep cross-encoder; switch the live `.env` off `llm`. Already a net positive; just make it the default and tune which text it scores (body, not truncated summary).

---

## Phase 3 plan (one change at a time, re-benchmark after each)

| # | Change | Targets | Cost |
|---|---|---|---|
| 1 | Remove noise chunks (footnotes, bare-number table fragments, isolated refs) | A: q69, q74, q130, q19 | re-ingest + re-embed (local) |
| 2 | Parent-child whole-section chunking (merge `(cont.)`) | A: fragmentation, MRR | re-ingest + re-summary (qwen, local) |
| 3 | Multi-vector (raw body windows + summary) | B: paraphrased | re-embed (local) |
| 4 | Hybrid tuning (FTS phrase/field-boost, RRF weights, pool sizes) | precision, MRR | config only |
| 5 | Cross-encoder reranker as default (vs LLM); score body not summary | ranking, latency | config only |

Each step: re-index → `run_eval.py --tag changeN` → diff vs baseline → keep only if metrics improve; report deltas + regressions.

**Baseline to beat:** cross_encoder R@5 **0.902**, R@10 **0.947**, MRR **0.774**; paraphrased R@5 **0.650**.
