"""T2 citation graph: regex extraction of explicit legal citations into
citation_edges, plus the idempotent resolution pass (idea.txt §2, deliverable 2).

Design constraints honored here:
- Sources are GUIDANCE + JUDGMENTS (judgment/circular/instruction/guideline,
  later sample_remarks). Statute is the TARGET of edges, never the source —
  matches the citation_edges.src_doc_type comment in the DDL.
- target_key is normalized and written even when the target is not (yet)
  ingested; a separate resolution pass fills target_node_id. Unresolved edges
  double as the corpus-gap report.
- Everything takes an explicit sqlite3 connection: no app config, no model
  deps — runs in any environment (ingest hook, backfill runner, tests).
- Retrieval is untouched: this module only ADDS tables/rows (T2 contract:
  metrics must not move).

node_id resolution caveats (measured on the live DB, 2026-06-11):
- The heading regex is case-insensitive, so mid-provision line starts
  ("section 73, for certain tax periods...") produced FALSE statute rows with
  lowercase titles. Real provisions are capitalized ("Section 73. ...").
  The resolver therefore matches titles CASE-SENSITIVELY.
- The bare-law book holds several Acts (CGST, then IGST, UTGST, Cess) whose
  section numbers overlap 1-25. CGST keys resolve to the FIRST in-book
  occurrence (CGST part precedes the rest); explicitly IGST/UTGST-prefixed
  keys are left unresolved until act-qualified titles exist (TOC
  normalization, idea.txt §3).
- A number whose only matching rows are stubs (<300 chars, e.g. TOC lines)
  stays unresolved → surfaces in the unresolved-edges report as 'stub_only'
  (the Rule 86A / q69 gap class, found automatically as designed).
"""
from __future__ import annotations

import re
import sqlite3
from collections import defaultdict

# ---------------------------------------------------------------- DDL

DDL = """
CREATE TABLE IF NOT EXISTS citation_edges (
    id             INTEGER PRIMARY KEY,
    src_node_id    TEXT NOT NULL,
    src_doc_type   TEXT NOT NULL,
    edge_type      TEXT NOT NULL,
    target_key     TEXT NOT NULL,
    target_node_id TEXT,
    weight         REAL DEFAULT 1.0,
    span           TEXT,
    UNIQUE(src_node_id, edge_type, target_key)
);
CREATE INDEX IF NOT EXISTS idx_edges_src        ON citation_edges(src_node_id);
CREATE INDEX IF NOT EXISTS idx_edges_target_key ON citation_edges(target_key);
CREATE INDEX IF NOT EXISTS idx_edges_target_nid ON citation_edges(target_node_id);

CREATE TABLE IF NOT EXISTS judgment_meta (
    node_id          TEXT PRIMARY KEY,
    neutral_citation TEXT NOT NULL,
    court            TEXT,
    court_level      INTEGER DEFAULT 2,
    bench_state      TEXT,
    decision_date    TEXT,
    outcome          TEXT,
    in_degree        INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_jmeta_citation ON judgment_meta(neutral_citation);
"""

# doc_types whose chunks are citation SOURCES (statute cites are footnote
# noise, and sample_remark arrives at T6).
SOURCE_DOC_TYPES = ("judgment", "circular", "instruction", "guideline")


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(DDL)


# ------------------------------------------------------ normalization

_NUM = r"\d{1,3}[A-Z]{0,2}"


def _ocr_num(tok: str) -> str:
    """Fix common OCR digit confusions inside an instrument number
    ('0l/2020-21' → '01/2020-21')."""
    return re.sub(r"[lIO]", lambda m: {"l": "1", "I": "1", "O": "0"}[m.group(0)], tok)


def _act_prefix(window: str) -> str:
    """Infer the Act for a Section/Rule citation from its surrounding text.
    SGST mirrors CGST numbering → normalized to CGST. Default CGST."""
    w = window.lower()
    if "igst" in w or "integrated goods" in w:
        return "IGST"
    if "utgst" in w or "union territory goods" in w:
        return "UTGST"
    if "compensation to states" in w or "cess act" in w:
        return "CESS"
    return "CGST"


