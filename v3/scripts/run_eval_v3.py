"""S0 — V3 eval harness. Reuses eval/golden.json + eval/holdout.json.
expected entries: 'Section N'/'Rule N' word-boundary match on hit label
(act-agnostic unless the query names an act); 'src:substr' matches judgment/
guidance labels. Usage:
    python scripts/run_eval_v3.py [--golden ../eval/holdout.json] [--tag t]
Note: FULL gate needs vectors in Qdrant; without them this measures the
FTS-only floor (dense leg adds recall).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gstrag3.retriever import retrieve  # noqa: E402

REPO = Path(__file__).resolve().parent.parent.parent


def _match(exp: str, hit) -> bool:
    if exp.startswith("src:"):
        needle = exp[4:].lower()
        hay = ((hit.source or "") + " " + (hit.label or "")).lower()
        return needle in hay or needle.replace("_", " ") in hay
    return bool(re.search(rf"(?i)\b{re.escape(exp)}\b", hit.label or ""))


def _match_q(q: dict, hits) -> bool:
    """Issue-based judgment queries (expect_kw): a hit counts when it is a
    judgment whose text carries the topic keyword — name-list membership is
    the wrong criterion when hundreds of cases are relevant (2026-07-11:
    newest-40 sample vs dense-best retrieval had ~zero overlap by chance)."""
    kws = q.get("expect_kw") or []
    for h in hits:
        if any(_match(e, h) for e in q["expected"]):
            return True
        if kws and h.kind == "judgment" and any(
                k.lower() in (h.text or "").lower() for k in kws):
            return True
    return False


def main():
    args = sys.argv[1:]
    gpath = REPO / "eval/golden.json"
    if "--golden" in args:
        gpath = Path(args[args.index("--golden") + 1])
    data = json.load(open(gpath))
    queries = data["queries"] if isinstance(data, dict) else data

    per_cat: dict[str, list] = {}
    mrr_sum = r5 = r1 = 0
    for q in queries:
        hits = retrieve(q["query"], top_k=5, as_of_date=q.get("as_of"))
        kws = q.get("expect_kw") or []
        ok_at = None
        for i, h in enumerate(hits):
            if any(_match(e, h) for e in q["expected"]) or (
                    kws and h.kind == "judgment" and any(
                        k.lower() in (h.text or "").lower() for k in kws)):
                ok_at = i
                break
        r5 += ok_at is not None
        r1 += ok_at == 0
        mrr_sum += 1.0 / (ok_at + 1) if ok_at is not None else 0.0
        per_cat.setdefault(q.get("category", "?"), []).append(ok_at is not None)
    n = len(queries)
    print(f"n={n}  R@5={r5 / n:.3f}  R@1={r1 / n:.3f}  MRR={mrr_sum / n:.3f}")
    for cat, oks in sorted(per_cat.items()):
        print(f"  {cat:16s} R@5={sum(oks) / len(oks):.3f} (n={len(oks)})")


if __name__ == "__main__":
    main()
