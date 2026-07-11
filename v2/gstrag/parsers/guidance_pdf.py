"""Guidance-PDF parser (CBIC circulars/instructions/guidelines/notifications
from dataset/) — V2.

V1 lessons kept: guidance is NEVER heading-segmented (it quotes the provisions
it interprets — heading-splitting manufactures fake statute rows); document
identity label preferred over filename; conservative filename-date parsing.
V2 adds page spans per chunk.
"""
from __future__ import annotations

import re
from pathlib import Path

from .common import Chunk, chunk_unstructured, extract_pdf_text, node_slug


def _doc_label(full_text: str, source: str) -> tuple[str, str]:
    """→ (label, kind). Prefers 'Instruction No. X' / Subject: over filename."""
    head = full_text[:1500]
    m = re.search(
        r"(Instruction|Circular|Guidelines?|Notification|Order|Letter)\s+No\.?\s*"
        r"[:\-]?\s*([0-9][0-9A-Za-z/.\-]*(?:\s*-\s*GST)?)", head, re.I)
    if m:
        kind = m.group(1).lower().rstrip("s")
        kind = {"guideline": "guideline", "order": "instruction",
                "letter": "letter"}.get(kind, kind)
        return f"{m.group(1).title()} No. {m.group(2).strip()}", kind
    m = re.search(r"(?im)^\s*Subject\s*[:\-]\s*(.{6,90})", head)
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip(" .-–—"), _kind_from_name(source)
    stem = re.sub(r"\.pdf$", "", source, flags=re.I)
    return re.sub(r"[_\-]+", " ", stem).strip(), _kind_from_name(source)


def _kind_from_name(name: str) -> str:
    n = name.lower()
    if "circular" in n:
        return "circular"
    if "guideline" in n:
        return "guideline"
    if "notification" in n:
        return "notification"
    if "letter" in n:
        return "letter"
    return "instruction"


def parse_date_from_name(filename: str) -> str | None:
    """Conservative — a wrong date corrupts as-of filtering (V1-proven rules)."""
    m = re.search(r"dated[-_]?(\d{2})(\d{2})(20\d{2})", filename, re.I)
    if m:
        d, mo, y = m.groups()
        if 1 <= int(mo) <= 12 and 1 <= int(d) <= 31:
            return f"{y}-{mo}-{d}"
    m = re.search(r"\b(20\d{2})[-_](\d{2})\b", filename)
    if m and int(m.group(2)) == (int(m.group(1)) + 1) % 100:
        return f"{m.group(1)}-04-01"
    m = re.search(r"\b(\d{2})[-_](\d{2})\b", filename)
    if m and int(m.group(2)) == int(m.group(1)) + 1 and 17 <= int(m.group(1)) <= 26:
        return f"20{m.group(1)}-04-01"
    for y in re.findall(r"\b(20\d{2})\b", filename):
        if 2017 <= int(y) <= 2026:
            return f"{y}-01-01"
    return None


def parse_guidance_pdf(path: Path) -> tuple[list[Chunk], dict, str, int]:
    """→ (chunks, meta, full_text, n_pages)."""
    full_text, page_map, n_pages = extract_pdf_text(path)
    label, kind = _doc_label(full_text, path.name)
    m = re.search(r"\bDATED\s+(\d{1,2})-(\d{1,2})-(20\d{2})", full_text[:1500], re.I)
    eff = (f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m
           else parse_date_from_name(path.name))

    base = node_slug(path.stem, 40)
    chunks = chunk_unstructured(full_text, base, label, page_map)
    if not chunks and full_text.strip():
        chunks = [Chunk(node_id=f"{base}__c1", title=label, text=full_text[:8000],
                        page_start=1, page_end=min(n_pages, 1) or 1)]

    # 2026-07-10 metadata schema (shared masthead classifier with the HTML
    # guidance parser; falls back to the label/filename kind).
    from .taxmann_html import classify_instrument
    itype, number, notif_sub = classify_instrument(full_text[:1500])
    if not itype:
        itype = {"instruction": "instruction", "circular": "circular",
                 "guideline": "guideline", "notification": "notification",
                 "letter": "letter"}.get(kind, "")
        nm = re.search(r"No\.?\s*[:\-]?\s*([0-9][0-9A-Za-z/.\-]*)", label)
        number = nm.group(1).strip() if nm else ""
    chunk_meta = {"instrument_type": itype, "instrument_no": number,
                  "notif_subtype": notif_sub, "issued_date": eff or "",
                  "year": int(eff[:4]) if eff else 0}
    for c in chunks:
        c.meta.update(chunk_meta)

    meta = {"doc_type": kind, "label": label, "effective_from": eff, **chunk_meta}
    return chunks, meta, full_text, n_pages
