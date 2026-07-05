"""Taxmann HTML parsers — V2.

Two families share the same export format (masthead → ■■■ marker → body):

1. JUDGMENTS (cases/*.html): headnote + order windows, judgment_meta,
   GST-only law-family filter. Carried from V1 (eval-proven) with offset
   tracking added.
2. GUIDANCE (circulars/*.html): notifications / circulars / instructions /
   letters / FAQs — NEW in V2 (V1 never ingested this 1,806-file corpus).
   Masthead shape:
       <SUBJECT LINE: "SECTION 78 OF THE CGST ACT ... - GUIDELINES FOR ...">
       <INSTRUMENT: "NOTIFICATION NO. 17/2023-CENTRAL TAX [F.NO...]" |
                    "CIRCULAR NO. 224/18/2024-GST" | "LETTER [F.NO...]" | "FAQ">
       DATED d-m-yyyy

HTML is parsed directly — never converted to PDF for ingestion (PDF conversion
is display-only, in reference.py).
"""
from __future__ import annotations

import html as _html
import re
from pathlib import Path

from .common import Chunk, chunk_unstructured, node_slug

_MONTHS = {m: i for i, m in enumerate(
    ("JANUARY FEBRUARY MARCH APRIL MAY JUNE JULY AUGUST SEPTEMBER OCTOBER "
     "NOVEMBER DECEMBER").split(), start=1)}

ORDER_WINDOW = 2400
_HEADNOTE_CAP = 6000


def html_to_text(raw: str) -> str:
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    t = re.sub(r"(?s)<[^>]+>", "\n", t)
    t = _html.unescape(t)
    t = t.replace("\r", "")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    return t.strip()


# ------------------------------------------------------------------ judgments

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
_PARTIES_RE = re.compile(r"(?m)^\s*(.{3,80}?)\s*\n+\s*v\.?s?\.?\s*\n+\s*(.{3,80}?)\s*$")
_INRE_RE = re.compile(r"(?m)^\s*(.{3,80}?),?\s*\n?\s*In re\s*$")
_DATE_RE = re.compile(
    r"\b(JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER"
    r"|NOVEMBER|DECEMBER)\s*\n?\s*(\d{1,2})\s*,?\s*\n?\s*((?:20|19)\d{2})\b")
_FAVOUR_RE = re.compile(
    r"\[\s*(In favour of|Partly in favour of|Against)\s+"
    r"(assessee|revenue|petitioner|applicant)[^\]]{0,60}\]", re.I)
_ORDER_START_RE = re.compile(r"(?m)^\s*(ORDER|JUDGMENT|JUDGEMENT|RULING|COMMON ORDER)\s*$")
_PARA_RE = re.compile(r"(?m)^\s*\d{1,3}\.\s")


def law_family(text: str) -> str:
    head = text.lstrip()[:80]
    m = re.match(r"([A-Z][A-Za-z &/.\-]{0,30}?)\s*:", head)
    return (m.group(1).strip().upper() if m else "")


_GST_FAM_RE = re.compile(r"\b(?:C|S|I|UT)?GST\b")


def is_gst_family(fam: str) -> bool:
    """V2 fix: V1's `fam == "GST"` dropped ~8%% of genuine GST cases whose
    masthead reads "CGST", "CGST/UPGST", "GST/SERVICE TAX",
    "CGST/GUJARAT GST ACT", etc. Accept any family that names a GST act;
    legacy-only mastheads (CST & VAT / EXCISE / ST) stay excluded."""
    return bool(_GST_FAM_RE.search(fam or ""))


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


def parse_judgment(text: str) -> dict:
    """Raises ValueError when there is no Taxmann masthead."""
    fam = law_family(text)
    head = text[:_HEADNOTE_CAP]

    cite = _CITE_RE.search(head)
    if not cite and "■■■" not in head:
        raise ValueError("no Taxmann masthead")
    neutral = (f"[{cite.group(1)}] {cite.group(2)} taxmann.com {cite.group(3)}"
               if cite else "")
    state = (cite.group(4) or "").strip() if cite else ""
    state = re.sub(r"^(AAAR|AAR|GSTAT|NAA|CCI)\s*-\s*", "", state).strip()

    cm = _COURT_RE.search(head)
    court = " ".join(cm.group(1).split()).title() if cm else ""

    parties = ""
    pm = _PARTIES_RE.search(head)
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

    om = _ORDER_START_RE.search(text)
    hn_end = fm.end() if fm else (om.start() if om else min(len(text), 2500))
    headnote = re.sub(r"\s*\n\s*", " ", text[:hn_end]).strip()
    order_text = text[om.end():].strip() if om else text[hn_end:].strip()

    return {"law_family": fam, "is_gst": is_gst_family(fam),
            "neutral_citation": neutral, "bench_state": state,
            "court": court, "court_level": court_level(court),
            "parties_title": parties, "decision_date": decision_date,
            "outcome": outcome, "headnote_text": headnote, "order_text": order_text}


