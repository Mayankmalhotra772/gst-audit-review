"""S8 — V3 retriever. QueryPlan → hybrid candidates → RRF → pins →
version select → parent expansion → CE⊕fused blend → typed Hits.

Degrades gracefully: no Qdrant/vectors → FTS-only; no CE model → fused order.
"""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field

from . import citations
from .config import settings
from .db import (children_of, get_chunk_types, get_chunks_by_ids, get_conn,
                 now, timeline_for, version_for)
from .index import fts
from .planner import QueryPlan, plan_query

_GUIDANCE = {"instruction", "circular", "guideline", "letter", "faq",
             "notification", "press_release"}
_AUTHORITY = {"act": 0, "rule": 0, "schedule": 0, "judgment": 1,
              "circular": 1, "notification": 1, "instruction": 2,
              "guideline": 2, "letter": 2, "faq": 2, "press_release": 3}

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
                    print(f"[retriever] pin maps failed: {exc}")
                    _PIN_MAPS = {}
    return _PIN_MAPS


@dataclass
class Hit:
    kind: str                    # statute|guidance|judgment
    label: str
    path: str = ""
    act: str = ""
    provision_num: str = ""
    instrument_no: str = ""
    court_level: str = ""
    year: int = 0
    chunk_id: int = 0
    source: str = ""             # source filename (eval + provenance)
    page_start: int = 0
    version_note: str = ""
    matched: str = ""            # child label that actually matched
    text: str = ""               # expanded provision / doc text
    score: float = 0.0
    query_top_sim: float = 0.0   # top dense cosine of the QUERY vs corpus (same on all hits; 0 = dense unavailable) — retrieve-first gate signal
    timeline: list[dict] = field(default_factory=list)


def _rrf(*lists: list[tuple[int, float]]) -> list[int]:
    fused: dict[int, float] = {}
    k = settings.rrf_k
    for ranked in lists:
        for r, (cid, _s) in enumerate(ranked):
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (k + r + 1)
    return sorted(fused, key=lambda c: fused[c], reverse=True)


def _dense(qvec, limit, judgments=None, acts=None, exclude_legacy=True):
    try:
        from .index.qdrant_index import QdrantIndex
        return QdrantIndex().search(qvec, limit, judgments=judgments,
                                    acts=acts, exclude_legacy=exclude_legacy)
    except Exception:
        return []


def _embed(q: str):
    try:
        from .embed import embed_query
        return embed_query(q)
    except Exception:
        return None


def _rerank(query: str, rows: list[dict]) -> list[dict]:
    """Remote CE → local CE → fused order. FAILURE IS LOUD (2026-07-11: a
    silent CE load failure returned unranked rows and quietly cost ~8 golden
    points — twice)."""
    try:
        from sentence_transformers import CrossEncoder
        model = _rerank._m if hasattr(_rerank, "_m") else CrossEncoder(
            settings.reranker_local_model)
        _rerank._m = model
        scores = model.predict([(query, r["text"][:1500]) for r in rows])
        return [r for _s, r in sorted(zip(scores, rows),
                                      key=lambda x: -x[0])]
    except Exception as exc:
        if not getattr(_rerank, "_warned", False):
            _rerank._warned = True
            print(f"[retriever] !!! CE RERANKER UNAVAILABLE — fused order only "
                  f"(quality degraded): {exc}", flush=True)
        return rows


def _expand(parent_row: dict, matched: dict, conn, as_of: str | None) -> tuple[str, str, list[dict]]:
    """Whole-provision expansion (plan S8c). → (text, version_note, timeline)."""
    note = ""
    timeline: list[dict] = []
    text = parent_row["text"]
    if parent_row.get("node_id"):
        timeline = timeline_for(conn, parent_row["node_id"])
        if as_of:
            v = version_for(conn, parent_row["node_id"], as_of)
            if v:
                text, note = v["text"], v["title_note"]
    if len(text) > settings.expand_budget_chars:
        kids = children_of(conn, parent_row["id"])
        keep = [matched.get("text", "")]
        budget = settings.expand_budget_chars - len(keep[0])
        head = text[:2000]
        keep.insert(0, head)
        for k in kids:
            if k["id"] == matched.get("id"):
                continue
            if budget - len(k["text"]) < 0:
                break
            keep.append(k["text"])
            budget -= len(k["text"])
        text = "\n\n".join(keep)[:settings.expand_budget_chars]
    return text, note, timeline


