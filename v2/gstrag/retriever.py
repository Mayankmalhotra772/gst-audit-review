"""V2 hybrid retriever.

Carries every V1 gate-passing mechanism, plus the adopted V2 upgrades:

V1-proven (kept identical in spirit):
  lexical OR-bag (denoised) + typed dense lanes (statute vs judgment) → RRF →
  query-citation pin (pool entry at mid-rank, NEVER forced rank-1 — that was
  tested and reverted) → scope/as-of/exclusion filter → authority dedupe →
  CE rerank of the statute lane only → CE⊕fused blend (CE_W=2.25) →
  judgment lane + dense-similarity-margin lead → slot composition with
  guidance/judgment caps.

V2 upgrades:
  #7  reserved pin slots: pinned provisions are guaranteed presence in the
      FINAL top_k (max pin_reserved_slots), not just CE-pool entry.
  #22 adaptive top_k: +1 slot per extra pinned provision beyond the first.
  #2  parent-child case expansion: a judgment hit pulls its headnote sibling
      (or best order window) so the LLM sees holding + facts, never full PDFs.
  #6  graph backfill: unfilled judgment slots are filled by judgments_citing()
      over the top statute nodes (authority-ranked reverse hop).
  #13 narrow lock: only the query embedding is serialized; SQLite reads use
      per-call connections (WAL), Qdrant/CE-remote are HTTP.
  #2b caches invalidated by ingest (invalidate_caches()).
"""
from __future__ import annotations

import re as _re
import threading
from dataclasses import dataclass, field

from . import citations
from .config import settings
from .db import get_chunk_types, get_chunks_by_ids, get_chunks_by_node_ids, get_conn
from .embed import embed_query
from .index import fts
from .index.qdrant_index import QdrantIndex
from .rerank import rerank

_EMBED_LOCK = threading.Lock()

_GUIDANCE = {"instruction", "circular", "guideline", "letter", "faq",
             "notification", "press_release"}

# 2026-07-10: query explicitly about pre-GST law → legacy case law allowed.
_LEGACY_SEEK_RE = _re.compile(
    r"(?i)\b(service\s+tax|excise|VAT|CST|cenvat|finance\s+act,?\s*1994)\b")


@dataclass
class Hit:
    chunk_id: int
    text: str
    reference: str
    source: str
    score: float
    doc_type: str = ""
    page_start: int = 0
    page_end: int = 0
    node_id: str = ""
    expanded: list[dict] = field(default_factory=list)   # case siblings (V2 #2)


# ------------------------------------------------------------ pin maps

_PIN_MAPS: dict | None = None
_pin_lock = threading.Lock()


def invalidate_caches() -> None:
    global _PIN_MAPS
    with _pin_lock:
        _PIN_MAPS = None


def _pin_maps() -> dict:
    global _PIN_MAPS
    if _PIN_MAPS is None:
        with _pin_lock:
            if _PIN_MAPS is None:
                try:
                    with get_conn() as conn:
                        _PIN_MAPS = {**citations.build_statute_map(conn),
                                     **citations.build_guidance_map(conn)}
                except Exception as exc:
                    print(f"[retriever] pin map build failed: {exc}")
                    _PIN_MAPS = {}
    return _PIN_MAPS


def _query_pin_rows(query: str) -> list[dict]:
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
    rows = get_chunks_by_node_ids(nids)
    return [rows[n] for n in nids if n in rows and rows[n]["doc_type"] != "judgment"]


# ------------------------------------------------------------ helpers

def _rrf_fuse(*ranked_lists: list[tuple[int, float]]) -> list[int]:
    fused: dict[int, float] = {}
    k = settings.rrf_k
    for ranked in ranked_lists:
        for rank, (cid, _s) in enumerate(ranked):
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (k + rank + 1)
    return sorted(fused, key=lambda c: fused[c], reverse=True)


_AUTHORITY = {"act": 0, "rule": 0, "schedule": 0,
              "judgment": 1, "circular": 1, "notification": 1,
              "instruction": 2, "guideline": 2, "letter": 2, "faq": 2,
              "press_release": 3}   # 2026-07-10: tier 3 (530 of them, lowest authority)


