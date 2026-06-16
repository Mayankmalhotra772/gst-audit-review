"""T3: Taxmann judgment HTML → headnote/order chunks + judgment_meta fields.

Stdlib only (idea.txt §3: "strip <script>/<style> and tags, html.unescape,
whitespace-normalize") — no OCR, no pdfplumber. The «■■■» marker separates the
abstract from the masthead; the HELD paragraph ends at "[In favour of …]".

Chunking per §3:
  HEADNOTE chunk — the «GST : …» abstract + masthead + facts-HELD block: the
  densest retrieval surface (operational language, outcome, key citations).
  Primary embedded chunk; node carries judgment_meta + citation edges.
  ORDER chunks — the numbered-paragraph body packed into ~2,400c windows on
  paragraph boundaries, titled "(cont. N)" so slot composition (T1.5) lets the
  whole case compete for ONE slot.

GST-only filter: the masthead prefix before the first ':' ("GST" vs
"CST & VAT"/"ST"/"EXCISE & CUSTOMS"...) — pre-GST/legacy matters are skipped
at ingest (idea.txt §3 ONE FILTER REQUIRED).
"""
from __future__ import annotations

import html as _html
import re
from pathlib import Path

_MONTHS = {m: i for i, m in enumerate(
    ("JANUARY FEBRUARY MARCH APRIL MAY JUNE JULY AUGUST SEPTEMBER OCTOBER "
     "NOVEMBER DECEMBER").split(), start=1)}

ORDER_WINDOW = 2400          # §3: ~2,400c windows on paragraph boundaries
_HEADNOTE_CAP = 6000         # masthead+facts+HELD rarely exceed this


def html_to_text(raw: str) -> str:
    """Tag-strip + unescape + whitespace-normalize. Tags become newlines so
    block boundaries survive; runs of blank lines collapse."""
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    t = re.sub(r"(?s)<[^>]+>", "\n", t)
    t = _html.unescape(t)
    t = t.replace("\r", "")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    return t.strip()


def law_family(text: str) -> str:
    """Masthead prefix before the first ':' of the abstract — 'GST',
    'CST & VAT', 'ST', etc. Unknown shapes return ''."""
    head = text.lstrip()[:80]
    m = re.match(r"([A-Z][A-Za-z &/.\-]{0,30}?)\s*:", head)
    return (m.group(1).strip().upper() if m else "")


_CITE_RE = re.compile(
    r"\[(20\d{2}|19\d{2})\]\s*(\d+)\s*taxmann\.?\s*com\s*(\d+)\s*(?:\(([^)]+)\))?", re.I)
_COURT_RE = re.compile(
    r"(SUPREME COURT OF INDIA|SUPREME COURT"
    r"|HIGH COURT [Oo][Ff] [A-Z][A-Z &]+?(?=\n)|[A-Z][A-Z ]+ HIGH COURT"
    r"|CUSTOMS, EXCISE [^\n]*TRIBUNAL[^\n]*|CESTAT[^\n]*"
    r"|GOODS AND SERVICES? TAX APPELLATE [^\n]+"
    r"|APPELLATE AUTHORITY FOR ADVANCE RULING[^\n]*"
    r"|AUTHORITY FOR ADVANCE RULINGS?[^\n]*|NATIONAL ANTI-PROFITEERING[^\n]*"
    r"|COMPETITION COMMISSION OF INDIA)")
_PARTIES_RE = re.compile(
    r"(?m)^\s*(.{3,80}?)\s*\n+\s*v\.?s?\.?\s*\n+\s*(.{3,80}?)\s*$")
# AAR/AAAR single-party style: "Stellar Cold Chain Inc., In re"
_INRE_RE = re.compile(r"(?m)^\s*(.{3,80}?),?\s*\n?\s*In re\s*$")
_DATE_RE = re.compile(
    r"\b(JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER"
    r"|NOVEMBER|DECEMBER)\s*\n?\s*(\d{1,2})\s*,?\s*\n?\s*((?:20|19)\d{2})\b")
_FAVOUR_RE = re.compile(
    r"\[\s*(In favour of|Partly in favour of|Against)\s+(assessee|revenue|petitioner|applicant)"
    r"[^\]]{0,60}\]", re.I)
_ORDER_START_RE = re.compile(
    r"(?m)^\s*(ORDER|JUDGMENT|JUDGEMENT|RULING|COMMON ORDER)\s*$")
_PARA_RE = re.compile(r"(?m)^\s*\d{1,3}\.\s")


def court_level(court: str) -> int:
    c = (court or "").upper()
    if "SUPREME COURT" in c:
        return 0
    if "HIGH COURT" in c:
        return 1
    if "TRIBUNAL" in c or "CESTAT" in c or "APPELLATE" in c:
        return 2
    if ("ADVANCE RULING" in c or "ANTI-PROFITEERING" in c
            or "COMPETITION COMMISSION" in c):
        return 3
    return 2