def _case_title(meta: dict) -> str:
    base = meta["parties_title"] or meta["neutral_citation"] or "GST Judgment"
    inner = ", ".join(x for x in (meta["court"], (meta["decision_date"] or "")[:4]) if x)
    return f"{base} ({inner})" if inner else base


def _order_windows(order_text: str, window: int = ORDER_WINDOW) -> list[str]:
    if not order_text:
        return []
    starts = [m.start() for m in _PARA_RE.finditer(order_text)]
    if not starts or starts[0] > 200:
        starts = [0] + starts
    paras = [order_text[a:b].strip() for a, b in zip(starts, starts[1:] + [len(order_text)])]
    out, buf = [], ""
    for p in paras:
        if buf and len(buf) + len(p) > window:
            out.append(buf.strip())
            buf = p
        else:
            buf = f"{buf}\n{p}" if buf else p
    if buf.strip():
        out.append(buf.strip())
    return [w for w in out if len(w) >= 60]


def parse_judgment_file(path: Path) -> tuple[list[Chunk], dict, str]:
    """→ (chunks, judgment_meta, full_text). ValueError for non-GST/masthead-less."""
    text = html_to_text(path.read_text(encoding="utf-8", errors="replace"))
    meta = parse_judgment(text)
    if not meta["is_gst"]:
        raise ValueError(f"law_family={meta['law_family'] or '?'} (not GST)")

    title = _case_title(meta)
    stem = node_slug(path.stem, 40)
    hn_node = f"case_{stem}__hn"

    chunks = [Chunk(node_id=hn_node, title=title, text=meta["headnote_text"],
                    level="document", seq=0,
                    char_start=0, char_end=len(meta["headnote_text"]))]
    for i, win in enumerate(_order_windows(meta["order_text"]), 1):
        chunks.append(Chunk(
            node_id=f"case_{stem}__ord{i}", title=f"{title} (cont. {i})",
            text=win, level="document", parent_node_id=hn_node, seq=i))

    jmeta = {
        "node_id": hn_node,
        "neutral_citation": meta["neutral_citation"]
        + (f" ({meta['bench_state']})" if meta["bench_state"] else ""),
        "court": meta["court"], "court_level": meta["court_level"],
        "bench_state": meta["bench_state"], "decision_date": meta["decision_date"],
        "outcome": meta["outcome"],
    }
    return chunks, jmeta, text


# ------------------------------------------------------------------ guidance

_G_INSTR_RE = re.compile(
    r"\b(NOTIFICATION|CIRCULAR|INSTRUCTION|ORDER|LETTER|FAQ|PRESS RELEASE|"
    r"OFFICE MEMORANDUM|GUIDELINES?)\b(?:\s+NO\.?\s*[:\-]?\s*([0-9][0-9A-Za-z/.\-]*))?", re.I)
_G_DATED_RE = re.compile(r"\bDATED\s+(\d{1,2})-(\d{1,2})-(20\d{2}|19\d{2})", re.I)

_G_KIND_MAP = {
    "notification": "notification", "circular": "circular",
    "instruction": "instruction", "order": "instruction",
    "letter": "letter", "faq": "faq", "press release": "letter",
    "office memorandum": "instruction", "guidelines": "guideline",
    "guideline": "guideline",
}


def parse_guidance_html(path: Path) -> tuple[list[Chunk], dict, str]:
    """Taxmann guidance HTML → chunks + {doc_type, label, date, subject}.

    Masthead lines: SUBJECT (all-caps, names governing sections) then the
    instrument line, then "DATED d-m-yyyy". Body follows. The subject line is
    kept as chunk-1 lead text — it is the densest retrieval surface (names the
    governing provisions explicitly).
    """
    text = html_to_text(path.read_text(encoding="utf-8", errors="replace"))
    if len(text) < 80:
        raise ValueError("empty guidance document")
    head = text[:1200]
    lines = [ln.strip() for ln in head.split("\n") if ln.strip()]
    subject = lines[0][:300] if lines else path.stem

    kind, number = "instruction", ""
    for ln in lines[:6]:
        m = _G_INSTR_RE.search(ln)
        if m:
            kind = _G_KIND_MAP.get(m.group(1).lower(), "instruction")
            number = (m.group(2) or "").strip()
            break

    dm = _G_DATED_RE.search(head)
    eff = (f"{dm.group(3)}-{int(dm.group(2)):02d}-{int(dm.group(1)):02d}"
           if dm else None)

    label = (f"{kind.title()} No. {number}" if number
             else f"{kind.title()}: {subject[:80]}")

    base = node_slug(f"g_{path.stem}", 40)
    chunks = chunk_unstructured(text, base, label, page_map=None)
    if not chunks:
        chunks = [Chunk(node_id=f"{base}__c1", title=label, text=text[:8000])]
    # Subject line prefixes chunk 1's text so section references in the
    # masthead are retrievable even when the body paraphrases.
    if chunks and subject and subject not in chunks[0].text[:300]:
        chunks[0].text = f"{subject}\n\n{chunks[0].text}"

    meta = {"doc_type": kind, "label": label, "effective_from": eff,
            "subject": subject, "number": number}
    return chunks, meta, text
