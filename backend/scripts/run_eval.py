"""Phase 1 retrieval evaluation harness (evaluation-driven redesign).

Runs the golden set (eval/golden.json) through the REAL hybrid retriever and
reports Recall@{1,3,5,10}, MRR, Precision@k, nDCG@k — overall and per category.

Measures two deterministic, local configs so retrieval quality is isolated from
reranking (the LLM reranker is nondeterministic / paid and is evaluated as a
Phase-3 change, not in the baseline):

  fused          : RRF-fused order, NO rerank (pure retrieval recall)
  cross_encoder  : RRF + local cross-encoder rerank (config default)

Models load once (cached singletons) and are shared across configs, so the whole
run is a couple of minutes on the M4.

Usage:
    .venv/bin/python scripts/run_eval.py                 # both configs, write baseline
    .venv/bin/python scripts/run_eval.py --modes fused   # one config
    .venv/bin/python scripts/run_eval.py --tag change1   # label this run
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
REPO = BACKEND.parent
EVAL_DIR = REPO / "eval"
sys.path.insert(0, str(BACKEND))

import app.rag.retriever as R  # noqa: E402
from app.config import settings  # noqa: E402
from app.providers import registry as reg  # noqa: E402

KS = (1, 3, 5, 10)
TOP_K = 10  # we always pull 10 so Recall@10 is computable


class _Passthrough:
    """No-op reranker → exposes pure fused (retrieval) order."""
    def rerank(self, query, candidates, top_k):
        return candidates[:top_k]


def set_mode(mode: str) -> None:
    reg.get_reranker.cache_clear()
    if mode == "fused":
        R.get_reranker = lambda: _Passthrough()
    elif mode in ("cross_encoder", "llm"):
        settings.reranker_kind = mode
        R.get_reranker = reg.get_reranker
    else:
        raise ValueError(f"unknown mode {mode}")


def matches(reference: str, source: str, expected: list[str]) -> bool:
    ref = reference or ""
    src = source or ""
    for e in expected:
        if e.startswith("src:"):
            if e[4:].lower() in src.lower():
                return True
        elif re.match(r"(?i)^(section|rule|schedule)\s", e):
            if re.search(rf"\b{re.escape(e)}\b", ref, re.I):
                return True
        elif e.lower() in ref.lower():
            return True
    return False


def first_rank(hits, expected) -> int | None:
    for i, h in enumerate(hits, 1):
        if matches(h.reference, h.source, expected):
            return i
    return None


def hits_in_topk(hits, expected, k) -> int:
    return sum(1 for h in hits[:k] if matches(h.reference, h.source, expected))


def eval_mode(mode: str, queries: list[dict]) -> dict:
    set_mode(mode)
    per_query = []
    t0 = time.time()
    for q in queries:
        hits = R.retrieve(q["query"], top_k=TOP_K, as_of_date=q.get("as_of"))
        fr = first_rank(hits, q["expected"])
        per_query.append({
            "id": q["id"], "category": q["category"], "query": q["query"],
            "expected": q["expected"], "first_rank": fr,
            "top3": [f"{h.reference}" for h in hits[:3]],
            "p_at_k": {str(k): hits_in_topk(hits, q["expected"], k) for k in KS},
        })
    elapsed = time.time() - t0

    def agg(rows):
        n = len(rows) or 1
        out = {}
        for k in KS:
            out[f"recall@{k}"] = sum(1 for r in rows if r["first_rank"] and r["first_rank"] <= k) / n
            out[f"P@{k}"] = sum(r["p_at_k"][str(k)] for r in rows) / (n * k)
            out[f"nDCG@{k}"] = sum(
                (1.0 / math.log2(r["first_rank"] + 1)) if r["first_rank"] and r["first_rank"] <= k else 0.0
                for r in rows) / n
        out["MRR"] = sum((1.0 / r["first_rank"]) if r["first_rank"] else 0.0 for r in rows) / n
        out["n"] = len(rows)
        return out

    cats = sorted({r["category"] for r in per_query})
    return {
        "mode": mode,
        "elapsed_s": round(elapsed, 1),
        "overall": agg(per_query),
        "by_category": {c: agg([r for r in per_query if r["category"] == c]) for c in cats},
        "per_query": per_query,
    }


def fmt_metrics(m: dict) -> str:
    return (f"R@1={m['recall@1']:.3f} R@3={m['recall@3']:.3f} R@5={m['recall@5']:.3f} "
            f"R@10={m['recall@10']:.3f} | MRR={m['MRR']:.3f} nDCG@5={m['nDCG@5']:.3f} "
            f"P@5={m['P@5']:.3f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modes", nargs="+", default=["fused", "cross_encoder"])
    ap.add_argument("--tag", default="baseline")
    ap.add_argument("--golden", default=str(EVAL_DIR / "golden.json"))
    args = ap.parse_args()

    queries = json.loads(Path(args.golden).read_text())["queries"]
    print(f"Loaded {len(queries)} golden queries from {args.golden}")

    results = {}
    for mode in args.modes:
        print(f"\n=== mode: {mode} ===")
        res = eval_mode(mode, queries)
        results[mode] = res
        o = res["overall"]
        print(f"  {fmt_metrics(o)}  ({res['elapsed_s']}s)")
        for cat, cm in res["by_category"].items():
            print(f"    {cat:16} (n={cm['n']:>3}) R@5={cm['recall@5']:.3f} MRR={cm['MRR']:.3f}")

    EVAL_DIR.mkdir(exist_ok=True)
    out_json = EVAL_DIR / f"{args.tag}_results.json"
    out_json.write_text(json.dumps(results, indent=2))

    # Markdown summary.
    lines = [f"# Retrieval eval — `{args.tag}`", "",
             f"Golden set: {len(queries)} queries. TOP_K={TOP_K}.", ""]
    lines.append("## Overall")
    lines.append("| mode | R@1 | R@3 | R@5 | R@10 | MRR | nDCG@5 | P@5 |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for mode, res in results.items():
        o = res["overall"]
        lines.append(f"| {mode} | {o['recall@1']:.3f} | {o['recall@3']:.3f} | {o['recall@5']:.3f} "
                     f"| {o['recall@10']:.3f} | {o['MRR']:.3f} | {o['nDCG@5']:.3f} | {o['P@5']:.3f} |")
    lines.append("")
    for mode, res in results.items():
        lines.append(f"## {mode} — by category")
        lines.append("| category | n | R@1 | R@5 | R@10 | MRR |")
        lines.append("|---|---|---|---|---|---|")
        for cat, cm in res["by_category"].items():
            lines.append(f"| {cat} | {cm['n']} | {cm['recall@1']:.3f} | {cm['recall@5']:.3f} "
                         f"| {cm['recall@10']:.3f} | {cm['MRR']:.3f} |")
        lines.append("")
        misses = [r for r in res["per_query"] if not r["first_rank"]]
        lines.append(f"### Misses (not in top-{TOP_K}): {len(misses)}")
        for r in misses:
            lines.append(f"- [{r['category']}] q{r['id']} exp={r['expected']} "
                         f"top3={r['top3']} « {r['query'][:60]}")
        lines.append("")

    out_md = EVAL_DIR / f"{args.tag}_results.md"
    out_md.write_text("\n".join(lines))
    print(f"\nWrote {out_json.name} and {out_md.name} to {EVAL_DIR}/")


if __name__ == "__main__":
    main()