def parse_case(text: str) -> dict:
    """Parse normalized judgment text → metadata + headnote/order split.

    Returns dict with: law_family, is_gst, neutral_citation, bench_state,
    court, court_level, parties_title, decision_date, outcome,
    headnote_text, order_text. Raises ValueError when the document has no
    recognizable Taxmann masthead (no citation AND no ■■■ marker)."""
    fam = law_family(text)
    head = text[:_HEADNOTE_CAP]

    cite = _CITE_RE.search(head)
    if not cite and "■■■" not in head:
        raise ValueError("no Taxmann masthead")
    neutral = (f"[{cite.group(1)}] {cite.group(2)} taxmann.com {cite.group(3)}"
               if cite else "")
    state = (cite.group(4) or "").strip() if cite else ""
    # "(AAR - MADHYA PRADESH)" / "(GSTAT - NEW DELHI)" → the state part only.
    state = re.sub(r"^(AAAR|AAR|GSTAT|NAA|CCI)\s*-\s*", "", state).strip()

    cm = _COURT_RE.search(head)
    court = " ".join(cm.group(1).split()).title() if cm else ""

    pm = _PARTIES_RE.search(head)
    parties = ""
    if pm:
        a = pm.group(1).strip(" .*†")
        b = re.sub(r"[\*†]+\s*$", "", pm.group(2)).strip(" .*")
        if a and b and not a.isdigit():
            parties = f"{a} v. {b}"
    if not parties:
        im = _INRE_RE.search(head)
        if im:
            parties = f"{im.group(1).strip(' .*†')}, In re"

    dm = _DATE_RE.search(head)
    decision_date = (f"{dm.group(3)}-{_MONTHS[dm.group(1)]:02d}-{int(dm.group(2)):02d}"
                     if dm else None)

    fm = _FAVOUR_RE.search(head)
    outcome = None
    if fm:
        who = fm.group(2).lower()
        side = "assessee" if who in ("assessee", "petitioner", "applicant") else "revenue"
        if fm.group(1).lower().startswith("partly"):
            outcome = "partial"
        elif fm.group(1).lower() == "against":
            outcome = "revenue" if side == "assessee" else "assessee"
        else:
            outcome = side

    # Headnote = start → end of the favour bracket (or counsel line / ORDER
    # heading when no bracket). Order body = from the ORDER/JUDGMENT heading.
    om = _ORDER_START_RE.search(text)
    if fm:
        hn_end = fm.end()
    elif om:
        hn_end = om.start()
    else:
        hn_end = min(len(text), 2500)
    headnote = re.sub(r"\s*\n\s*", " ", text[:hn_end]).strip()
    order_text = text[om.end():].strip() if om else text[hn_end:].strip()

    return {
        "law_family": fam, "is_gst": fam == "GST",
        "neutral_citation": neutral, "bench_state": state,
        "court": court, "court_level": court_level(court),
        "parties_title": parties, "decision_date": decision_date,
        "outcome": outcome, "headnote_text": headnote, "order_text": order_text,
    }


def case_title(meta: dict) -> str:
    """'Ashish Tyagi v. DGGI (High Court of Allahabad, 2026)' — §3 title form."""
    base = meta["parties_title"] or meta["neutral_citation"] or "GST Judgment"
    court = meta["court"]
    year = (meta["decision_date"] or "")[:4]
    inner = ", ".join(x for x in (court, year) if x)
    return f"{base} ({inner})" if inner else base


def order_windows(order_text: str, window: int = ORDER_WINDOW) -> list[str]:
    """Pack numbered paragraphs into ~window-char chunks on para boundaries."""
    if not order_text:
        return []
    starts = [m.start() for m in _PARA_RE.finditer(order_text)]
    if not starts or starts[0] > 200:
        starts = [0] + starts
    paras = [order_text[a:b].strip() for a, b in zip(starts, starts[1:] + [len(order_text)])]
    out: list[str] = []
    buf = ""
    for p in paras:
        if buf and len(buf) + len(p) > window:
            out.append(buf.strip())
            buf = p
        else:
            buf = f"{buf}\n{p}" if buf else p
    if buf.strip():
        out.append(buf.strip())
    return [w for w in out if len(w) >= 60]


def case_chunks(path: Path, generation: int = 1) -> tuple[list[dict], dict, str]:
    """Parse one HTML file → (gst_sections rows, judgment_meta row, full_text).

    Row conventions match the PDF pipeline: headnote chunk first (node `__hn`,
    clean title, summary EMPTY — its text IS the dense surface), then order
    chunks (`__ordN`, "(cont. N)" titles, summary = headnote text for
    display/FTS — never the embed text under the live no-summary recipe).
    Raises ValueError for non-GST or masthead-less files."""
    text = html_to_text(path.read_text(encoding="utf-8", errors="replace"))
    meta = parse_case(text)
    if not meta["is_gst"]:
        raise ValueError(f"law_family={meta['law_family'] or '?'} (not GST)")

    title = case_title(meta)
    stem = re.sub(r"[^a-z0-9]+", "_", path.stem.lower())[:40]
    hn_node = f"case_{stem}__g{generation}__hn"

    rows = [{
        "node_id": hn_node, "title": title, "parent_node_id": None,
        "level": "document", "page_num": 1, "text": meta["headnote_text"],
        "source": path.name, "summary": "",
    }]
    for i, win in enumerate(order_windows(meta["order_text"]), 1):
        rows.append({
            "node_id": f"case_{stem}__g{generation}__ord{i}",
            "title": f"{title} (cont. {i})", "parent_node_id": hn_node,
            "level": "document", "page_num": 1, "text": win,
            "source": path.name, "summary": meta["headnote_text"][:1200],
        })

    jmeta = {
        "node_id": hn_node,
        "neutral_citation": meta["neutral_citation"]
        + (f" ({meta['bench_state']})" if meta["bench_state"] else ""),
        "court": meta["court"], "court_level": meta["court_level"],
        "bench_state": meta["bench_state"], "decision_date": meta["decision_date"],
        "outcome": meta["outcome"],
    }
    return rows, jmeta, text
