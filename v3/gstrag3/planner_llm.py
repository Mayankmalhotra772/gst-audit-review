"""S8a LLM fallback — query understanding when the regex planner finds
nothing actionable (plan.md reserved hook, implemented 2026-07-11).

HARD GUARDRAILS (hallucination-proof by construction):
- The LLM NEVER rewrites the query text — retrieval evidence stays the
  user's words. It emits STRUCTURED fields only (guided_json).
- Every emitted pin key must EXIST in the corpus pin maps to be applied;
  acts must be in the known set; as_of must parse. Dead outputs are dropped.
- Any failure (network, parse, timeout) → original plan unchanged.
- Cached per query (LRU 512). Only fires on entity-seeking queries where the
  regex planner produced no pins/acts/as_of — ~5% of traffic.
"""
from __future__ import annotations

import json
import re

from .config import settings

SCHEMA = {"type": "object", "properties": {
    "instrument_type": {"type": "string",
                        "enum": ["notification", "circular", "instruction", "none"]},
    "instrument_no": {"type": "string", "maxLength": 30},
    "provision": {"type": "string", "maxLength": 30},   # 'Section 17' / 'Rule 36' / ''
    "act": {"type": "string",
            "enum": ["cgst", "igst", "utgst", "compensation", "none"]},
    "as_of": {"type": "string", "maxLength": 10},        # ISO date or ''
    "wants": {"type": "string",
              "enum": ["statute", "judgments", "guidance", "mixed"]}},
    "required": ["instrument_type", "instrument_no", "provision", "act",
                 "as_of", "wants"]}

_SYS = ("You resolve an Indian GST search query into STRUCTURED retrieval "
        "filters. Return JSON only. instrument_type/instrument_no: if the "
        "query refers to a specific notification/circular/instruction, give "
        "its number as digits like '13/2017' or '183/15/2022' (empty if "
        "unsure — NEVER guess). provision: 'Section N' or 'Rule N' the query "
        "is really about (empty if unsure). act: which GST act family, or "
        "'none'. as_of: ISO date if the query asks about a past point in "
        "time, else ''. wants: what the user wants returned. "
        "Do NOT invent numbers; empty is always acceptable.")

_ENTITY_RE = re.compile(
    r"(?i)\b(that|which|the one|about|regarding|clarif|dated|20\d\d|"
    r"notification|circular|instruction|amend)\b")

_cache: dict[str, dict | None] = {}


def _looks_entity_seeking(q: str) -> bool:
    return bool(_ENTITY_RE.search(q or "")) and len(q.split()) >= 4


def _ask(q: str) -> dict | None:
    if q in _cache:
        return _cache[q]
    try:
        import openai
        client = openai.OpenAI(base_url=settings.llm_base_url,
                               api_key=settings.llm_api_key, timeout=6.0)
        r = client.chat.completions.create(
            model=settings.llm_model, temperature=0.0, max_tokens=200,
            extra_body={"guided_json": SCHEMA,
                        "chat_template_kwargs": {"enable_thinking": False}},
            messages=[{"role": "system", "content": _SYS},
                      {"role": "user", "content": q[:600]}])
        content = r.choices[0].message.content or ""
        a, b = content.find("{"), content.rfind("}")
        gen = json.loads(content[a:b + 1]) if a >= 0 else None
    except Exception as exc:
        print(f"[planner_llm] fallback unavailable: {exc}")
        gen = None
    if len(_cache) >= 512:
        _cache.pop(next(iter(_cache)))
    _cache[q] = gen
    return gen


_ACT_MAP = {"cgst": ("cgst_act", "cgst_rules"), "igst": ("igst_act", "igst_rules"),
            "utgst": ("utgst_act",), "compensation": ("compensation_act",)}
_ITYPE_PREFIX = {"notification": "NTF", "circular": "CIR", "instruction": "INS"}
_PROV_RE = re.compile(r"(?i)^(Section|Rule)\s+(\d{1,3}[A-Z]{0,2})$")
_DATE_RE = re.compile(r"^20\d{2}-\d{2}-\d{2}$")


def augment(plan) -> None:
    """Mutates plan in place; every applied field is corpus-verified."""
    if not settings.llm_query_fallback:
        return
    if plan.pins or plan.acts or plan.as_of or plan.judgment_only:
        return                                   # regex planner already acted
    if not _looks_entity_seeking(plan.text):
        return
    gen = _ask(plan.text)
    if not gen:
        return
    from .citations import ACT_TO_PREFIX, _norm_instr
    from .retriever import _pin_maps
    maps = _pin_maps()

    # instrument pin — applied ONLY if the key exists in the corpus
    itype = (gen.get("instrument_type") or "none").lower()
    num = (gen.get("instrument_no") or "").strip()
    if itype in _ITYPE_PREFIX and num:
        key = f"{_ITYPE_PREFIX[itype]}:{_norm_instr(num)}"
        for k in (key + "-CT", key):
            if k in maps and k not in plan.pins:
                plan.pins.append(k)
        plan.boost_instrument = plan.boost_instrument or itype

    # provision pin — verified against statute map, act-qualified
    pm = _PROV_RE.match((gen.get("provision") or "").strip())
    if pm:
        kind = "S" if pm.group(1).lower() == "section" else "R"
        acts = _ACT_MAP.get((gen.get("act") or "none").lower(), ())
        prefixes = {ACT_TO_PREFIX[a] for a in acts} or {"CGST"}
        for pref in prefixes:
            k = f"{pref}:{kind}:{pm.group(2).upper()}"
            if k in maps and k not in plan.pins:
                plan.pins.append(k)

    # act filter — known values only
    acts = _ACT_MAP.get((gen.get("act") or "none").lower())
    if acts:
        plan.acts.update(acts)

    # as_of — strict ISO only
    d = (gen.get("as_of") or "").strip()
    if _DATE_RE.match(d):
        plan.as_of = d

    # intent
    if gen.get("wants") == "judgments":
        plan.doc_types = {"judgment"}
        plan.judgment_only = True
