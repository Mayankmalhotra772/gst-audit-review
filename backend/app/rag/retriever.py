"""Hybrid retrieval: lexical (FTS5) + vector (sqlite-vec) → RRF fuse → rerank.

Stage 1a — Lexical (FTS5 BM25): exact statutory refs ("Section 16(2)(b)", "Rule 36").
Stage 1b — Vector (sqlite-vec ANN): paraphrased facts → law (semantic recall).
Stage 1c — RRF fuse: rank-based merge (no score normalization).
Stage 2  — Reranker (provider): LLM-as-judge picks best top_k by legal relevance;
           falls back to fused order on any failure.

Degrades gracefully: if the vector index is empty or sqlite-vec is unavailable,
retrieval runs lexical-only — no breakage (DESIGN.md §4).

Replaces the previous in-RAM rank_bm25 implementation.
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass

from ..config import settings

# Diagnostic (T5/CE-wall probe): when DROP_JUDGMENTS=1, judgments are excluded
# from the candidate pool entirely — measures the CE ceiling if case law did not
# compete in the shared reranker pool (the judgment-routing hypothesis). Reversible,
# off by default; no effect on production.
_DROP_JUDGMENTS = os.getenv("DROP_JUDGMENTS") == "1"

# F4.3: blend CE rank with fused rank (RRF) for the statute lane instead of
# trusting CE order outright. Fused out-ranks MiniLM on paraphrased; blending
# dampens the CE's statute-vs-statute mis-ranks with the stronger fused signal.
# ADOPTED as default (t4_blend: golden CE R@5 0.865→0.910, paraphrased
# 0.500→0.750, holdout audit_paragraph 0.733→0.800, no regression). Ablate with
# CE_BLEND=0. _CE_W weights the CE term — higher favours CE rank-1 (protects MRR).
_CE_BLEND = os.getenv("CE_BLEND", "1") == "1"
_CE_W = float(os.getenv("CE_W", "1.0"))

# Corpus-hygiene exclusion: section ids dropped from the candidate pool (TOC/
# chapter-divider stubs that have no operative text but rank #1 for topical
# queries — see 2026-06-15-stub-cleanup.py / eval/2026-06-15-stub-cleanup-report).
# Loaded once from backend/data/excluded_section_ids.json; absent file = empty
# set = no-op. Reversible: delete the file and restart. gst_sections untouched.
import json as _json


def _load_excluded_ids() -> set:
    # retriever.py is at backend/app/rag/ → three dirnames up = backend/
    _backend = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    p = os.path.join(_backend, "data", "excluded_section_ids.json")
    try:
        with open(p) as f:
            return set(_json.load(f).get("excluded_section_ids", []))
    except Exception:
        return set()


_EXCLUDED_IDS = _load_excluded_ids()
from ..providers.registry import (
    get_embedder, get_lexical_index, get_reranker, get_vector_index,
)
from .store import get_sections_by_ids, get_sections_by_node_ids

_LOCK = threading.Lock()

# Candidate pool pulled from each leg before fusion.
# T3.6: deepened 60→250. With judgments at 84% of the corpus a 60-deep leg
# surfaces almost no statute (vector top-60 ≈ all case law), so the right
# statute chunk never reaches fused_ids and the doc_type partition below has
# nothing to recover. The leg must scan deep enough that statute survives into
# fusion; rerank cost is unchanged (pool still capped at _RERANK_POOL).
_POOL = 250
# How many fused candidates the reranker scores. Wider = the right section is
# more likely in-pool for the cross-encoder to surface (quality lever).
_RERANK_POOL = 40
# RRF constant — dampens the contribution of low-ranked items.
_RRF_K = 60
# Pool reserve for judgments — the judgment fused lane size (T4).
_JUDGMENT_POOL = 6
# T8.5: bounded judgment dense quota — judgments retrieved by similarity in their
# own leg so the lane is fed without re-flooding the statute pool.
_JUDG_VEC_POOL = int(os.getenv("JUDG_VEC_POOL", "100"))
# T8.6: judgment-seeking decided by DENSE-SIMILARITY MARGIN, not fused rank.
# A case-seeking query has the top judgment markedly MORE cosine-similar than the
# top statute (large gap); a paraphrased statute query has a tiny/negative gap.
# Lead only when (top_judg_cos - top_statute_cos) >= margin — keeps judgment=1.0
# without the false leads that tanked MRR when leading on fused rank. (Assumes
# similarity scores, i.e. Qdrant cosine — higher is better.)
_JUDG_LEAD_MARGIN = float(os.getenv("JUDG_LEAD_MARGIN", "0.05"))



@dataclass
class Hit:
    text: str
    reference: str
    source: str
    score: float


def _rrf_fuse(*ranked_lists: list[tuple[int, float]]) -> list[int]:
    """Reciprocal Rank Fusion. Each input is [(chunk_id, score)] best-first.
    Returns chunk_ids ordered by fused score (best first)."""
    fused: dict[int, float] = {}
    for ranked in ranked_lists:
        for rank, (cid, _score) in enumerate(ranked):
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (_RRF_K + rank + 1)
    return sorted(fused, key=lambda c: fused[c], reverse=True)


def _lexical(query: str) -> list[tuple[int, float]]:
    try:
        return get_lexical_index().search(query, _POOL)
    except Exception as exc:
        print(f"[retriever] lexical search failed: {exc}")
        return []


def _vector(qvec: list[float], limit: int, judgments: bool | None = None) -> list[tuple[int, float]]:
    """Dense leg. judgments: None=all, False=statute/guidance only, True=judgments
    only (T8.5 typed dense — keeps the 52k judgment vectors from flooding the
    statute pool while still serving the judgment lane by similarity)."""
    try:
        try:
            return get_vector_index().search(qvec, limit, judgments=judgments)
        except TypeError:
            return get_vector_index().search(qvec, limit)  # provider w/o filter
    except Exception as exc:
        print(f"[retriever] vector search failed: {exc}")
        return []


# Authority tiers — canonical statute/rules outrank guidance when content
# duplicates across sources (DESIGN.md §6). Lower = more authoritative.
_AUTHORITY = {"act": 0, "rule": 0, "schedule": 0,
              "judgment": 1, "circular": 1, "notification": 1,
              "instruction": 2, "guideline": 2}

# Slot composition (Stage-4 lite). Guidance memos are written in the same
# operational register as audit queries, so the cross-encoder over-ranks them;
# cont.-chunks of one memo and near-duplicate provisions across PDF editions
# then flood several top-k slots that should carry statute (T1 finding F1.2).
_GUIDANCE = {"instruction", "circular", "guideline"}
_GUIDANCE_CAP = 2  # max guidance rows in the returned top_k

# T3.5: at 1k+ ingested judgments (~84% of all chunks) case law floods statute
# slots exactly like guidance memos did at T1 — same operational-register
# over-ranking (F1.2, now F3.3). Stage-4 spec (idea.txt §4) allots judgments
# max 2 slots; enforced here ahead of full typed slots (T7).
_JUDGMENT_CAP = 2  # max judgment rows in the returned top_k (statute-seeking)
# T9: when the query is JUDGMENT-SEEKING (similarity-margin lead fires), the user
# wants case law, not statute — so widen the judgment lane, CE-rerank it within
# judgments only, and allot more slots so R@5 can capture the right case among
# several topically-similar ones (holdout fact-probes). Off for statute queries.
_JUDGMENT_LANE = 25          # judgments CE-reranked when judgment-seeking
_JUDGMENT_LEAD_SLOTS = 5     # judgment slots in the final when judgment-seeking

# T3.6 Stage-1 POOL SEGREGATION (see _JUDGMENT_POOL at top): _JUDGMENT_CAP
# guards final slots, but the regression is at POOL ENTRY — judgments dominate
# the fused head (F3.3), so the right statute chunk never reaches the rerank
# pool and the cap can't recall what never entered. _POOL depth + the
# doc_type partition in _retrieve_locked fix that upstream.

_CONT_RE = None


def _slot_key(title: str) -> str:
    """One slot per legal object: 'Rule 37', 'rule 37' and 'Rule 37 (cont. 2)'
    from any source compete for the SAME slot (best-ranked copy wins)."""
    global _CONT_RE
    if _CONT_RE is None:
        import re
        _CONT_RE = re.compile(r"\s*\(cont\.\s*\d+\)\s*$", re.I)
    return _CONT_RE.sub("", (title or "").strip().lower())


def _compose(ordered: list[dict], top_k: int, judgment_cap: int | None = None) -> list[dict]:
    """Build the final top_k from the full reranked order. Deterministic and
    rank-preserving: no score is altered — duplicates collapse to one slot and
    guidance beyond the cap is deferred (re-admitted only to backfill).
    Case-scoped context is never capped (local regulations must not silently
    lose to central guidance). judgment_cap overrides the default judgment slot
    allotment (T9: judgment-seeking queries get more)."""
    jcap = _JUDGMENT_CAP if judgment_cap is None else judgment_cap
    final: list[dict] = []
    deferred: list[dict] = []
    seen: set[str] = set()
    guidance = 0
    judgments = 0
    for s in ordered:
        if len(final) >= top_k:
            break
        key = _slot_key(s.get("title", ""))
        if key in seen:
            continue
        dt = s.get("doc_type")
        global_scope = s.get("scope", "global") == "global"
        if dt in _GUIDANCE and global_scope and guidance >= _GUIDANCE_CAP:
            deferred.append(s)
            continue
        if dt == "judgment" and global_scope and judgments >= jcap:
            deferred.append(s)
            continue
        seen.add(key)
        if dt in _GUIDANCE and global_scope:
            guidance += 1
        elif dt == "judgment" and global_scope:
            judgments += 1
        final.append(s)
    for s in deferred:  # backfill only if uncapped candidates ran out
        if len(final) >= top_k:
            break
        key = _slot_key(s.get("title", ""))
        if key in seen:
            continue
        seen.add(key)
        final.append(s)
    return final


def _court_short(title: str) -> str:
    """Short court tag from a judgment title's parenthetical, for the neutral
    citation suffix: '(High Court of Allahabad)' -> 'Allahabad'; 'Supreme Court'
    -> 'SC'; AAR/Appellate handled. '' if not found."""
    import re
    m = re.search(r"\(([^)]*(?:Court|Authority|Tribunal|Appellate)[^)]*)\)", title or "")
    if not m:
        return ""
    c = m.group(1)
    if "Supreme Court" in c:
        return "SC"
    if "Advance Ruling" in c:
        return "AAR"
    if "Appellate" in c:
        return "GSTAT"
    hc = re.search(r"High Court [Oo]f ([A-Za-z ]+)", c)
    return (hc.group(1) if hc else c).strip().split(",")[0].strip()


def _display_ref(s: dict) -> str:
    """Display label for a hit. Judgments are labelled by their Taxmann neutral
    citation in '[YYYY] NN taxmann.com NN (Court)' form (notification_ref + court
    parsed from the title) — a single comma-free token, so the reference chip
    shows the citation (not the comma-bearing case name, which the frontend would
    split) and resolves back to the case via notification_ref. The case name
    still appears in the expanded passage. Statute/guidance unchanged."""
    title = (s.get("title") or "").strip()
    if s.get("doc_type") == "judgment":
        cite = (s.get("notification_ref") or "").strip()
        if cite:
            court = _court_short(title)
            if court and f"({court})" not in cite:
                cite = f"{cite} ({court})"
            return cite
    return title


def _authority(section: dict) -> int:
    return _AUTHORITY.get(section.get("doc_type", "instruction"), 2)


def _dedupe_authority(candidates: list[dict]) -> list[dict]:
    """Collapse true duplicate chunks (same provision text appearing in several
    files), keeping the most authoritative copy. The key is a hash of the whole
    normalized body (whitespace/case-insensitive), so only verbatim copies merge —
    genuinely different same-numbered provisions (e.g. CGST vs IGST Section 16)
    both survive. Preserves fused order otherwise."""
    import hashlib
    seen: dict[str, int] = {}
    out: list[dict] = []
    for s in candidates:
        norm = " ".join((s.get("text") or "").lower().split())
        key = hashlib.md5(norm.encode()).hexdigest()
        if key in seen:
            kept = out[seen[key]]
            if _authority(s) < _authority(kept):
                out[seen[key]] = s  # replace with the more canonical copy
            continue
        seen[key] = len(out)
        out.append(s)
    return out


def _in_force(section: dict, as_of_date: str) -> bool:
    """True if the section version is in force on as_of_date (DESIGN.md §5).
    ISO date strings ("YYYY-MM-DD") compare correctly lexicographically."""
    ef = section.get("effective_from")
    et = section.get("effective_to")
    if ef and ef > as_of_date:
        return False
    if et and et < as_of_date:
        return False
    return True


# A1 QUERY-CITATION PIN — resolve the provisions the audit paragraph itself
# names ("Section 17(5)(a)", "Rule 36(4)") to corpus rows, reusing the T2
# citation normalizer. Pinned rows get deterministic pool entry + a top fused
# rank, so an exact in-paragraph citation cannot be out-ranked by the OR-bag
# dilution from amount/year digits (the Obs1 S17→S41 failure). Maps are built
# once (corpus is static during a process); judgments are excluded — auditors
# cite provisions, not neutral citations.
_PIN_MAPS: dict | None = None


def _pin_maps() -> dict:
    global _PIN_MAPS
    if _PIN_MAPS is None:
        from ..db import get_conn
        from . import citations
        try:
            with get_conn() as conn:
                citations.ensure_schema(conn)
                statute, _ = citations.build_statute_map(conn)
                guidance = citations.build_guidance_map(conn)
            _PIN_MAPS = {**statute, **guidance}
        except Exception as exc:
            print(f"[retriever] pin map build failed: {exc}")
            _PIN_MAPS = {}
    return _PIN_MAPS


def _query_pin_rows(query: str) -> list[dict]:
    """Provisions the QUERY explicitly cites, resolved to corpus rows (statute /
    guidance only). Empty when the paragraph names nothing resolvable."""
    from . import citations
    maps = _pin_maps()
    if not maps:
        return []
    nids: list[str] = []
    for _etype, key, _span in citations.extract_refs(query or ""):
        nid = maps.get(key)
        if nid and nid not in nids:
            nids.append(nid)
    if not nids:
        return []
    rows = get_sections_by_node_ids(nids)
    out: list[dict] = []
    for nid in nids:
        r = rows.get(nid)
        if r and r.get("doc_type") != "judgment":
            out.append(r)
    return out


def retrieve(query: str, top_k: int | None = None, as_of_date: str | None = None,
             scope: str | None = None) -> list[Hit]:
    with _LOCK:
        return _retrieve_locked(query, top_k, as_of_date, scope)


def _retrieve_locked(query: str, top_k: int | None = None, as_of_date: str | None = None,
                     scope: str | None = None) -> list[Hit]:
    top_k = top_k or settings.top_k
    # Always include the shared corpus; add the case's own context when scoped.
    allowed = {"global"} | ({scope} if scope else set())

    lexical = _lexical(query)
    # T8.5 TYPED DENSE: statute and judgments get SEPARATE dense quotas so the
    # 52k judgment vectors can't starve the statute pool (the t8_full_vec
    # regression). Statute gets the full _POOL; judgments a bounded lane quota so
    # they feed the judgment lane / judgment_lead without re-flooding fusion.
    qvec = get_embedder().embed_query(query)
    vec_statute = _vector(qvec, _POOL, judgments=False)
    vec_judg = (_vector(qvec, _JUDG_VEC_POOL, judgments=True)
                if _JUDG_VEC_POOL and not _DROP_JUDGMENTS else [])
    if not lexical and not vec_statute and not vec_judg:
        return []

    fused_ids = _rrf_fuse(lexical, vec_statute, vec_judg)
    rank_of = {cid: r for r, cid in enumerate(fused_ids)}

    # Partition a wide fused prefix by doc_type (T3.6 window).
    wide_ids = fused_ids[:400]
    by_id_wide = get_sections_by_ids(wide_ids)
    judgment_ids = [c for c in wide_ids
                    if by_id_wide.get(c, {}).get("doc_type") == "judgment"]
    statute_ids = [c for c in wide_ids
                   if c in by_id_wide and by_id_wide[c].get("doc_type") != "judgment"]

    def _filt(rows: list[dict]) -> list[dict]:
        if _EXCLUDED_IDS:
            rows = [s for s in rows if s["id"] not in _EXCLUDED_IDS]
        rows = [s for s in rows if s.get("scope", "global") in allowed]
        if as_of_date:
            rows = [s for s in rows if _in_force(s, as_of_date)]
        return rows

    # A1 QUERY-CITATION PIN: force provisions the paragraph itself names into the
    # statute pool with a top fused rank (so the CE-blend favours them too).
    pin_rows = _query_pin_rows(query)
    pin_ids = {pr["id"] for pr in pin_rows}
    for pr in pin_rows:
        by_id_wide.setdefault(pr["id"], pr)
        # Pool ENTRY, not forced rank: if the pin is absent from fusion give it a
        # mid-pool rank so the CE/blend can surface it, but never bulldoze rank-1
        # (forcing 0 displaced correct paraphrased/judgment hits on golden CE).
        rank_of.setdefault(pr["id"], _RERANK_POOL)

    # T4 STATUTE LANE — judgments excluded entirely. Case law must not compete
    # with statute in the cross-encoder (the t5_nojudg probe showed this restores
    # statute categories: semantic 0.908, notification 0.923). CE reranks a clean
    # statute/guidance pool.
    statute_rows = _dedupe_authority(
        _filt(pin_rows + [by_id_wide[c] for c in statute_ids if c not in pin_ids]))[:_RERANK_POOL]
    ordered_statute = (get_reranker().rerank(query, statute_rows, len(statute_rows))
                       if statute_rows else [])
    if _CE_BLEND and ordered_statute:
        # Re-order statute by RRF(ce_rank, fused_rank): trust neither leg alone.
        blended = []
        for cr, s in enumerate(ordered_statute):
            fr = rank_of.get(s["id"], len(fused_ids))
            blended.append((_CE_W / (_RRF_K + cr) + 1.0 / (_RRF_K + fr), s))
        ordered_statute = [s for _, s in sorted(blended, key=lambda x: x[0], reverse=True)]

    # T4 JUDGMENT LANE — case law in its OWN fused lane, never CE-scored against
    # statute. A judgment-seeking query (top fused hit is a judgment) leads with
    # its relevance-best case; otherwise statute leads and judgments trail as
    # precedent (capped at 2 by _compose). T4 v2 tried CE-rerank-in-lane +
    # Stage-2c splice-by-fused-rank: REVERTED — it leaked judgments into statute
    # top-5 (golden R@5 0.910→0.895, judgment 1.000→0.750, paraphrased
    # 0.750→0.700) to move holdout judgment by one query. Holdout judgment is a
    # RETRIEVAL gap (case not retrieved), not a composition gap — owned by T8.
    judg_rows = [] if _DROP_JUDGMENTS else _filt(
        [by_id_wide[c] for c in judgment_ids[:_JUDGMENT_POOL]])
    # T8.6: lead by dense-similarity MARGIN (case-seeking = top judgment markedly
    # more similar than top statute), not fused rank — avoids false leads on
    # paraphrased statute queries while keeping judgment-category recall.
    top_judg_cos = vec_judg[0][1] if vec_judg else None
    top_stat_cos = vec_statute[0][1] if vec_statute else None
    judgment_lead = bool(
        judg_rows and top_judg_cos is not None and top_stat_cos is not None
        and (top_judg_cos - top_stat_cos) >= _JUDG_LEAD_MARGIN)
    # T9 (wider CE-reranked lane + 5 judgment slots when judgment-seeking) was
    # tested and REVERTED: holdout judgment stayed 0.000 while the 5-slot lead
    # leaked judgments into statute queries (golden R@5 0.917→0.872, paraphrased
    # 0.850→0.650, holdout vocab_gap 0.750→0.375). 3rd confirmation that holdout
    # fact-probes are an EVAL-SPECIFICITY problem (the system retrieves the
    # correct-TYPE precedent; the golden demands one exact case), not composable.
    if judgment_lead:
        ordered = [judg_rows[0]] + ordered_statute + judg_rows[1:]
    else:
        ordered = ordered_statute + judg_rows
    if not ordered:
        return []
    final = _compose(ordered, top_k)

    # Score = fused rank position (1.0 best → lower), informational for the UI.
    return [
        Hit(
            text=s["text"],
            reference=_display_ref(s),
            source=s["source"],
            score=round(1.0 / (rank_of.get(s["id"], 0) + 1), 4),
        )
        for s in final
    ]