def _dedupe_authority(cands: list[dict]) -> list[dict]:
    import hashlib
    seen: dict[str, int] = {}
    out: list[dict] = []
    for s in cands:
        norm = " ".join((s.get("text") or "").lower().split())
        key = hashlib.md5(norm.encode()).hexdigest()
        if key in seen:
            kept = out[seen[key]]
            if _AUTHORITY.get(s.get("doc_type"), 2) < _AUTHORITY.get(kept.get("doc_type"), 2):
                out[seen[key]] = s
            continue
        seen[key] = len(out)
        out.append(s)
    return out


def _in_force(s: dict, as_of: str) -> bool:
    ef, et = s.get("effective_from"), s.get("effective_to")
    if ef and ef > as_of:
        return False
    if et and et < as_of:
        return False
    return True


import re as _re

_CONT_RE = _re.compile(r"\s*\(cont\.\s*\d+\)\s*$", _re.I)


def _slot_key(title: str) -> str:
    return _CONT_RE.sub("", (title or "").strip().lower())


def _court_short(title: str) -> str:
    m = _re.search(r"\(([^)]*(?:Court|Authority|Tribunal|Appellate)[^)]*)", title or "")
    if not m:
        return ""
    c = m.group(1)
    if "Supreme Court" in c:
        return "SC"
    if "Advance Ruling" in c:
        return "AAR"
    if "Appellate" in c:
        return "GSTAT"
    hc = _re.search(r"High Court [Oo]f ([A-Za-z ]+)", c)
    return (hc.group(1) if hc else c).strip().split(",")[0].strip()


def _display_ref(s: dict) -> str:
    title = (s.get("title") or "").strip()
    if s.get("doc_type") == "judgment":
        cite = (s.get("notification_ref") or "").strip()
        if cite:
            court = _court_short(title)
            if court and f"({court})" not in cite:
                cite = f"{cite} ({court})"
            return cite
    return _CONT_RE.sub("", title)


# ------------------------------------------------------------ composition

def _compose(ordered: list[dict], top_k: int, pinned_ids: set[int],
             statute_node_ids: list[str]) -> list[dict]:
    """Slot composition with V2 reserved pin slots + graph backfill.

    1. Reserve up to pin_reserved_slots for pinned provisions (presence in the
       final set, position still rank-driven — never forced to slot 1).
    2. Standard caps: guidance ≤ guidance_cap, judgments ≤ judgment_cap
       (global scope only; case context never capped). Deferred backfill.
    3. Judgment slots still empty → citation-graph reverse hop.
    """
    final: list[dict] = []
    deferred: list[dict] = []
    seen: set[str] = set()
    guidance = judgments = 0

    reserved = [s for s in ordered if s["id"] in pinned_ids][:settings.pin_reserved_slots]

    # PIN-FIRST SEEDING (2026-07-06): the 101st-Amendment chunk titled bare
    # 'Section 17' (it lives INSIDE the bare-law book, so source-level
    # exclusions can't catch it) outranked the pinned CGST Section 17 and
    # consumed its _slot_key — the pin then died at the same-title dedupe and
    # 'WHAT IS SECTION 17?' was answered from the Amendment Act. Seed pins
    # into the final set FIRST so identically-titled impostors dedupe against
    # the pin, never the reverse. Order stays rank-driven via the sort below.
    order_ix = {s["id"]: i for i, s in enumerate(ordered)}
    for s in reserved:
        key = _slot_key(s.get("title", ""))
        if key in seen:
            continue
        seen.add(key)
        if s.get("doc_type") in _GUIDANCE and s.get("scope", "global") == "global":
            guidance += 1
        final.append(s)

    placed = {s["id"] for s in final}
    for s in ordered:
        if s["id"] in placed:
            continue
        key = _slot_key(s.get("title", ""))
        if key in seen:
            continue
        dt = s.get("doc_type")
        global_scope = s.get("scope", "global") == "global"
        if dt in _GUIDANCE and global_scope and guidance >= settings.guidance_cap:
            deferred.append(s)
            continue
        if dt == "judgment" and global_scope and judgments >= settings.judgment_cap:
            deferred.append(s)
            continue
        if len(final) >= top_k:
            break
        seen.add(key)
        placed.add(s["id"])
        if dt in _GUIDANCE and global_scope:
            guidance += 1
        elif dt == "judgment" and global_scope:
            judgments += 1
        final.append(s)

    final.sort(key=lambda s: order_ix.get(s["id"], 1 << 30))

    for s in deferred:
        if len(final) >= top_k:
            break
        key = _slot_key(s.get("title", ""))
        if key in seen:
            continue
        seen.add(key)
        final.append(s)

    # V2 #6: judgment slots unfilled → graph reverse-hop backfill.
    if judgments == 0 and len(final) < top_k and statute_node_ids:
        try:
            with get_conn() as conn:
                nids = citations.judgments_citing(conn, statute_node_ids, limit=2)
            rows = get_chunks_by_node_ids(nids)
            for nid in nids:
                r = rows.get(nid)
                if r and _slot_key(r["title"]) not in seen and len(final) < top_k:
                    seen.add(_slot_key(r["title"]))
                    final.append(r)
        except Exception:
            pass
    return final[:top_k]


