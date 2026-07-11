"""V2 citation graph — regex extraction + resolution (adapted from the V1
`app/rag/citations.py`, which is eval-proven; table names retargeted to the V2
schema and resolution reads the V2 `chunks` table).

Statute is always an edge TARGET, never a source. Unresolved edges double as
the corpus-gap report.
"""
from __future__ import annotations

import re
import sqlite3
from collections import defaultdict

SOURCE_DOC_TYPES = ("judgment", "circular", "notification", "instruction",
                    "guideline", "letter", "faq", "press_release")

_NUM = r"\d{1,3}[A-Z]{0,2}"


def _ocr_num(tok: str) -> str:
    return re.sub(r"[lIO]", lambda m: {"l": "1", "I": "1", "O": "0"}[m.group(0)], tok)


def _act_prefix(window: str) -> str:
    w = window.lower()
    if "igst" in w or "integrated goods" in w:
        return "IGST"
    if "utgst" in w or "union territory goods" in w:
        return "UTGST"
    if "compensation to states" in w or "cess act" in w:
        return "CESS"
    return "CGST"


# chunks.act column value → citation-key prefix (2026-07-10 metadata schema).
ACT_TO_PREFIX = {
    "cgst_act": "CGST", "cgst_rules": "CGST",
    "igst_act": "IGST", "igst_rules": "IGST",
    "utgst_act": "UTGST", "compensation_act": "CESS",
}

# Explicit act-family mention in a QUERY → hard retrieval filter (2026-07-10
# decision: filter only when the user NAMES an act; bare 'GST' stays broad,
# and no act named → soft CGST boost in the blend, never a hard filter).
_QUERY_ACT_RES: list[tuple[re.Pattern, tuple[str, ...]]] = [
    (re.compile(r"(?i)\bIGST\b|\bintegrated\s+goods\s+and\s+services\s+tax\b"),
     ("igst_act", "igst_rules")),
    (re.compile(r"(?i)\bUTGST\b|\bunion\s+territory\s+goods\s+and\s+services\s+tax\b"),
     ("utgst_act",)),
    (re.compile(r"(?i)\bcompensation\s+(?:to\s+states|cess)\b|\bcess\s+act\b"),
     ("compensation_act",)),
    (re.compile(r"(?i)\bCGST\b|\bcentral\s+goods\s+and\s+services\s+tax\b"),
     ("cgst_act", "cgst_rules")),
]


def query_act_filter(query: str) -> set[str]:
    """Acts the query EXPLICITLY names → allowed `chunks.act` values for the
    statute lane. Empty set = no explicit act = no hard filter."""
    acts: set[str] = set()
    for rx, vals in _QUERY_ACT_RES:
        if rx.search(query or ""):
            acts.update(vals)
    return acts


def _expand_nums(blob: str) -> list[str]:
    blob = re.sub(r"\([^()]*\)", " ", blob)
    out: list[str] = []

    def _range(m: re.Match) -> str:
        a, b = m.group(1), m.group(2)
        if a.isdigit() and b.isdigit() and 0 < int(b) - int(a) <= 10:
            out.extend(str(n) for n in range(int(a), int(b) + 1))
            return " "
        return f"{a} {b}"

    blob = re.sub(rf"({_NUM})\s+to\s+({_NUM})", _range, blob)
    out.extend(re.findall(_NUM, blob))
    seen: set[str] = set()
    uniq = [n.upper() for n in out if not (n.upper() in seen or seen.add(n.upper()))]
    return uniq[:25]


def _list_re(word: str) -> str:
    return (rf"{_NUM}(?:\s*\([^()]{{1,12}}\))*"
            rf"(?:\s*(?:,|and|or|to|read\s+with|/)\s*(?:{word})?\s*"
            rf"{_NUM}(?:\s*\([^()]{{1,12}}\))*)*")


