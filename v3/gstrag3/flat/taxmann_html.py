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


def court_level_tag(court: str, cite_place: str) -> str:
    """String court-level tag for the metadata schema (2026-07-10 survey:
    SC 685 · HC 12,106 · GSTAT 65 · CESTAT 1,059 · AAAR 573 · AAR 2,855 ·
    NAA 312). Uses the citation parenthetical first ('AAR - GUJARAT',
    'New Delhi - CESTAT', 'NAA', 'SC'), then the court name."""
    p = (cite_place or "").upper()
    c = (court or "").upper()
    if p == "SC" or "SUPREME COURT" in c:
        return "SC"
    if "AAAR" in p or "APPELLATE AUTHORITY FOR ADVANCE" in c:
        return "AAAR"
    if "AAR" in p or "AUTHORITY FOR ADVANCE" in c:
        return "AAR"
    if "CESTAT" in p or "CESTAT" in c or "CUSTOMS, EXCISE" in c:
        return "CESTAT"
    if "GSTAT" in p or "TAX APPELLATE" in c:
        return "GSTAT"
    if p in ("NAA", "NAPA") or "ANTI-PROFITEERING" in c or "COMPETITION COMMISSION" in c:
        return "NAA"
    return "HC"


def tax_family_tag(fam: str) -> str:
    """gst | gst_composite | legacy (2026-07-10 decision: legacy cases are
    INGESTED but default-excluded at retrieval, not dropped)."""
    f = (fam or "").upper()
    if not _GST_FAM_RE.search(f):
        return "legacy"
    return "gst" if f in ("GST", "CGST") else "gst_composite"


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


def parse_judgment_file(path: Path, allow_non_gst: bool = False
                        ) -> tuple[list[Chunk], dict, str]:
    """→ (chunks, judgment_meta, full_text). ValueError for masthead-less, and
    for non-GST families unless allow_non_gst (2026-07-10: legacy excise/VAT/ST
    precedent is ingested with tax_family='legacy', default-excluded at
    retrieval instead of dropped)."""
    text = html_to_text(path.read_text(encoding="utf-8", errors="replace"))
    meta = parse_judgment(text)
    if not meta["is_gst"] and not allow_non_gst:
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

    # 2026-07-10 metadata schema: stamped on every chunk of the case.
    cite_place = ""
    cm = _CITE_RE.search(text[:_HEADNOTE_CAP])
    if cm:
        cite_place = (cm.group(4) or "").strip()
    year = int(meta["neutral_citation"][1:5]) if meta["neutral_citation"] else 0
    chunk_meta = {
        "court_level": court_level_tag(meta["court"], cite_place),
        "court_place": cite_place or meta["bench_state"],
        "tax_family": tax_family_tag(meta["law_family"]),
        "year": year,
    }
    for c in chunks:
        c.meta.update(chunk_meta)

    jmeta = {
        "node_id": hn_node,
        "neutral_citation": meta["neutral_citation"]
        + (f" ({meta['bench_state']})" if meta["bench_state"] else ""),
        "court": meta["court"], "court_level": meta["court_level"],
        "bench_state": meta["bench_state"], "decision_date": meta["decision_date"],
        "outcome": meta["outcome"], **chunk_meta,
    }
    return chunks, jmeta, text


# ------------------------------------------------------------------ guidance

_G_INSTR_RE = re.compile(
    r"\b(NOTIFICATION|CIRCULAR|INSTRUCTION|ORDER|LETTER|FAQ|PRESS RELEASE|"
    r"OFFICE MEMORANDUM|GUIDELINES?|ADVISORY|TRADE NOTICE|CORRIGENDUM|"
    r"CLARIFICATION)\b(?:\s+NO\.?\s*[:\-]?\s*([0-9][0-9A-Za-z/.\-]*))?", re.I)
_G_DATED_RE = re.compile(r"\bDATED\s+(\d{1,2})-(\d{1,2})-(20\d{2}|19\d{2})", re.I)

# doc_type mapping (press_release now FIRST-CLASS: survey found 530 of them —
# 29% of the guidance corpus — and the 2026-07-10 decision demotes them to
# authority tier 3 + cap rather than disguising them as letters).
_G_KIND_MAP = {
    "notification": "notification", "circular": "circular",
    "instruction": "instruction", "order": "instruction",
    "letter": "letter", "faq": "faq", "press release": "press_release",
    "office memorandum": "instruction", "guidelines": "guideline",
    "guideline": "guideline", "advisory": "letter",
    "trade notice": "circular", "corrigendum": "circular",
    "clarification": "circular",
}

# instrument_type: survey taxonomy, finer than doc_type.
_G_INSTR_TYPE = {
    "notification": "notification", "circular": "circular",
    "instruction": "instruction", "order": "order", "letter": "letter",
    "faq": "faq", "press release": "press_release",
    "office memorandum": "office_memorandum", "guidelines": "guideline",
    "guideline": "guideline", "advisory": "advisory",
    "trade notice": "trade_notice", "corrigendum": "corrigendum",
    "clarification": "clarification",
}

# Notification subtype ('Notification No. 13/2020 – Central Tax' vs
# '… Central Tax (Rate)' …). Survey: Central Tax 578 + 16 'CT', CT-Rate
# 258 + 2 'CT (R)'; IGST/UTGST/cess rare but real.
_G_NOTIF_SUB_RE = re.compile(
    r"(CENTRAL TAX \(RATE\)|CENTRAL TAX|CT \(R\)|CT\b"
    r"|INTEGRATED TAX \(RATE\)|INTEGRATED TAX"
    r"|UNION TERRITORY TAX \(RATE\)|UNION TERRITORY TAX"
    r"|COMPENSATION CESS \(RATE\)|COMPENSATION CESS)", re.I)
