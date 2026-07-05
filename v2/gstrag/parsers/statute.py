"""Statute parser (bare-law Acts/Rules/Schedules PDF) — V2.

Design carried from V1 (eval-proven):
- narrow heading regex (real "Section N"/"Rule N"/"Chapter"/"Schedule" only;
  the bare-number branch mis-captured footnotes and is deliberately absent);
- whole-provision anchoring: one chunk per Section/Rule, never split;
- <40%-capture fallback to unstructured chunking (false-heading guard).

V2 additions: char offsets + page spans per provision for the reference viewer.
"""
from __future__ import annotations

import re
from pathlib import Path

from .common import Chunk, PageMap, chunk_unstructured, extract_pdf_text, node_slug

HEADING_RE = re.compile(
    # Strictly match real headings ("Rule 48." / "Section 9." / "Rule 36 - Manner of…").
    # Require heading number to be followed by a period, dash, colon, or Title-case word.
    # Rejects footnote text like "Rule 48, we are not required to..." or "48, we are...".
    r"(?m)^\s*[*•]?\s*((?:Section|SECTION|Rule|RULE)\s+\d+[A-Z]?(?:\s*[.\-—:]|\s+[A-Z])"
    r"|(?:Chapter|CHAPTER|Schedule|SCHEDULE)\s+(?:[IVXLCDM]+|\d+)\b(?!,)(?!\s+[a-z])[^\n]{0,80})"
)



def _level(title: str) -> str:
    t = title.strip().lower()
    if t.startswith("chapter"):
        return "chapter"
    if t.startswith("schedule"):
        return "schedule"
    if t.startswith("rule"):
        return "rule"
    return "section"


def parse_statute_pdf(path: Path) -> tuple[list[Chunk], str, int]:
    """→ (chunks, full_text, n_pages). Chunks carry page spans."""
    full_text, page_map, n_pages = extract_pdf_text(path)
    matches = list(HEADING_RE.finditer(full_text))
    chunks: list[Chunk] = []
    current_chapter: str | None = None

    for i, m in enumerate(matches):
        title = re.sub(r"[\s.\-—]+$", "", m.group(1).strip()).strip()
        if not re.match(r"(?i)^(section|rule|chapter|schedule)\b", title):
            title = re.sub(r"\s+\d{1,4}$", "", title).strip()   # page-number bleed
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(full_text)
        body = full_text[start:end].strip()
        if len(body) < 60:
            continue
        ps, pe = page_map.span(start, end)

        # Table of Contents Guard: pages <= 15 of Bare Law PDF contain TOC page index, not section text.
        if pe <= 15 and "bare-law" in path.name.lower():
            continue

        level = _level(title)
        nid = node_slug(title)
        if level == "chapter":
            current_chapter = nid
        chunks.append(Chunk(
            node_id=nid, title=title, text=body, level=level,
            parent_node_id=current_chapter if level != "chapter" else None,
            seq=len(chunks), char_start=start, char_end=end,
            page_start=ps, page_end=pe))


    # False-heading guard: <40% coverage → unstructured fallback.
    captured = sum(len(c.text) for c in chunks)
    if not chunks or captured < 0.4 * max(len(full_text), 1):
        chunks = chunk_unstructured(full_text, node_slug(path.stem), path.stem, page_map)

    return chunks, full_text, n_pages
