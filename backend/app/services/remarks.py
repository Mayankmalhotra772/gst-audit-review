"""Generate an auditor remark for a paragraph using RAG + OpenRouter (Llama 3.3 70B)."""
from __future__ import annotations

import json
import re

from openai import OpenAI

from ..config import settings
from ..rag.retriever import Hit, retrieve

_client: OpenAI | None = None

SYSTEM_PROMPT = (
    "You are a GST audit reviewer in India. For each paragraph from a taxpayer's "
    "audit response, write a concise, professional review remark grounded ONLY in "
    "the provided GST law context. Cite the most relevant GST section/rule/circular. "
    "If the context does not cover the paragraph, say the point needs manual review "
    "and do not invent a citation. Respond ONLY with strict JSON: "
    '{"remark": "...", "gst_reference": "..."}'
)


def _extract_json(raw: str) -> dict:
    """Extract first valid JSON object from model reply, tolerating extra text."""
    # Strip thinking blocks from various models.
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL)
    raw = re.sub(r"<thought>.*?</thought>", "", raw, flags=re.DOTALL)
    raw = raw.strip()
    start = raw.find("{")
    if start == -1:
        return {}
    # Try progressively shorter slices until json.loads succeeds.
    for end in range(len(raw) - 1, start, -1):
        if raw[end] == "}":
            try:
                return json.loads(raw[start:end + 1])
            except json.JSONDecodeError:
                continue
    return {}


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        # OpenRouter is OpenAI-compatible. Built-in exponential backoff (honours
        # Retry-After) covers transient network errors and 429 rate limits.
        _client = OpenAI(
            api_key=settings.openrouter_api_key,
            base_url=settings.openrouter_base_url,
            max_retries=5,
            timeout=60.0,
            default_headers={
                "HTTP-Referer": "http://localhost:3000",
                "X-Title": "GST Audit Review",
            },
        )
    return _client


def _context_block(hits: list[Hit]) -> str:
    if not hits:
        return "(no relevant GST context retrieved)"
    parts = []
    for i, h in enumerate(hits, 1):
        parts.append(f"[{i}] ({h.reference}) {h.text}")
    return "\n\n".join(parts)


def generate_remark(paragraph: str) -> dict:
    try:
        hits = retrieve(paragraph)
    except Exception as exc:  # never let retrieval sink the whole batch
        print(f"[remarks] retrieve failed: {exc}")
        hits = []
    context = _context_block(hits)
    top_ref = hits[0].reference if hits else ""

    if not settings.openrouter_api_key:
        return {
            "remark": "[OpenRouter API key not configured — remark not generated]",
            "gst_reference": top_ref,
            "sources": [h.reference for h in hits],
        }

    user_prompt = (
        f"GST LAW CONTEXT:\n{context}\n\n"
        f"AUDIT RESPONSE PARAGRAPH:\n{paragraph}\n\n"
        "Write the review remark and cite the single most relevant reference."
    )

    try:
        resp = _get_client().chat.completions.create(
            model=settings.openrouter_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            max_tokens=2000,
        )
        raw = resp.choices[0].message.content or "{}"
        data = _extract_json(raw)
        remark = str(data.get("remark", "")).strip()
        reference = str(data.get("gst_reference", "")).strip() or top_ref
    except Exception as exc:
        remark = f"[Remark generation failed: {exc}]"
        reference = top_ref

    return {
        "remark": remark,
        "gst_reference": reference,
        "sources": [h.reference for h in hits],
    }
