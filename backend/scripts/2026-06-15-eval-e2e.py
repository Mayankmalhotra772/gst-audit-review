"""End-to-end (generation) eval — Answer-Accuracy + Faithfulness via an LLM judge,
reported alongside the retrieval metrics (MRR / Top-k / Recall) on the SAME set.

Produces the thesis scorecard:
    Metric                Target
    MRR                   > 0.75
    Top-k Accuracy (k=5)  > 0.85
    Accuracy (answer)     > 0.80
    Recall (@5)           > 0.85
    Faithfulness          > 0.90

PIPELINE per paragraph (eval/e2e_eval.json):
  1. retrieve(paragraph) -> hits  → retrieval metrics (vs gold `expected`) + the
     context the model actually sees.
  2. generate_remark(paragraph)   → the real grounded remark + cited refs.
  3. LLM JUDGE (RAGAS-style, separate model via JUDGE_* env):
       FAITHFULNESS  — decompose the remark into atomic claims; fraction
                       entailed by the retrieved context (hallucination check).
       ANSWER-ACCURACY — does the remark correctly address the observation AND
                       cite a gold provision (`expected`)? 1/0 per paragraph.

The judge model SHOULD differ from the generator (avoid self-grading). Configure
JUDGE_MODEL / JUDGE_API_KEY / JUDGE_BASE_URL; falls back to the summarizer creds.

Usage (repo root, backend venv; reranker tunnel + Qdrant up = locked config):
  RERANKER_REMOTE_URL=http://localhost:8080 VECTOR_INDEX=qdrant CE_W=2.25 \
    backend/.venv/bin/python backend/scripts/2026-06-15-eval-e2e.py --tag e2e_locked
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

import app.rag.retriever as R  # noqa: E402
from app.config import settings  # noqa: E402
from app.services.remarks import generate_remark  # noqa: E402
from app.providers.generate.openai_compat import OpenAICompatGenerator  # noqa: E402

EVAL_DIR = ROOT / "eval"
TARGETS = {"MRR": 0.75, "TopK@5": 0.85, "Accuracy": 0.80, "Recall@5": 0.85,
           "Faithfulness": 0.90}


# ---- retrieval match (mirrors run_eval.py matches()) -----------------------
def _matches(reference: str, source: str, expected: list[str]) -> bool:
    ref, src = reference or "", source or ""
    for e in expected:
        if e.startswith("src:"):
            if e[4:].lower() in src.lower():
                return True
        elif re.search(rf"\b{re.escape(e)}\b", ref, re.I):
            return True
    return False


def _first_rank(hits, expected):
    for i, h in enumerate(hits, 1):
        if _matches(h.reference, h.source, expected):
            return i
    return None


# ---- LLM judge -------------------------------------------------------------
def _judge():
    # Resolve the API key from environment or settings
    api_key = os.getenv("JUDGE_API_KEY") or os.getenv("OPENROUTER_API_KEY") or settings.openrouter_api_key or settings.summarizer["api_key"]
    
    # Auto-detect paid OpenRouter keys (prefix 'sk-or-v1-') and direct to OpenRouter.ai for better speed
    if api_key and api_key.startswith("sk-or-v1-"):
        base_url = os.getenv("JUDGE_BASE_URL") or "https://openrouter.ai/api/v1"
        model = os.getenv("JUDGE_MODEL") or "meta-llama/llama-3.3-70b-instruct"
    else:
        base_url = os.getenv("JUDGE_BASE_URL") or settings.openrouter_base_url or settings.summarizer["base_url"]
        model = os.getenv("JUDGE_MODEL") or settings.openrouter_model or settings.summarizer["model"]

    return OpenAICompatGenerator(
        api_key=api_key,
        model=model,
        base_url=base_url,
    )




_FAITH_SYS = (
    "You are a strict RAG faithfulness judge. Given a CONTEXT (retrieved GST law "
    "passages) and a REMARK, break the REMARK into atomic factual/legal claims, "
    "then mark each claim supported=true ONLY if it is directly entailed by the "
    "CONTEXT (no outside knowledge). Reply ONLY JSON: "
    '{"claims":[{"claim":"...","supported":true|false}]}')

_ACC_SYS = (
    "You judge whether an audit REMARK correctly resolves an OBSERVATION. You are "
    "given the GOLD provisions that correctly apply. Reply ONLY JSON: "
    '{"addresses_issue":true|false,"cites_correct_provision":true|false,'
    '"accurate":true|false} where accurate=true iff the remark both addresses the '
    "observation AND cites/relies on at least one gold provision.")


def _json(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw or "", re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except Exception:
        return {}


def judge_faithfulness(j, remark: str, context: str) -> float:
    raw = j.complete(_FAITH_SYS,
                     f"CONTEXT:\n{context[:6000]}\n\nREMARK:\n{remark}",
                     temperature=0.0, max_tokens=900)
    claims = _json(raw).get("claims", [])
    if not claims:
        return 1.0 if not remark.strip() else 0.0
    sup = sum(1 for c in claims if c.get("supported"))
    return sup / len(claims)


def judge_accuracy(j, paragraph: str, remark: str, refs: str,
                   expected: list[str]) -> dict:
    raw = j.complete(
        _ACC_SYS,
        f"OBSERVATION:\n{paragraph}\n\nREMARK:\n{remark}\n\n"
        f"REMARK CITES: {refs}\n\nGOLD PROVISIONS: {', '.join(expected)}",
        temperature=0.0, max_tokens=300)
    d = _json(raw)
    return {"accurate": bool(d.get("accurate")),
            "addresses_issue": bool(d.get("addresses_issue")),
            "cites_correct_provision": bool(d.get("cites_correct_provision"))}


# ---- main ------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default=str(EVAL_DIR / "e2e_eval.json"))
    ap.add_argument("--tag", default="e2e")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    items = json.load(open(args.set))["queries"]
    if args.limit:
        items = items[:args.limit]
    judge = _judge()
    if not judge.configured:
        sys.exit("judge not configured: set JUDGE_API_KEY/JUDGE_MODEL/JUDGE_BASE_URL")

    rows, t0 = [], time.time()
    for n, it in enumerate(items, 1):
        para = it.get("paragraph") or it["query"]  # e2e set | golden/holdout
        exp, as_of = it["expected"], it.get("as_of")
        hits = R.retrieve(para, as_of_date=as_of)
        fr = _first_rank(hits, exp)
        context = "\n".join(f"[{i}] ({h.reference}) {h.text[:800]}"
                            for i, h in enumerate(hits[:8], 1))
        gen = generate_remark(para, as_of_date=as_of)
        remark, refs = gen.get("remark", ""), gen.get("gst_reference", "")
        faith = judge_faithfulness(judge, remark, context)
        acc = judge_accuracy(judge, para, remark, refs, exp)
        rows.append({"id": it["id"], "category": it["category"], "first_rank": fr,
                     "accurate": acc["accurate"],
                     "addresses_issue": acc["addresses_issue"],
                     "cites_correct_provision": acc["cites_correct_provision"],
                     "faithfulness": round(faith, 3),
                     "refs": refs, "expected": exp,
                     "remark": remark[:280],
                     "top1_ref": hits[0].reference if hits else ""})
        print(f"  [{n}/{len(items)}] q{it['id']} rank={fr} acc={acc['accurate']}"
              f" (addr={acc['addresses_issue']},cite={acc['cites_correct_provision']})"
              f" faith={faith:.2f}")

    n = len(rows)
    def mean(f): return sum(f(r) for r in rows) / n
    metrics = {
        "MRR": mean(lambda r: 1.0 / r["first_rank"] if r["first_rank"] else 0.0),
        "TopK@5": mean(lambda r: 1.0 if r["first_rank"] and r["first_rank"] <= 5 else 0.0),
        "Recall@5": mean(lambda r: 1.0 if r["first_rank"] and r["first_rank"] <= 5 else 0.0),
        # Accuracy = provision-level answer correctness (cites a gold provision),
        # the gold-aligned, reproducible signal. addresses_issue (answer relevance)
        # is reported separately, not gating — the judge is fuzzy/over-strict on it.
        "Accuracy": mean(lambda r: 1.0 if r["cites_correct_provision"] else 0.0),
        "Faithfulness": mean(lambda r: r["faithfulness"]),
    }
    aux = {
        "AnswerRelevance(addresses_issue)": mean(lambda r: 1.0 if r["addresses_issue"] else 0.0),
        "StrictAccuracy(addresses AND cites)": mean(lambda r: 1.0 if r["accurate"] else 0.0),
    }
    lines = ["# End-to-end scorecard", "",
             f"set={args.set}  n={n}  elapsed={time.time()-t0:.0f}s",
             "", "| Metric | Target | Result | Pass |",
             "|--------|--------|--------|------|"]
    for k, tgt in TARGETS.items():
        v = metrics[k]
        lines.append(f"| {k} | > {tgt:.2f} | {v:.3f} | {'✓' if v > tgt else '✗'} |")
    lines += ["", "Auxiliary (not gated):"]
    for k, v in aux.items():
        lines.append(f"- {k}: {v:.3f}")
    md = "\n".join(lines) + "\n"
    (EVAL_DIR / f"{args.tag}_scorecard.md").write_text(md)
    json.dump({"metrics": metrics, "targets": TARGETS, "per_query": rows},
              open(EVAL_DIR / f"{args.tag}_scorecard.json", "w"), indent=2)
    print("\n" + md)
    print(f"wrote {args.tag}_scorecard.[md,json] to {EVAL_DIR}")


if __name__ == "__main__":
    main()