def _expand_nums(blob: str) -> list[str]:
    """'69, read with sections 132 and 168' → ['69','132','168'];
    '73 to 75' → ['73','74','75'] (ranges capped at 10)."""
    blob = re.sub(r"\([^()]*\)", " ", blob)   # '36(4)' → '36': sub-clauses out
    out: list[str] = []

    def _range(m: re.Match) -> str:
        a, b = m.group(1), m.group(2)
        if a.isdigit() and b.isdigit() and 0 < int(b) - int(a) <= 10:
            out.extend(str(n) for n in range(int(a), int(b) + 1))
            return " "                      # consumed: expanded
        return f"{a} {b}"                   # over-cap: keep endpoints only

    blob = re.sub(rf"({_NUM})\s+to\s+({_NUM})", _range, blob)
    out.extend(re.findall(_NUM, blob))
    # de-dupe, keep order, drop pathological matches (fee tables etc.)
    seen: set[str] = set()
    uniq = [n.upper() for n in out if not (n.upper() in seen or seen.add(n.upper()))]
    return uniq[:25]


# ------------------------------------------------------- extraction

# Section/Rule reference lists: "sections 132 and 168", "Section 16(2)(c)",
# "rule 36(4)", "u/s 73", "rules 86A and 86B read with rule 21A". The list
# continuation may repeat ONLY the same kind-word — "section 67 read with
# rules 139 to 141" must NOT pull the rules into the section list (the rules
# leg catches them itself).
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
    """All explicit citations in `text` → [(edge_type, target_key, span)].
    Spans are the raw matched text (≤120 chars) for audit/debug."""
    refs: list[tuple[str, str, str]] = []

    def win(m: re.Match) -> str:
        # Act qualifier follows the number ("section 5 of the IGST Act") —
        # a left window would bleed the PREVIOUS citation's act in.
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
        num = _ocr_num(m.group(1)).rstrip(".-")
        refs.append(("cites_circular", f"CIR:{num}", m.group(0)[:120]))
    for m in _NTF_RE.finditer(text):
        tok = m.group(1)
        # Cut a swallowed tax-type word ("94/2020-Central…") out of the number;
        # it comes back as the normalized suffix from the trailing window.
        core = re.split(r"-(?=[A-Za-z])", tok)[0]
        num = _ocr_num(core).rstrip(".-")
        tail = tok[len(core):] + text[m.end():m.end() + 60]
        key = f"NTF:{num}{_ntf_suffix(tail)}"
        refs.append(("cites_notification", key, m.group(0)[:120]))
    for m in _INS_RE.finditer(text):
        num = _ocr_num(m.group(1)).rstrip(".-")
        refs.append(("cites_instruction", f"INS:{num}", m.group(0)[:120]))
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
    """Extract per chunk and upsert edges (src = the citing chunk, per the DDL
    comment). weight = mention count of that key within the chunk. A judgment's
    own neutral citation is excluded via self_citation. Returns edges written."""
    ensure_schema(conn)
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

_TITLE_RE = re.compile(r"^(Section|Rule)\s+(\d{1,3}[A-Z]{0,2})\b")
_MIN_BODY = 300          # below this a row is a TOC/arrangement stub
_SRC_PRIORITY = (("GST-Acts-and-Rules-Bare-Law", 0), ("download", 1))


def _src_rank(source: str) -> int:
    for prefix, rank in _SRC_PRIORITY:
        if source.startswith(prefix):
            return rank
    return 2


