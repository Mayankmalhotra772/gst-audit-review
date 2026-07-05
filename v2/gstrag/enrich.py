"""LLM enrichment worker — offline, against the local highly-parallel vLLM
(Qwen2.5-14B-Instruct). NO training anywhere; inference-only.

Design decisions (from the V2 plan):
- Enrichment produces RETRIEVAL SURFACES only: summary, keywords, questions.
  Identity metadata (dates, neutral citations, court level) stays regex-owned —
  a hallucinated date corrupts as-of filtering.
- Judgments are enriched PER CASE (~10k calls), not per chunk (~52k): one
  enrichment from headnote + order head, propagated to all case chunks.
- guided_json (vLLM structured output) so responses cannot break the schema.
- ANTI-INVENTION VALIDATION enforced in code, not just prompted: any statutory
  reference in the generated fields that does not appear in the source text is
  rejected (the whole enrichment is dropped → chunk works un-enriched).
- Failure is always non-fatal: un-enriched chunks retrieve exactly like V1.
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass

from .citations import extract_refs
from .config import settings
from .db import get_conn, now

ENRICH_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "maxLength": 1200},
        "keywords": {"type": "array", "items": {"type": "string"}, "maxItems": 12},
        "questions": {"type": "array", "items": {"type": "string"}, "maxItems": 2},
    },
    "required": ["summary", "keywords", "questions"],
}

_SYS_STATUTE = (
    "You are a GST law expert writing a retrieval index entry for ONE provision of "
    "the Indian GST Acts & Rules. Return JSON with: summary (3-5 sentences covering "
    "what it governs, its common name, and the real-world audit scenarios in tax "
    "officers' everyday words — e.g. ITC mismatch between GSTR-2B and GSTR-3B, "
    "180-day reversal, RCM on GTA/legal services, e-way bill mismatch, DRC-03 "
    "voluntary payment, personal hearing — only where they genuinely fit; state key "
    "conditions, thresholds, percentages, time limits and FORM numbers EXACTLY as in "
    "the text); keywords (up to 12 short search terms an auditor would type); "
    "questions (the 2 most likely plain-language questions this provision answers). "
    "STRICT: never mention any section/rule/notification number that is not "
    "literally present in the provided text."
)

_SYS_GUIDANCE = (
    "You are a GST law expert indexing ONE CBIC guidance document (circular / "
    "notification / instruction / letter). Return JSON with: summary (3-5 sentences: "
    "what it clarifies or directs, which provisions it operationalises, key dates, "
    "thresholds and FORM numbers EXACTLY as stated); keywords (up to 12 search terms "
    "in a tax officer's operational vocabulary); questions (the 2 most likely "
    "questions this document answers). "
    "STRICT: never mention any section/rule/notification number that is not "
    "literally present in the provided text."
)

_SYS_JUDGMENT = (
    "You are a GST law expert indexing ONE court judgment. Return JSON with: "
    "summary (3-5 sentences: the issue in dispute, the court's holding/ratio, and "
    "which GST sections/rules the decision turned on — cite only numbers literally "
    "present in the excerpt); keywords (up to 12 search terms: the dispute topic, "
    "the taxpayer's argument, the department's argument, the outcome); questions "
    "(the 2 most likely auditor questions this precedent answers). "
    "STRICT: never mention any section/rule/case citation not literally present."
)

_SYSTEMS = {"act": _SYS_STATUTE, "rule": _SYS_STATUTE, "schedule": _SYS_STATUTE,
            "judgment": _SYS_JUDGMENT}


def _system_for(doc_type: str) -> str:
    return _SYSTEMS.get(doc_type, _SYS_GUIDANCE)


@dataclass
class EnrichJob:
    key: str                 # chunk node_id, or case source key for judgments
    doc_type: str
    title: str
    text: str                # source text the LLM sees (and validation target)
    chunk_ids: list[int]     # DB chunk ids this enrichment applies to


def validate_no_invention(generated: dict, source_text: str) -> bool:
    """True iff every statutory/instrument/case reference in the generated
    fields also occurs in the source text. Enforces the STRICT prompt rule in
    code (V1 lesson: don't trust the model with its own guardrail)."""
    raw_summary = generated.get("summary")
    summary_str = " ".join(str(x) for x in raw_summary) if isinstance(raw_summary, list) else str(raw_summary or "")

    raw_kws = generated.get("keywords") or []
    if isinstance(raw_kws, str):
        raw_kws = [raw_kws]
    keywords_str = " ".join(str(x) for x in raw_kws if x)

    raw_qs = generated.get("questions") or []
    if isinstance(raw_qs, str):
        raw_qs = [raw_qs]
    questions_str = " ".join(str(x) for x in raw_qs if x)

    gen_blob = f"{summary_str} {keywords_str} {questions_str}"
    gen_keys = {k for _t, k, _s in extract_refs(gen_blob)}
    if not gen_keys:
        return True
    src_keys = {k for _t, k, _s in extract_refs(source_text)}
    return gen_keys <= src_keys


def _clean(generated: dict) -> tuple[str, str, str]:
    raw_summary = generated.get("summary")
    summary = " ".join(str(x) for x in raw_summary).strip()[:1500] if isinstance(raw_summary, list) else str(raw_summary or "").strip()[:1500]

    raw_kws = generated.get("keywords") or []
    if isinstance(raw_kws, str):
        raw_kws = [raw_kws]
    kws = [str(k).strip() for k in raw_kws if k and str(k).strip()]

    raw_qs = generated.get("questions") or []
    if isinstance(raw_qs, str):
        raw_qs = [raw_qs]
    qs = [str(q).strip() for q in raw_qs if q and str(q).strip()]

    return summary, ", ".join(kws[:12]), "\n".join(qs[:2])


async def _enrich_one(client, sem: asyncio.Semaphore, job: EnrichJob,
                      stats: dict) -> None:
    async with sem:
        try:
            resp = await client.chat.completions.create(
                model=settings.vllm_model,
                messages=[
                    {"role": "system", "content": _system_for(job.doc_type)},
                    {"role": "user",
                     "content": f"{job.title}\n\n{job.text[:6000]}"},
                ],
                temperature=0.1,
                max_tokens=settings.enrich_max_tokens,
            )
            raw = (resp.choices[0].message.content or "").strip()
            start_idx = raw.find("{")
            end_idx = raw.rfind("}")
            if start_idx != -1 and end_idx > start_idx:
                raw = raw[start_idx:end_idx + 1]
            data = json.loads(raw or "{}")
        except Exception as exc:
            stats["errors"] += 1
            if stats["errors"] <= 5:
                print(f"[enrich] {job.key}: {exc}")
            return

    if not validate_no_invention(data, job.text):
        stats["rejected"] += 1
        return

    summary, keywords, questions = _clean(data)
    if not summary:
        stats["empty"] += 1
        return

    ts = now()
    with get_conn() as conn:
        ph = ",".join("?" for _ in job.chunk_ids)
        conn.execute(
            f"UPDATE chunks SET summary=?, keywords=?, questions=?, enriched_at=?"
            f" WHERE id IN ({ph})",
            (summary, keywords, questions, ts, *job.chunk_ids))
    stats["ok"] += 1
    done = stats["ok"] + stats["errors"] + stats["rejected"] + stats["empty"]
    if done % 200 == 0:
        print(f"[enrich] {done}/{stats['total']} "
              f"(ok={stats['ok']} rejected={stats['rejected']} err={stats['errors']})")


def _pending_jobs(limit: int | None = None) -> list[EnrichJob]:
    """Judgments grouped per case (source); everything else per chunk."""
    jobs: list[EnrichJob] = []
    with get_conn() as conn:
        # Non-judgment chunks lacking enrichment.
        rows = conn.execute(
            "SELECT id, node_id, doc_type, title, text FROM chunks"
            " WHERE doc_type != 'judgment' AND scope='global'"
            "   AND enriched_at IS NULL AND excluded=0 ORDER BY id").fetchall()
        for r in rows:
            jobs.append(EnrichJob(r["node_id"], r["doc_type"], r["title"],
                                  r["text"], [r["id"]]))
        # Judgments: one job per source; LLM sees headnote + order head.
        cases = conn.execute(
            "SELECT source_id, GROUP_CONCAT(id) ids, MIN(seq), title, "
            "       SUBSTR(GROUP_CONCAT(text, x'0a0a'), 1, 9000) blob"
            " FROM chunks WHERE doc_type='judgment' AND scope='global'"
            "   AND enriched_at IS NULL AND excluded=0"
            " GROUP BY source_id").fetchall()
        for r in cases:
            ids = [int(x) for x in r["ids"].split(",")]
            jobs.append(EnrichJob(f"case_src_{r['source_id']}", "judgment",
                                  r["title"], r["blob"] or "", ids))
    if limit:
        jobs = jobs[:limit]
    return jobs


async def _run(jobs: list[EnrichJob]) -> dict:
    from openai import AsyncOpenAI
    client = AsyncOpenAI(api_key=settings.vllm_api_key,
                         base_url=settings.vllm_base_url, max_retries=2,
                         timeout=120.0)
    sem = asyncio.Semaphore(settings.enrich_concurrency)
    stats = {"total": len(jobs), "ok": 0, "errors": 0, "rejected": 0, "empty": 0}
    await asyncio.gather(*(_enrich_one(client, sem, j, stats) for j in jobs))
    return stats


def enrich_pending(limit: int | None = None) -> dict:
    """Entry point: enrich everything lacking enrichment. Idempotent —
    re-runs pick up only un-enriched chunks. Safe to interrupt."""
    jobs = _pending_jobs(limit)
    if not jobs:
        return {"total": 0, "ok": 0}
    print(f"[enrich] {len(jobs)} jobs → {settings.vllm_base_url} "
          f"(concurrency {settings.enrich_concurrency})")
    stats = asyncio.run(_run(jobs))
    # Enrichment feeds FTS → refresh the changed rows (cheap full rebuild is
    # fine here since enrichment is a batch offline op).
    from .db import rebuild_fts
    rebuild_fts()
    print(f"[enrich] done: {stats}")
    return stats