_SEC_RE = re.compile(rf"\bsections?\s+({_list_re('sections?')})", re.I)
_US_RE = re.compile(rf"\bu/ss?\.?\s*({_list_re('sections?')})", re.I)
_RULE_RE = re.compile(rf"\brules?\s+({_list_re('rules?')})", re.I)
_CIR_RE = re.compile(r"\bcirculars?\s+no\.?\s*[:\-]?\s*([0-9][0-9A-Za-z/.\-]*)", re.I)
_NTF_RE = re.compile(r"\bnotifications?\s+no\.?\s*[:\-]?\s*([0-9][0-9A-Za-z/.\-]*)", re.I)
_INS_RE = re.compile(r"\binstructions?\s+no\.?\s*[:\-]?\s*([0-9OlI][0-9A-Za-z/.\-]*)", re.I)
_CASE_RES = (
    re.compile(r"\[?(20\d{2}|19\d{2})\]?\s*(\d+)\s*taxmann\.?\s*com\s*(\d+)", re.I),
    re.compile(r"[\[(]?(\d{4})[\])]?\s+(\d+)\s+SCC\s+(\d+)"),
    re.compile(r"[\[(]?(\d{4})[\])]?\s*SCC\s*\(([A-Za-z.]+)\)\s*(\d+)"),
    re.compile(r"\bAIR\s+(\d{4})\s+(SC)\s+(\d+)"),
)

_NTF_TAX = (("central tax (rate)", "CTR"), ("integrated tax (rate)", "ITR"),
            ("union territory tax", "UTT"), ("central tax", "CT"),
            ("integrated tax", "IT"), ("compensation cess", "CC"))


def _ntf_suffix(window: str) -> str:
    w = " ".join(window.lower().split())
    for needle, code in _NTF_TAX:
        if needle in w:
            return f"-{code}"
    return ""


def extract_refs(text: str) -> list[tuple[str, str, str]]:
    """All explicit citations in `text` → [(edge_type, target_key, span)]."""
    refs: list[tuple[str, str, str]] = []

    def win(m: re.Match) -> str:
        return text[m.end(): m.end() + 80]

    for rx in (_SEC_RE, _US_RE):
        for m in rx.finditer(text):
            act = _act_prefix(win(m))
            for n in _expand_nums(m.group(1)):
                refs.append(("cites_section", f"{act}:S:{n}", m.group(0)[:120]))
    for m in _RULE_RE.finditer(text):
        act = _act_prefix(win(m))
        for n in _expand_nums(m.group(1)):
            refs.append(("cites_rule", f"{act}:R:{n}", m.group(0)[:120]))
    for m in _CIR_RE.finditer(text):
        refs.append(("cites_circular", f"CIR:{_ocr_num(m.group(1)).rstrip('.-')}",
                     m.group(0)[:120]))
    for m in _NTF_RE.finditer(text):
        tok = m.group(1)
        core = re.split(r"-(?=[A-Za-z])", tok)[0]
        tail = tok[len(core):] + text[m.end():m.end() + 60]
        refs.append(("cites_notification",
                     f"NTF:{_ocr_num(core).rstrip('.-')}{_ntf_suffix(tail)}",
                     m.group(0)[:120]))
    for m in _INS_RE.finditer(text):
        refs.append(("cites_instruction", f"INS:{_ocr_num(m.group(1)).rstrip('.-')}",
                     m.group(0)[:120]))
    for rx in _CASE_RES:
        for m in rx.finditer(text):
            g = m.groups()
            if "taxmann" in rx.pattern:
                key = f"CASE:[{g[0]}] {g[1]} taxmann.com {g[2]}"
            elif "AIR" in rx.pattern:
                key = f"CASE:AIR {g[0]} SC {g[2]}"
            elif "[A-Za-z.]" in rx.pattern:
                key = f"CASE:[{g[0]}] SCC ({g[1].strip('.')}) {g[2]}"
            else:
                key = f"CASE:[{g[0]}] {g[1]} SCC {g[2]}"
            refs.append(("cites_case", key, m.group(0)[:120]))
    return refs


def store_edges_for_chunks(conn: sqlite3.Connection, chunks: list[dict],
                           self_citation: str | None = None) -> int:
    written = 0
    for c in chunks:
        if c.get("doc_type") not in SOURCE_DOC_TYPES:
            continue
        agg: dict[tuple[str, str], list] = {}
        for edge_type, key, span in extract_refs(c.get("text") or ""):
            if self_citation and self_citation in key:
                continue
            slot = agg.setdefault((edge_type, key), [0, span])
            slot[0] += 1
        for (edge_type, key), (n, span) in agg.items():
            conn.execute(
                "INSERT INTO citation_edges"
                " (src_node_id, src_doc_type, edge_type, target_key, weight, span)"
                " VALUES (?,?,?,?,?,?)"
                " ON CONFLICT(src_node_id, edge_type, target_key)"
                " DO UPDATE SET weight=excluded.weight, span=excluded.span",
                (c["node_id"], c["doc_type"], edge_type, key, float(n), span))
            written += 1
    return written


# ------------------------------------------------------- resolution