def _kind(dt: str) -> str:
    if dt in ("act", "rule", "schedule"):
        return "statute"
    if dt == "judgment":
        return "judgment"
    return "guidance"


def retrieve(query: str, top_k: int | None = None, as_of_date: str | None = None,
             scope: str | None = None) -> list[Hit]:
    plan = plan_query(query)
    try:
        from .planner_llm import augment
        augment(plan)                 # no-op unless regex planner found nothing
    except Exception:
        pass
    if as_of_date:
        plan.as_of = as_of_date
    top_k = top_k or settings.top_k
    if len(plan.pins) > 1:
        top_k = min(top_k + len(plan.pins) - 1, top_k + 3)

    lexical = fts.search(plan.text, settings.pool)
    qvec = _embed(plan.text)
    vec_stat = _dense(qvec, settings.pool, judgments=False,
                      acts=plan.acts or None) if qvec else []
    vec_judg = (_dense(qvec, settings.judg_vec_pool, judgments=True,
                       exclude_legacy=not plan.legacy_ok)
                if qvec and not (plan.doc_types and "judgment" not in plan.doc_types)
                else [])
    if not lexical and not vec_stat and not vec_judg:
        return []
    top_sim = max(vec_stat[0][1] if vec_stat else 0.0,
                  vec_judg[0][1] if vec_judg else 0.0)
    fused = _rrf(lexical, vec_stat, vec_judg)
    rank_of = {cid: r for r, cid in enumerate(fused)}

    # pins → chunk ids, mid-pool entry
    pmaps = _pin_maps()
    pin_ids = []
    for key in plan.pins:
        cid = pmaps.get(key)
        if cid and cid not in pin_ids:
            pin_ids.append(cid)
            rank_of.setdefault(cid, settings.rerank_pool)

    wide = fused[:400] + [c for c in pin_ids if c not in fused[:400]]
    types = get_chunk_types(wide)

    def _ok(cid: int) -> bool:
        t = types.get(cid)
        if not t or t["excluded"]:
            return False
        if t["scope"] not in ({"global"} | ({scope} if scope else set())):
            return False
        if plan.doc_types and t["doc_type"] not in plan.doc_types:
            return False
        return True

    # collapse children → their parent chunk (one slot per provision)
    order: list[int] = []
    child_hit: dict[int, int] = {}       # parent id → matched child id
    for cid in wide:
        if not _ok(cid):
            continue
        t = types[cid]
        target = t["parent_chunk_id"] or cid
        if t["parent_chunk_id"]:
            child_hit.setdefault(target, cid)
        if target not in order:
            order.append(target)

    # Fetch statute/guidance head + judgment lane SEPARATELY: at 107k judgment
    # chunks the top judgments often sit beyond fused rank 120 — truncating
    # `order` first starved the lane entirely (golden judgment 0/4).
    # `order` holds collapsed PARENT ids, which `types` (built on the child-
    # level `wide` list) may not cover — light second lookup.
    ptypes = get_chunk_types(order[:400])
    stat_ids = [c for c in order
                if ptypes.get(c, {}).get("doc_type") != "judgment"][:120]
    judg_ids = [c for c in order
                if ptypes.get(c, {}).get("doc_type") == "judgment"][:settings.judg_fused_lane]
    rows = get_chunks_by_ids(stat_ids + judg_ids + list(child_hit.values()))
    stat_lane = [rows[c] for c in stat_ids if c in rows
                 and rows[c]["doc_type"] != "judgment"]
    judg_lane = [rows[c] for c in judg_ids if c in rows]

    # act filter on FTS-leg leakage + legacy default-exclude
    if plan.acts:
        stat_lane = [r for r in stat_lane
                     if r["doc_type"] not in ("act", "rule", "schedule")
                     or not r["act"] or r["act"] in plan.acts]
    if not plan.legacy_ok:
        judg_lane = [r for r in judg_lane if r.get("tax_family") != "legacy"]
    if plan.as_of:
        def _in_force(r):
            ef, et = r.get("effective_from"), r.get("effective_to")
            return (not ef or ef <= plan.as_of) and (not et or et >= plan.as_of)
        # statute versions handled in _expand; guidance filtered directly
        stat_lane = [r for r in stat_lane
                     if r["doc_type"] in ("act", "rule", "schedule") or _in_force(r)]

    # AMENDMENT GRAPH WALK (2026-07-12): 'which notification amended X' —
    # add X itself + every guidance doc whose citation edge targets X (the
    # amending instruments). These are exact-relationship answers: they enter
    # ahead of topical candidates and bypass the guidance cap.
    priority_ids: set[int] = set(pin_ids)
    if plan.amend_of:
        try:
            with get_conn() as conn:
                core = plan.amend_of.split("-")[0]
                citing = [int(r2[0]) for r2 in conn.execute(
                    "SELECT DISTINCT src_node_id FROM citation_edges"
                    " WHERE (target_key = ? OR target_key LIKE ?)"
                    " AND src_doc_type NOT IN ('judgment') LIMIT 8",
                    (plan.amend_of, core + "%")) if str(r2[0]).isdigit()]
            crows = get_chunks_by_ids(citing)
            for cid2, r2 in crows.items():
                if r2.get("excluded"):
                    continue
                priority_ids.add(cid2)
                if all(x["id"] != cid2 for x in stat_lane):
                    stat_lane.insert(0, r2)
                rank_of.setdefault(cid2, settings.rerank_pool)
        except Exception as exc:
            print(f"[retriever] amend-walk failed: {exc}")

    # pin-first: ensure pinned parents present (respecting the act filter —
    # a mis-attributed pin must not bypass an explicit act scope)
    for cid in reversed(pin_ids):
        r = rows.get(cid) or get_chunks_by_ids([cid]).get(cid)
        if not r:
            continue
        if plan.acts and r.get("act") and r["act"] not in plan.acts:
            continue
        if all(x["id"] != r["id"] for x in stat_lane):
            stat_lane.insert(0, r)

    # guidance pool quota + CE pool cap
    lane, g = [], 0
    for r in stat_lane:
        if r["doc_type"] in _GUIDANCE:
            if g >= settings.guidance_rerank_quota:
                continue
            g += 1
        lane.append(r)
        if len(lane) >= settings.rerank_pool:
            break
    ordered = _rerank(plan.text, lane) if lane else []
    k = settings.rrf_k
    blended = []
    for cr, r in enumerate(ordered):
        fr = rank_of.get(child_hit.get(r["id"], r["id"]), len(fused))
        score = settings.ce_weight / (k + cr) + 1.0 / (k + fr)
        if r["id"] in pin_ids:
            score += settings.pin_blend_bonus   # lift into top-k, never forced #1
        if plan.boost_instrument and \
                r.get("instrument_type") == plan.boost_instrument:
            score += settings.instrument_match_bonus  # query NAMED this instrument kind
        if r["doc_type"] in ("act", "rule", "schedule"):
            score += settings.statute_blend_bonus
            a = r.get("act") or ""
            if (plan.acts and a in plan.acts) or (not plan.acts and a.startswith("cgst")):
                score += settings.act_match_bonus
        blended.append((score, r))
    ordered = [r for _s, r in sorted(blended, key=lambda x: -x[0])]

    # JUDGMENT LEAD (V2 T8.6, gate-proven): a case-seeking query has its top
    # judgment markedly MORE dense-similar than its top statute — lead with it.
    top_j = vec_judg[0][1] if vec_judg else None
    top_s = vec_stat[0][1] if vec_stat else None
    judgment_lead = bool(judg_lane and top_j is not None and top_s is not None
                         and (top_j - top_s) >= settings.judg_lead_margin)

    if plan.judgment_only:
        final_rows = judg_lane[:top_k]
    else:
        stream = ([judg_lane[0]] + ordered + judg_lane[1:]) if judgment_lead \
            else (ordered + judg_lane)
        # RESERVED PRIORITY SLOTS (plan.md V2 #7, implemented 2026-07-12):
        # explicitly-cited instruments/provisions + amend-graph answers are
        # GUARANTEED presence in the final top_k — the CE legitimately ranks
        # amendment-vocabulary texts above the cited doc itself ('which ntf
        # amended 29/2020' → 82/2020 outranked the pinned 29/2020).
        n_reserve = (3 if plan.amend_of else settings.pin_reserved_slots)
        final_rows = [r for r in stat_lane
                      if r["id"] in priority_ids][:min(n_reserve, top_k)]
        guid = sum(r["doc_type"] in _GUIDANCE for r in final_rows)
        judg = 0
        for r in stream:
            if len(final_rows) >= top_k:
                break
            dt = r["doc_type"]
            if (dt in _GUIDANCE and guid >= settings.guidance_cap
                    and r["id"] not in priority_ids):   # pins + amend-graph exempt
                continue
            if dt == "judgment" and judg >= settings.judgment_cap:
                continue
            if any(x["id"] == r["id"] for x in final_rows):
                continue
            guid += dt in _GUIDANCE
            judg += dt == "judgment"
            final_rows.append(r)
        # presence guaranteed, ORDER stays rank-driven (V2 lesson: forcing
        # seeded rows to rank-1 displaced correct hits) — post-sort by stream
        # position; seeded rows absent from stream sort behind rank-driven
        # rows but ahead of nothing they displaced.
        order_ix = {r["id"]: i for i, r in enumerate(stream)}
        final_rows.sort(key=lambda r: order_ix.get(r["id"], 1 << 30))
        # RESERVED JUDGMENT SLOT: statute must not monopolize top_k when case
        # law is present — golden judgment queries died with 0 judgment slots
        # (V3 regression vs V2, 2026-07-11). Swap the last statute row out.
        if (judg_lane and judg == 0 and len(final_rows) >= top_k
                and len(final_rows) >= 3          # never evict rank-1/2 (top_k=1/2 stays statute)
                and not (plan.doc_types and "judgment" not in plan.doc_types)):
            # merit-based eviction only: the judgment must have OUT-FUSED the
            # last statute row — a blanket swap cost paraphrased 0.65→0.45.
            jr = rank_of.get(child_hit.get(judg_lane[0]["id"], judg_lane[0]["id"]),
                             len(fused))
            er = rank_of.get(child_hit.get(final_rows[-1]["id"], final_rows[-1]["id"]),
                             len(fused))
            if jr < er and final_rows[-1]["id"] not in pin_ids:
                final_rows[-1] = judg_lane[0]

    hits: list[Hit] = []
    with get_conn() as conn:
        src_names = {r2[0]: r2[1] for r2 in conn.execute(
            "SELECT id, filename FROM sources")}
        for r in final_rows:
            matched = rows.get(child_hit.get(r["id"], r["id"]), r)
            text, note, tl = _expand(r, matched, conn, plan.as_of)
            hits.append(Hit(
                kind=_kind(r["doc_type"]), label=r["title"], path=r["path"],
                source=src_names.get(r.get("source_id"), ""),
                act=r.get("act", ""), provision_num=r.get("provision_num", ""),
                instrument_no=r.get("instrument_no", ""),
                court_level=r.get("court_level", ""), year=r.get("year", 0),
                chunk_id=r["id"], page_start=r.get("page_start", 0),
                version_note=note, matched=matched.get("title", ""),
                text=text,
                score=round(1.0 / (rank_of.get(r["id"], 0) + 1), 4),
                query_top_sim=round(float(top_sim), 4),
                timeline=[{k2: t[k2] for k2 in
                           ("amend_type", "instrument", "effective_from",
                            "instrument_chunk_id", "instrument_title")
                           if k2 in t} for t in tl]))
        conn.execute("INSERT INTO query_log (ts, query, plan, hit_ids)"
                     " VALUES (?,?,?,?)",
                     (now(), query, json.dumps({
                         "acts": sorted(plan.acts),
                         "doc_types": sorted(plan.doc_types),
                         "as_of": plan.as_of, "pins": plan.pins}),
                      json.dumps([h.chunk_id for h in hits])))
    return hits