_G_NOTIF_SUB_MAP = {
    "central tax": "central_tax", "ct": "central_tax",
    "central tax (rate)": "central_tax_rate", "ct (r)": "central_tax_rate",
    "integrated tax": "integrated_tax",
    "integrated tax (rate)": "integrated_tax_rate",
    "union territory tax": "ut_tax",
    "union territory tax (rate)": "ut_tax_rate",
    "compensation cess": "comp_cess",
    "compensation cess (rate)": "comp_cess_rate",
}


def classify_instrument(head: str) -> tuple[str, str, str]:
    """→ (instrument_type, instrument_no, notif_subtype). Survey-proven
    heuristic: the declaration is the LAST type token before 'DATED …'
    (subject lines mention types too — 'CORRIGENDUM TO CIRCULAR NO…' — the
    one adjacent to the date is the instrument itself).

    2026-07-12: the doc's OWN header is the instrument token whose tail
    carries the file-number bracket '[F.NO…]' — subject-line references to
    OTHER instruments never do. First-date anchoring mislabeled amending
    notifications with the parent's number; last-date anchoring mislabeled
    consolidated originals with their last amender. F.NO-anchoring is layout-
    independent; date-anchoring stays as fallback for docs with no F.NO."""
    m = None
    cands_all = list(_G_INSTR_RE.finditer(head))
    for i, cand in enumerate(cands_all):
        nxt = cands_all[i + 1].start() if i + 1 < len(cands_all) else len(head)
        tail = head[cand.end():min(cand.end() + 90, nxt)]  # never peek past
        if re.search(r"\[\s*F\.?\s*NO", tail, re.I):       # the NEXT token
            m = cand
            break
    if m is None:
        md = _G_DATED_RE.search(head)
        if md:
            win = head[max(0, md.start() - 220):md.start()]
            cands = list(_G_INSTR_RE.finditer(win))
            m = cands[-1] if cands else None
    if m is None:
        m = _G_INSTR_RE.search(head)
    if m is None:
        return "", "", ""
    # own issued date = first DATED after the own-header token (2026-07-12)
    dm = _G_DATED_RE.search(head, m.end())
    classify_instrument._last_date = (
        f"{dm.group(3)}-{int(dm.group(2)):02d}-{int(dm.group(1)):02d}"
        if dm else "")
    itype = _G_INSTR_TYPE.get(m.group(1).lower(), "")
    number = (m.group(2) or "").strip().rstrip(".,-")
    sub = ""
    if itype == "notification":
        # Subtype window starts at the NUMBER (not after it): the number
        # charclass keeps letters for '-GST' suffixes, so it swallows
        # '13/2020-CENTRAL' — searching after m.end() missed most subtypes.
        win = head[m.start():m.start() + 160]
        sm = _G_NOTIF_SUB_RE.search(win)
        if sm:
            sub = _G_NOTIF_SUB_MAP.get(" ".join(sm.group(1).lower().split()), "")
            # Trim the swallowed subtype fragment off the number
            # ('13/2020-CENTRAL' → '13/2020').
            number = re.split(
                r"(?i)[-–]\s*(?:CENTRAL|INTEGRATED|UNION|COMPENSATION|CT)\b",
                number)[0].rstrip("-–.,")
    return itype, number, sub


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

    # 2026-07-10: date-adjacent classification (survey heuristic — only 19 of
    # 1,822 files remain unclassifiable, LLM-fallback candidates).
    itype, number, notif_sub = classify_instrument(head)
    _REV_KIND = {"order": "instruction", "office_memorandum": "instruction",
                 "advisory": "letter", "trade_notice": "circular",
                 "corrigendum": "circular", "clarification": "circular"}
    kind = _REV_KIND.get(itype, itype) or "instruction"

    # own date computed by classify_instrument (first DATED after the
    # F.NO-anchored own header); fall back to first date in head.
    own = getattr(classify_instrument, "_last_date", "")
    dm = None if own else _G_DATED_RE.search(head)
    eff = own or (f"{dm.group(3)}-{int(dm.group(2)):02d}-{int(dm.group(1)):02d}"
                  if dm else None)

    disp = (itype or kind).replace("_", " ").title()
    label = (f"{disp} No. {number}" if number
             else f"{disp}: {subject[:80]}")

    base = node_slug(f"g_{path.stem}", 40)
    chunks = chunk_unstructured(text, base, label, page_map=None)
    if not chunks:
        chunks = [Chunk(node_id=f"{base}__c1", title=label, text=text[:8000])]
    # Subject line prefixes chunk 1's text so section references in the
    # masthead are retrievable even when the body paraphrases.
    if chunks and subject and subject not in chunks[0].text[:300]:
        chunks[0].text = f"{subject}\n\n{chunks[0].text}"

    chunk_meta = {"instrument_type": itype, "instrument_no": number,
                  "notif_subtype": notif_sub, "issued_date": eff or "",
                  "year": int(eff[:4]) if eff else 0}
    for c in chunks:
        c.meta.update(chunk_meta)

    meta = {"doc_type": kind, "label": label, "effective_from": eff,
            "subject": subject, "number": number, **chunk_meta}
    return chunks, meta, text