# (?i): the bare-law book typesets newly-inserted provisions in lowercase
# ('section 74A'), so the case-sensitive pattern left them without pins
# (2026-07-05: Section 74A had no CGST:S:74A pin). Group values are
# normalized by the consumer.
_TITLE_RE = re.compile(r"(?i)^(Section|Rule)\s+(\d{1,3}[A-Z]{0,2})\b")
_MIN_BODY = 300


def build_statute_map(conn: sqlite3.Connection) -> dict[str, str]:
    """{CGST:S:16 / IGST:S:17 / CGST:R:36 → node_id}.

    2026-07-10 REWRITE: act-qualified keys from the `chunks.act` column. The
    old map forced every provision to CGST:* — 'Section 17 of the IGST Act'
    pinned the CGST provision. Rows carrying act metadata now key under their
    own act (constitution_amendment rows get no pins at all — the impostor
    family the 2026-07-05 pin-poisoning fix band-aided). Legacy rows without
    act metadata (pre-migration DBs) fall through to the old CGST heuristic."""
    rows = conn.execute(
        "SELECT c.node_id, c.title, c.doc_type, length(c.text) L,"
        "       COALESCE(c.act,'') act FROM chunks c"
        " JOIN sources s ON s.id = c.source_id"
        " WHERE c.doc_type IN ('act','rule') AND c.scope='global'"
        " AND c.effective_to IS NULL AND c.excluded=0"
        " AND LOWER(s.filename) NOT LIKE '%amendment%'"
        " AND LOWER(s.filename) NOT LIKE '%constitution%'"
        " AND LOWER(COALESCE(s.label,'')) NOT LIKE '%amendment%'"
        " AND LOWER(COALESCE(s.label,'')) NOT LIKE '%constitution%'"
        " ORDER BY c.id").fetchall()
    # Careful: CGST has "Section 28. Amendment of registration" — match only
    # constitutional-amendment phrasings, not the word 'amendment' alone.
    _amend_title = re.compile(
        r"(?i)(amendment of (the|article|first|sixth|seventh)|"
        r"insertion of new|substitution of new|omission of|"
        r"compensation to states for loss|of the constitution)")
    cands: dict[str, list] = defaultdict(list)
    for node_id, title, doc_type, L, act in rows:
        if act == "constitution_amendment":
            continue                      # never a pin target
        prefix = ACT_TO_PREFIX.get(act, "")
        if not prefix:                    # legacy row: old CGST heuristic
            if "(cont." in (title or "") or _amend_title.search(title or ""):
                continue
            prefix = "CGST"
        m = _TITLE_RE.match(title or "")
        if not m:
            continue
        kind = "S" if m.group(1).lower() == "section" else "R"
        if (kind == "S") != (doc_type == "act"):
            continue
        cands[f"{prefix}:{kind}:{m.group(2).upper()}"].append((L, node_id))
    out: dict[str, str] = {}
    for key, lst in cands.items():
        real = [c for c in lst if c[0] >= _MIN_BODY]
        if real:
            out[key] = real[0][1]      # first-in-book
    return out


# notif_subtype column value → the _ntf_suffix code used in query-side keys.
_SUBTYPE_TO_CODE = {
    "central_tax": "CT", "central_tax_rate": "CTR",
    "integrated_tax": "IT", "integrated_tax_rate": "ITR",
    "ut_tax": "UTT", "ut_tax_rate": "UTT",
    "comp_cess": "CC", "comp_cess_rate": "CC",
}


