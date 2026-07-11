"""S8a — query understanding (plan.md). Deterministic rules first;
LLM fallback hook left for the GPU stage."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .citations import extract_refs, query_act_filter

# CASE-SEEKING intent only. Bare legal-vocabulary words are NOT intent:
# 'best judgment assessment', 'appellate tribunal', 'advance ruling' are
# statutory topics — the old broad pattern flipped them to judgment-only and
# excluded the statute entirely (golden S.63/S.97/S.112 misses, 2026-07-11).
_JUDG_RE = re.compile(
    r"(?i)\b((?<!best\s)judgments?|case\s*law|precedents?|cases?\s+(?:on|about|where|decided)|"
    r"court\s+(?:held|ruled|decisions?)|(?:hc|sc|high\s+court|supreme\s+court)\s+"
    r"(?:judgments?|rulings?|decisions?))\b")
_STAT_RE = re.compile(r"(?i)\b(sections?|rules?|provisions?|act|schedule|"
                      r"statute|u/ss?)\b")
_LEGACY_RE = re.compile(r"(?i)\b(service\s+tax|excise|VAT|CST|cenvat|"
                        r"finance\s+act,?\s*1994)\b")
_ASOF_RES = [
    re.compile(r"(?i)\bas\s+(?:on|at|it\s+(?:existed|stood))\s*(?:on|in)?\s*"
               r"(\d{1,2})[.\-/](\d{1,2})[.\-/](\d{4})"),
    re.compile(r"(?i)\b(?:in|during|for)\s+FY\s*(\d{4})\s*[-–]\s*(\d{2,4})"),
    re.compile(r"(?i)\bas\s+(?:on|at|in|it\s+(?:existed|stood)\s+in)\s+(\d{4})\b"),
]


@dataclass
class QueryPlan:
    acts: set[str] = field(default_factory=set)   # hard act filter iff non-empty
    doc_types: set[str] = field(default_factory=set)  # empty = default mix
    as_of: str | None = None
    pins: list[str] = field(default_factory=list)     # citation keys
    legacy_ok: bool = False
    judgment_only: bool = False
    boost_instrument: str = ""    # 'instruction'|'notification'|'circular' named in query → blend boost (soft, never a filter)
    text: str = ""


_INSTR_WORD_RE = re.compile(r"(?i)\b(instructions?|notifications?|circulars?)\b")


def plan_query(q: str) -> QueryPlan:
    p = QueryPlan(text=q or "")
    p.acts = query_act_filter(q)
    p.legacy_ok = bool(_LEGACY_RE.search(q or ""))

    wants_judg = bool(_JUDG_RE.search(q or ""))
    wants_stat = bool(_STAT_RE.search(q or ""))
    if wants_judg and not wants_stat:
        p.doc_types = {"judgment"}
        p.judgment_only = True
    elif wants_stat and not wants_judg:
        # Statute words alone DO NOT exclude case law (2026-07-11 golden
        # fix: "was the arrest lawful under the CGST Act" expects a judgment
        # — 'Act' is incidental). Default mix; judgments stay capped at 2.
        p.doc_types = set()
    elif wants_judg and wants_stat:
        # both explicitly asked → statute + case law ONLY (user spec
        # 2026-07-11: 'sections and judgments → retrieve that only');
        # guidance excluded — it was not asked for.
        p.doc_types = {"act", "rule", "schedule", "judgment"}

    for rx in _ASOF_RES:
        m = rx.search(q or "")
        if not m:
            continue
        g = m.groups()
        if len(g) == 3 and len(g[2]) == 4:                    # d-m-yyyy
            p.as_of = f"{g[2]}-{int(g[1]):02d}-{int(g[0]):02d}"
        elif len(g) == 2:                                      # FY yyyy-yy
            y2 = g[1] if len(g[1]) == 4 else str(int(g[0]) + 1)
            p.as_of = f"{y2}-03-31"
        else:                                                  # bare year
            p.as_of = f"{g[0]}-12-31"
        break

    im = _INSTR_WORD_RE.search(q or "")
    if im:
        p.boost_instrument = im.group(1).lower().rstrip("s")

    for _et, key, _sp in extract_refs(q or ""):
        if key not in p.pins:
            p.pins.append(key)
    return p
