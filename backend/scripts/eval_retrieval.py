"""Retrieval eval harness (DESIGN.md §8 / P5).

Runs a golden set of GST queries through the hybrid retriever and reports
Recall@k, MRR and nDCG@k — so index/model/config changes can be measured
instead of eyeballed. Extend GOLDEN with real audit-paragraph → section pairs.

Usage:
    .venv/bin/python scripts/eval_retrieval.py [k]
"""
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.rag.retriever import retrieve  # noqa: E402

# (query, expected reference substring). Match is case-insensitive on the hit's
# reference/title. Keep expectations specific to one provision.
GOLDEN: list[tuple[str, str]] = [
    ("conditions for taking input tax credit", "16"),
    ("interest on delayed payment of tax", "50"),
    ("e-way bill for movement of goods", "138"),
    ("contents of a tax invoice", "31"),
    ("provisional attachment to protect revenue", "83"),
    ("threshold limit for registration", "22"),
    ("composition levy scheme for small taxpayers", "10"),
    ("value of a taxable supply", "15"),
    ("time of supply of goods", "12"),
    ("blocking of electronic credit ledger", "86A"),
    ("registration cancelled credit ineligible", "16"),
    ("refund of unutilised input tax credit", "54"),
]


def _ref_matches(reference: str, expected: str) -> bool:
    # Expect a "Section N" / "Rule N" whose number equals expected (word-boundary,
    # so "16" matches "Section 16(2)" but not "160").
    return re.search(rf"\b{re.escape(expected)}\b", reference, re.I) is not None


def evaluate(k: int = 5) -> None:
    recall_hits = 0
    rr_sum = 0.0
    ndcg_sum = 0.0
    print(f"Retrieval eval — {len(GOLDEN)} queries, k={k}\n" + "-" * 60)
    for query, expected in GOLDEN:
        hits = retrieve(query, top_k=k)
        rank = next((i for i, h in enumerate(hits) if _ref_matches(h.reference, expected)), None)
        if rank is not None:
            recall_hits += 1
            rr_sum += 1.0 / (rank + 1)
            ndcg_sum += 1.0 / math.log2(rank + 2)  # single relevant doc
            status = f"hit@{rank + 1}"
        else:
            status = "MISS"
        top = hits[0].reference[:42] if hits else "(none)"
        print(f"  [{status:7}] expect ~{expected:5} | top: {top}  « {query[:34]}")
    n = len(GOLDEN)
    print("-" * 60)
    print(f"Recall@{k}: {recall_hits/n:.3f}   MRR: {rr_sum/n:.3f}   nDCG@{k}: {ndcg_sum/n:.3f}")


if __name__ == "__main__":
    evaluate(int(sys.argv[1]) if len(sys.argv) > 1 else 5)