def build_guidance_map(conn: sqlite3.Connection) -> dict[str, str]:
    """{INS:num / CIR:num / NTF:num[-CT] → first chunk node_id}.

    2026-07-10: prefers the instrument_no/notif_subtype metadata columns
    (subtype-suffixed keys let 'Notification 13/2020-Central Tax' resolve
    exactly); falls back to label parsing for pre-migration rows."""
    out: dict[str, str] = {}
    itype_prefix = {"instruction": "INS", "order": "INS",
                    "office_memorandum": "INS", "circular": "CIR",
                    "corrigendum": "CIR", "trade_notice": "CIR",
                    "clarification": "CIR", "notification": "NTF"}
    try:
        rows = conn.execute(
            "SELECT c.instrument_type, c.instrument_no, c.notif_subtype,"
            "       c.node_id, MIN(c.id) FROM chunks c"
            " WHERE c.scope='global' AND COALESCE(c.instrument_no,'') != ''"
            " GROUP BY c.source_id").fetchall()
    except sqlite3.OperationalError:
        rows = []
    for itype, no, sub, node_id, _ in rows:
        p = itype_prefix.get(itype or "")
        if not p:
            continue
        num = _ocr_num(no).rstrip(".-")
        if p == "NTF":
            code = _SUBTYPE_TO_CODE.get(sub or "")
            if code:
                out.setdefault(f"NTF:{num}-{code}", node_id)
        out.setdefault(f"{p}:{num}", node_id)

    rows = conn.execute(
        "SELECT s.label, c.node_id, MIN(c.id) FROM chunks c"
        " JOIN sources s ON s.id = c.source_id"
        " WHERE c.doc_type IN ('instruction','circular','guideline','notification','letter','faq')"
        "   AND c.scope='global' GROUP BY c.source_id").fetchall()
    label_re = re.compile(
        r"(Instruction|Circular|Notification)\s+No\.?\s*[:\-]?\s*([0-9OlI][0-9A-Za-z/.\-]*)", re.I)
    prefix = {"instruction": "INS", "circular": "CIR", "notification": "NTF"}
    for label, node_id, _ in rows:
        m = label_re.search(label or "")
        if not m:
            continue
        key = f"{prefix[m.group(1).lower()]}:{_ocr_num(m.group(2)).rstrip('.-')}"
        out.setdefault(key, node_id)
    return out


def build_case_map(conn: sqlite3.Connection) -> dict[str, str]:
    rows = conn.execute(
        "SELECT notification_ref, node_id, MIN(id) FROM chunks"
        " WHERE doc_type='judgment' AND scope='global' AND notification_ref != ''"
        " GROUP BY source_id").fetchall()
    return {f"CASE:{ref.split(' (')[0]}": node_id for ref, node_id, _ in rows if ref}


def resolve_targets(conn: sqlite3.Connection) -> dict:
    mapping = {**build_statute_map(conn), **build_guidance_map(conn),
               **build_case_map(conn)}
    for key, node_id in mapping.items():
        conn.execute("UPDATE citation_edges SET target_node_id=? WHERE target_key=?",
                     (node_id, key))
    total, unresolved = conn.execute(
        "SELECT COUNT(*), SUM(target_node_id IS NULL) FROM citation_edges").fetchone()
    return {"edges_total": total or 0, "edges_unresolved": unresolved or 0,
            "keys_mapped": len(mapping)}


def refresh_in_degree(conn: sqlite3.Connection) -> None:
    conn.execute(
        "UPDATE judgment_meta SET in_degree = COALESCE(("
        " SELECT COUNT(DISTINCT e.src_node_id) FROM citation_edges e"
        " WHERE e.target_node_id = judgment_meta.node_id"
        "   AND e.edge_type='cites_case'"
        "   AND e.src_node_id != judgment_meta.node_id), 0)")


def judgments_citing(conn: sqlite3.Connection, target_node_ids: list[str],
                     limit: int = 6) -> list[str]:
    """Authority-ranked judgments that cite any of the given statute node_ids
    (SC > HC > tribunal, landmark first, recent first). V2 wires this into
    _compose backfill — V1 built it but never called it (lesson #6)."""
    ids = [n for n in (target_node_ids or []) if n]
    if not ids:
        return []
    ph = ",".join("?" for _ in ids)
    try:
        rows = conn.execute(
            f"SELECT e.src_node_id FROM citation_edges e"
            f" JOIN judgment_meta j ON j.node_id = e.src_node_id"
            f" WHERE e.target_node_id IN ({ph}) AND e.src_doc_type='judgment'"
            f" GROUP BY e.src_node_id"
            f" ORDER BY MIN(j.court_level) ASC, MAX(j.in_degree) DESC,"
            f"          MAX(j.decision_date) DESC, MAX(e.weight) DESC LIMIT ?",
            (*ids, limit)).fetchall()
    except Exception:
        return []
    return [r[0] for r in rows]


def unresolved_report(conn: sqlite3.Connection) -> str:
    rows = conn.execute(
        "SELECT target_key, edge_type, COUNT(*) n, SUM(weight) w"
        " FROM citation_edges WHERE target_node_id IS NULL"
        " GROUP BY target_key ORDER BY n DESC, w DESC LIMIT 500").fetchall()
    lines = ["# V2 unresolved citation edges — corpus gap report", "",
             "| target_key | edge_type | citing chunks | mentions |", "|---|---|---|---|"]
    lines += [f"| {k} | {e} | {n} | {int(w or 0)} |" for k, e, n, w in rows]
    return "\n".join(lines) + "\n"
