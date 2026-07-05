#!/usr/bin/env python3
"""V2 retrieval eval — SAME scorer as V1's run_eval.py, run against the V2
retriever, on the SAME golden + holdout sets. Directly comparable numbers.

V1 locked baseline (golden, cross_encoder): R@5 0.925, MRR 0.764.

Usage:
  python scripts/run_eval_v2.py                    # golden + holdout, full stack
  python scripts/run_eval_v2.py --modes fused      # no rerank (pure retrieval)
  python scripts/run_eval_v2.py --tag v2_baseline
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
REPO = V2.parent
EVAL_DIR = REPO / "eval"
sys.path.insert(0, str(V2))

from gstrag import retriever as R          # noqa: E402
from gstrag.config import settings         # noqa: E402
from gstrag.db import get_conn             # noqa: E402

KS = (1, 3, 5, 10)
TOP_K = 10

_META_CACHE: dict[int, tuple[str, str]] = {}


def _meta_of(chunk_id: int) -> tuple[str, str]:
    """(source_filename, chunk_title). V2 judgment sources are numeric Taxmann
    HTML names; party names live in the chunk TITLE — golden 'src:Party_Name'
    and bare 'Party Name' expectations must match against the title too,
    otherwise correctly-retrieved cases score 0 (V2 chips show neutral
    citations, not party names)."""
    if chunk_id not in _META_CACHE:
        with get_conn() as conn:
            r = conn.execute(
                "SELECT s.filename, c.title FROM chunks c"
                " JOIN sources s ON s.id=c.source_id WHERE c.id=?",
                (chunk_id,)).fetchone()
        _META_CACHE[chunk_id] = (r[0], r[1]) if r else ("", "")
    return _META_CACHE[chunk_id]


def matches(hit, expected: list[str]) -> bool:
    ref = hit.reference or ""
    src, title = _meta_of(hit.chunk_id)
    for e in expected:
        if e.startswith("src:"):
            needle = e[4:].lower()
            if (needle in src.lower()
                    or needle.replace("_", " ") in title.lower()
                    or needle.replace("_", " ") in ref.lower()):
                return True
        elif re.match(r"(?i)^(section|rule|schedule)\s", e):
            if re.search(rf"\b{re.escape(e)}\b", ref, re.I):
                return True
        elif e.lower() in ref.lower() or e.lower() in title.lower():
            return True
    return False


def first_rank(hits, expected) -> int | None:
    for i, h in enumerate(hits, 1):
        if matches(h, expected):
            return i
    return None


def agg(rows):
    n = len(rows) or 1
    out = {}
    for k in KS:
        out[f"recall@{k}"] = sum(1 for r in rows if r["fr"] and r["fr"] <= k) / n
        out[f"nDCG@{k}"] = sum((1.0 / math.log2(r["fr"] + 1))
                               if r["fr"] and r["fr"] <= k else 0.0 for r in rows) / n
    out["MRR"] = sum((1.0 / r["fr"]) if r["fr"] else 0.0 for r in rows) / n
    out["n"] = len(rows)
    return out


def eval_set(name: str, queries: list[dict], mode: str) -> dict:
    if mode == "fused":
        R.rerank = lambda q, c: c            # passthrough — pure fused order
    per = []
    t0 = time.time()
    for q in queries:
        try:
            hits = R.retrieve(q["query"], top_k=TOP_K, as_of_date=q.get("as_of"))
        except Exception as exc:
            print(f"  q{q['id']} ERROR: {exc}")
            hits = []
        fr = first_rank(hits, q["expected"])
        per.append({"id": q["id"], "category": q.get("category", "?"),
                    "expected": q["expected"], "fr": fr,
                    "top3": [h.reference for h in hits[:3]],
                    "query": q["query"][:80]})
    elapsed = time.time() - t0
    cats = sorted({r["category"] for r in per})
    return {"set": name, "mode": mode, "elapsed_s": round(elapsed, 1),
            "overall": agg(per),
            "by_category": {c: agg([r for r in per if r["category"] == c])
                            for c in cats},
            "per_query": per}


def fmt(m):
    return (f"R@1={m['recall@1']:.3f} R@3={m['recall@3']:.3f} "
            f"R@5={m['recall@5']:.3f} R@10={m['recall@10']:.3f} "
            f"MRR={m['MRR']:.3f} nDCG@5={m['nDCG@5']:.3f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modes", nargs="+", default=["full"],
                    choices=["full", "fused"], help="full = CE blend; fused = no rerank")
    ap.add_argument("--tag", default="v2")
    ap.add_argument("--sets", nargs="+", default=["golden", "holdout"])
    args = ap.parse_args()

    print(settings.echo())
    results = {}
    for mode in args.modes:
        for name in args.sets:
            data = json.loads((EVAL_DIR / f"{name}.json").read_text())
            queries = data["queries"] if isinstance(data, dict) else data
            print(f"\n=== {name} ({len(queries)} queries) mode={mode} ===")
            res = eval_set(name, queries, mode)
            results[f"{name}_{mode}"] = res
            print(f"  {fmt(res['overall'])}  ({res['elapsed_s']}s)")
            for cat, cm in res["by_category"].items():
                print(f"    {cat:16} (n={cm['n']:>3}) "
                      f"R@5={cm['recall@5']:.3f} MRR={cm['MRR']:.3f}")
            misses = [r for r in res["per_query"] if not r["fr"]]
            print(f"  misses: {len(misses)}")
            for r in misses[:10]:
                print(f"    [{r['category']}] q{r['id']} exp={r['expected']}"
                      f" top3={r['top3']}")

    out = EVAL_DIR / f"{args.tag}_results.json"
    out.write_text(json.dumps(results, indent=2))
    print(f"\nWrote {out}")
    print("\nV1 locked golden baseline for comparison: R@5=0.925 MRR=0.764")


if __name__ == "__main__":
    main()