def _expand_case(hit_row: dict) -> list[dict]:
    """V2 #2: parent-child expansion. Order-window hit → attach headnote;
    headnote hit → attach best (first) order window. Bounded to 1 sibling."""
    try:
        with get_conn() as conn:
            if hit_row.get("parent_node_id"):
                sib = conn.execute(
                    "SELECT * FROM chunks WHERE node_id=? LIMIT 1",
                    (hit_row["parent_node_id"],)).fetchone()
            else:
                sib = conn.execute(
                    "SELECT * FROM chunks WHERE parent_node_id=? ORDER BY seq LIMIT 1",
                    (hit_row["node_id"],)).fetchone()
        return [dict(sib)] if sib else []
    except Exception:
        return []


# ------------------------------------------------------------ main

def retrieve(query: str, top_k: int | None = None, as_of_date: str | None = None,
             scope: str | None = None) -> list[Hit]:
    allowed = {"global"} | ({scope} if scope else set())

    # 2026-07-10 metadata policy: hard act filter ONLY when the query names an
    # act family; legacy (pre-GST) case law only when the query asks for it.
    acts = citations.query_act_filter(query)
    legacy_ok = bool(_LEGACY_SEEK_RE.search(query or ""))

    lexical = fts.search(query, settings.pool)
    with _EMBED_LOCK:            # V2 #13: only the local model is serialized
        qvec = embed_query(query)
    idx = QdrantIndex()
    vec_statute = idx.search(qvec, settings.pool, judgments=False,
                             acts=acts or None)
    vec_judg = idx.search(qvec, settings.judg_vec_pool, judgments=True,
                          exclude_legacy=not legacy_ok)
    if not lexical and not vec_statute and not vec_judg:
        return []

    fused_ids = _rrf_fuse(lexical, vec_statute, vec_judg)
    rank_of = {cid: r for r, cid in enumerate(fused_ids)}

    # Two-phase fetch (V2 #10): light typed lookup on the wide prefix, full
    # rows only for survivors.
    wide_ids = fused_ids[:400]
    types = get_chunk_types(wide_ids)
    judgment_ids = [c for c in wide_ids
                    if types.get(c, {}).get("doc_type") == "judgment"]
    statute_ids = [c for c in wide_ids
                   if c in types and types[c]["doc_type"] != "judgment"]

    pin_rows = _query_pin_rows(query)
    pin_ids = {p["id"] for p in pin_rows}
    for p in pin_rows:
        rank_of.setdefault(p["id"], settings.rerank_pool)   # mid-pool entry

    # V2 #22: adaptive top_k — +1 slot per extra pinned provision, bounded.
    top_k = top_k or settings.top_k
    if len(pin_rows) > 1:
        top_k = min(top_k + len(pin_rows) - 1, top_k + 3)

    need_full = list({*statute_ids[:200], *judgment_ids[:settings.judg_fused_lane]})
    by_id = get_chunks_by_ids(need_full)
    for p in pin_rows:
        by_id.setdefault(p["id"], p)

    def _filt(rows: list[dict]) -> list[dict]:
        rows = [s for s in rows if not s.get("excluded")]
        rows = [s for s in rows if s.get("scope", "global") in allowed]
        # 2026-07-10 metadata filters (FTS-leg rows bypass Qdrant payload
        # filters, so re-apply here):
        cur_ed = settings.current_statute_edition
        rows = [s for s in rows
                if not s.get("edition") or s.get("edition") == cur_ed
                or (cur_ed and s.get("edition") == cur_ed[:4])]
        if acts:      # explicit act named → statute rows must match
            rows = [s for s in rows
                    if s.get("doc_type") not in ("act", "rule", "schedule")
                    or not s.get("act") or s.get("act") in acts]
        if not legacy_ok:
            rows = [s for s in rows if s.get("tax_family") != "legacy"]
        if as_of_date:
            rows = [s for s in rows if _in_force(s, as_of_date)]
        return rows

    # Statute lane: CE never sees judgments (t5_nojudg finding).
    lane = _dedupe_authority(_filt(
        pin_rows + [by_id[c] for c in statute_ids if c in by_id and c not in pin_ids]))
    # V2 guidance POOL quota: cap guidance at CE-pool entry so act/rule rows
    # survive into the pool (composition caps can't recall what never entered).
    if settings.guidance_rerank_quota:
        statute_rows, g = [], 0
        for s in lane:
            if s.get("doc_type") in _GUIDANCE:
                if g >= settings.guidance_rerank_quota:
                    continue
                g += 1
            statute_rows.append(s)
            if len(statute_rows) >= settings.rerank_pool:
                break
    else:
        statute_rows = lane[:settings.rerank_pool]
    ordered_statute = rerank(query, statute_rows) if statute_rows else []
    if ordered_statute:
        k = settings.rrf_k
        blended = []
        for cr, s in enumerate(ordered_statute):
            fr = rank_of.get(s["id"], len(fused_ids))
            score = settings.ce_weight / (k + cr) + 1.0 / (k + fr)
            if s.get("doc_type") in ("act", "rule", "schedule"):
                score += settings.statute_blend_bonus
                # 2026-07-10 act-match bonus: acts named → matching rows up;
                # none named → soft CGST default (audit practice), never hard.
                a = s.get("act") or ""
                if (acts and a in acts) or (not acts and a.startswith("cgst")):
                    score += settings.act_match_bonus
            blended.append((score, s))
        ordered_statute = [s for _, s in
                           sorted(blended, key=lambda x: x[0], reverse=True)]

    # Judgment lane + dense-similarity-margin lead.
    judg_rows = _filt([by_id[c] for c in judgment_ids[:settings.judg_fused_lane]
                       if c in by_id])
    top_j = vec_judg[0][1] if vec_judg else None
    top_s = vec_statute[0][1] if vec_statute else None
    judgment_lead = bool(judg_rows and top_j is not None and top_s is not None
                         and (top_j - top_s) >= settings.judg_lead_margin)

    ordered = ([judg_rows[0]] + ordered_statute + judg_rows[1:]
               if judgment_lead else ordered_statute + judg_rows)
    if not ordered:
        return []

    statute_node_ids = [s["node_id"] for s in ordered_statute[:3]]
    final = _compose(ordered, top_k, pin_ids, statute_node_ids)

    hits: list[Hit] = []
    for s in final:
        expanded = _expand_case(s) if s.get("doc_type") == "judgment" else []
        hits.append(Hit(
            chunk_id=s["id"], text=s["text"], reference=_display_ref(s),
            source="", score=round(1.0 / (rank_of.get(s["id"], 0) + 1), 4),
            doc_type=s.get("doc_type", ""), page_start=s.get("page_start", 0),
            page_end=s.get("page_end", 0), node_id=s.get("node_id", ""),
            expanded=expanded))
    return hits