def build_statute_map(conn: sqlite3.Connection) -> tuple[dict[str, str], dict]:
    """{target_key → node_id} for CGST sections/rules, plus diagnostics.
    Case-SENSITIVE title match keeps out the false lowercase captures."""
    rows = conn.execute(
        "SELECT node_id, title, source, doc_type, length(text) L FROM gst_sections"
        " WHERE doc_type IN ('act','rule') AND scope='global'"
        " AND effective_to IS NULL ORDER BY id").fetchall()
    cands: dict[str, list] = defaultdict(list)
    for node_id, title, source, doc_type, L in rows:
        if "(cont." in title:
            continue
        m = _TITLE_RE.match(title)
        if not m:
            continue
        kind = "S" if m.group(1) == "Section" else "R"
        # doc_type sanity: a 'Section N' row inside a rules PDF is noise.
        if (kind == "S") != (doc_type == "act"):
            continue
        cands[f"CGST:{kind}:{m.group(2)}"].append((_src_rank(source), L, node_id))
    resolved: dict[str, str] = {}
    diag = {"stub_only": [], "ambiguous": 0}
    for key, lst in cands.items():
        real = sorted([c for c in lst if c[1] >= _MIN_BODY])
        if not real:
            diag["stub_only"].append(key)
            continue
        if len({r[0] for r in real}) > 1 or len(real) > 1:
            diag["ambiguous"] += 1
        resolved[key] = real[0][2]      # best source rank, then first-in-book
    return resolved, diag


def build_guidance_map(conn: sqlite3.Connection) -> dict[str, str]:
    """{INS:num / CIR:num → node_id} from ingested guidance docs' labels
    (first chunk per source carries the doc identity)."""
    rows = conn.execute(
        "SELECT node_id, title, source, min(id) FROM gst_sections"
        " WHERE doc_type IN ('instruction','circular','guideline')"
        " AND scope='global' GROUP BY source").fetchall()
    out: dict[str, str] = {}
    label_re = re.compile(
        r"(Instruction|Circular)\s+No\.?\s*[:\-]?\s*([0-9OlI][0-9A-Za-z/.\-]*)", re.I)
    for node_id, title, _source, _ in rows:
        m = label_re.search(title or "")
        if not m:
            continue
        prefix = "INS" if m.group(1).lower() == "instruction" else "CIR"
        out.setdefault(f"{prefix}:{_ocr_num(m.group(2)).rstrip('.-')}", node_id)
    return out


def build_case_map(conn: sqlite3.Connection) -> dict[str, str]:
    """{CASE:taxmann-citation → first chunk node_id} for ingested judgments."""
    rows = conn.execute(
        "SELECT notification_ref, node_id, min(id) FROM gst_sections"
        " WHERE doc_type='judgment' AND scope='global'"
        " AND notification_ref != '' GROUP BY source").fetchall()
    return {f"CASE:{ref}": node_id for ref, node_id, _ in rows if ref}


def resolve_targets(conn: sqlite3.Connection) -> dict:
    """Idempotent resolution pass: fill citation_edges.target_node_id wherever
    the normalized key maps to an ingested row. Re-runnable after every ingest
    (unconditional UPDATE → re-resolves stale targets too)."""
    ensure_schema(conn)
    statute, diag = build_statute_map(conn)
    mapping = {**statute, **build_guidance_map(conn), **build_case_map(conn)}
    resolved = 0
    for key, node_id in mapping.items():
        cur = conn.execute(
            "UPDATE citation_edges SET target_node_id=? WHERE target_key=?",
            (node_id, key))
        resolved += cur.rowcount
    total, unresolved = conn.execute(
        "SELECT COUNT(*), SUM(target_node_id IS NULL) FROM citation_edges"
    ).fetchone()
    return {"edges_total": total or 0, "edges_unresolved": unresolved or 0,
            "keys_mapped": len(mapping), "stub_only_keys": diag["stub_only"],
            "ambiguous_keys": diag["ambiguous"]}


def refresh_in_degree(conn: sqlite3.Connection) -> None:
    """judgment_meta.in_degree = how many OTHER judgments cite this one —
    the cheap PageRank proxy (idea.txt §2). Idempotent; call after resolve."""
    ensure_schema(conn)
    conn.execute(
        "UPDATE judgment_meta SET in_degree = COALESCE((  "
        " SELECT COUNT(DISTINCT e.src_node_id) FROM citation_edges e"
        " WHERE e.target_node_id = judgment_meta.node_id"
        "   AND e.edge_type = 'cites_case'"
        "   AND e.src_node_id != judgment_meta.node_id), 0)")


def judgments_citing(conn: sqlite3.Connection, target_node_ids: list[str],
                     limit: int = 6) -> list[str]:
    """T4 v2 Stage-2c reverse hop: judgment node_ids that CITE any of the given
    statute node_ids, authority-ranked (SC>HC>tribunal, landmark first, recent
    first, mention weight). Relevant precedent by exact edge join — no embedder,
    no reranker (idea.txt §4 Stage-2c)."""
    ids = [n for n in (target_node_ids or []) if n]
    if not ids:
        return []
    ph = ",".join("?" for _ in ids)
    try:
        rows = conn.execute(
            f"SELECT e.src_node_id"
            f" FROM citation_edges e"
            f" JOIN judgment_meta j ON j.node_id = e.src_node_id"
            f" WHERE e.target_node_id IN ({ph}) AND e.src_doc_type='judgment'"
            f" GROUP BY e.src_node_id"
            f" ORDER BY MIN(j.court_level) ASC, MAX(j.in_degree) DESC,"
            f"          MAX(j.decision_date) DESC, MAX(e.weight) DESC"
            f" LIMIT ?",
            (*ids, limit),
        ).fetchall()
    except Exception as exc:
        print(f"[citations] judgments_citing failed: {exc}")
        return []
    return [r[0] for r in rows]


def unresolved_report(conn: sqlite3.Connection, stats: dict | None = None) -> str:
    """Markdown corpus-gap report: which cited legal objects the corpus cannot
    ground, ranked by citation pressure (idea.txt design note — the Rule 86A
    class 'shows up automatically')."""
    rows = conn.execute(
        "SELECT target_key, edge_type, COUNT(*) n, SUM(weight) w,"
        " GROUP_CONCAT(DISTINCT src_doc_type) srcs"
        " FROM citation_edges WHERE target_node_id IS NULL"
        " GROUP BY target_key ORDER BY n DESC, w DESC").fetchall()
    lines = ["# T2 unresolved citation edges — corpus gap report", ""]
    if stats:
        lines += [
            f"- edges total: {stats['edges_total']}, unresolved: "
            f"{stats['edges_unresolved']} "
            f"({100 * stats['edges_unresolved'] / max(stats['edges_total'], 1):.0f}%)",
            f"- target keys mapped from corpus: {stats['keys_mapped']}"
            f" (ambiguous numbers resolved first-in-book: {stats['ambiguous_keys']})",
            f"- statute numbers present ONLY as stubs (<{_MIN_BODY}c): "
            f"{', '.join(sorted(stats['stub_only_keys'])) or 'none'}", "",
        ]
    lines += ["| target_key | edge_type | citing chunks | mentions | src doc types |",
              "|---|---|---|---|---|"]
    lines += [f"| {k} | {e} | {n} | {int(w)} | {s} |" for k, e, n, w, s in rows]
    lines += ["", f"Total unresolved keys: {len(rows)}"]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------- selftest

def _selftest() -> None:
    t1 = ("in violation of Section 69, read with sections 132 and 168 of the "
          "CGST Act and rule 36(4) of the CGST Rules; see Circular No. "
          "2/2022-2023 dated 11.03.2025, Notification No. 94/2020-Central Tax, "
          "Instruction No. 0l/2020-21, D.K. Basu v. State of West Bengal "
          "[1997 SCC (Cri) 92] and [2026] 186 taxmann.com 1234 (Allahabad); "
          "also sections 73 to 75 of the IGST Act and u/s 50.")
    keys = {k for _, k, _ in extract_refs(t1)}
    expect = {"CGST:S:69", "CGST:S:132", "CGST:S:168", "CGST:R:36",
              "CIR:2/2022-2023", "NTF:94/2020-CT", "INS:01/2020-21",
              "CASE:[1997] SCC (Cri) 92", "CASE:[2026] 186 taxmann.com 1234",
              "IGST:S:73", "IGST:S:74", "IGST:S:75", "CGST:S:50"}
    missing, extra = expect - keys, keys - expect
    assert not missing, f"missing: {missing} (got {keys})"
    assert not extra, f"unexpected: {extra}"
    assert _expand_nums("73 to 200") == ["73", "200"], "range cap failed"
    assert _ocr_num("0l/2020-2I") == "01/2020-21"
    print("citations selftest OK —", len(keys), "keys")


if __name__ == "__main__":
    _selftest()
