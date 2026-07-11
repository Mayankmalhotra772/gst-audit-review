"""Statute parser (bare-law Acts/Rules/Schedules PDF) — V2.

Design carried from V1 (eval-proven):
- narrow heading regex (real "Section N"/"Rule N"/"Chapter"/"Schedule" only;
  the bare-number branch mis-captured footnotes and is deliberately absent);
- whole-provision anchoring: one chunk per Section/Rule, never split;
- <40%-capture fallback to unstructured chunking (false-heading guard).

V2 additions: char offsets + page spans per provision for the reference viewer.

2026-07-10 ACT-SEGMENT SPLIT (corpus-survey fix):
The bare-law book contains SIX act families (CGST Act, CGST Rules, IGST Act,
IGST Rules, UTGST Act, Compensation Act). The old single-pass heading scan
(a) missed ■-bulleted headings (bullet class had only [*•]) so later acts'
provisions were swallowed into the previous chunk (the multi-act "Section 22"
mega-chunk bug), and (b) gave every act's Section N the same node slug, so
pin maps resolved "Section 22" to an arbitrary act.
Now: the book is split by ALL-CAPS act dividers FIRST, headings are matched
per segment, and every chunk carries act / provision_type / provision_num /
edition metadata (act-qualified node ids: cgst_act__section_17).
"""
from __future__ import annotations

import re
from pathlib import Path

from .common import Chunk, PageMap, chunk_unstructured, extract_pdf_text, node_slug

HEADING_RE = re.compile(
    # Strictly match real headings ("Rule 48." / "Section 9." / "Rule 36 - Manner of…").
    # Require heading number to be followed by a period, dash, colon, or Title-case word.
    # Rejects footnote text like "Rule 48, we are not required to..." or "48, we are...".
    # 2026-07-10: bullet class widened — the bare-law book prefixes headings
    # with ■ (and friends); the old [*•] class silently swallowed them.
    # 2026-07-10 SUBSTITUTED-PROVISION FIX: amended provisions are printed as
    # '12[Section 38. …' / '1[Rule 138. …' (footnote-marker + bracket). The
    # old regex missed ALL of them — s.20/38/44/51, r.59-61, r.138 (e-way
    # bill) were absent from the corpus. Optional \d{1,3}\[ prefix captures
    # them; the PRIOR text inside footnotes ('“Section 38. …') stays
    # uncaptured (quote char not in the prefix class) — historical versions
    # belong to the amendment-timeline stage, not the current corpus.
    # \d{1,3}\[? — bracket optional: s.51 prints as '15Section 51.' (marker
    # glued, no bracket).
    r"(?m)^\s*[*•■□▪◆●♦]?\s*(?:\d{1,3}\[?)?((?:Section|SECTION|Rule|RULE)\s+\d+[A-Z]?(?:\s*[.\-—:]|\s+[A-Z])"
    r"|(?:Chapter|CHAPTER|Schedule|SCHEDULE)\s+(?:[IVXLCDM]+|\d+)\b(?!,)(?!\s+[a-z])[^\n]{0,80})"
)

# ---- act-family dividers (survey 2026-07-10: exactly these six, ALL CAPS in
# the body; TOC repeats them with a trailing page range, running page headers
# repeat them in Title Case — both rejected below). \s+ spans line wraps
# ("THE CENTRAL GOODS AND\nSERVICES TAX RULES, 2017").
_ACT_DIVIDERS: list[tuple[str, re.Pattern]] = [
    ("cgst_act", re.compile(
        r"THE\s+CENTRAL\s+GOODS\s+AND\s+SERVICES\s+TAX\s+ACT,?\s*2017")),
    ("cgst_rules", re.compile(
        r"THE\s+CENTRAL\s+GOODS\s+AND\s+SERVICES\s+TAX\s+RULES,?\s*2017")),
    ("igst_act", re.compile(
        r"THE\s+INTEGRATED\s+GOODS\s+AND\s+SERVICES\s+TAX\s+ACT,?\s*2017")),
    ("igst_rules", re.compile(
        r"THE\s+INTEGRATED\s+GOODS\s+AND\s+SERVICES\s+TAX\s+RULES,?\s*2017")),
    ("utgst_act", re.compile(
        r"THE\s+UNION\s+TERRITORY\s+GOODS\s+AND\s+SERVICES\s+TAX\s+ACT,?\s*2017")),
    ("compensation_act", re.compile(
        r"THE\s+GOODS\s+AND\s+SERVICES\s+TAX\s+\(COMPENSATION\s+TO\s+STATES\)\s*ACT,?\s*2017")),
    # 101st Constitution Amendment Act, printed at the book's end. Without its
    # own segment its "Section 9. Insertion of new article 269A" chunks were
    # tagged compensation_act — the very impostor family that once hijacked
    # 'WHAT IS SECTION 17?' (see retriever PIN-FIRST SEEDING note).
    ("constitution_amendment", re.compile(
        r"THE\s+CONSTITUTION\s+\(ONE\s+HUNDRED\s+AND\s+FIRST\s+AMENDMENT\)")),
]

# TOC entries carry a trailing page range somewhere on the SAME line
# ("… ACT, 2017   1–158", "… (ONE HUNDRED AND FIRST AMENDMENT) ACT, 2016 399-403");
# body dividers end their line clean. Reject on any page range before EOL.
_PAGE_RANGE_RE = re.compile(r"\d+\s*[–—-]\s*\d+")

# Single-act statute PDFs (e.g. the 2022-edition "download (1).pdf" exports)
# declare themselves on page 1 in Title Case.
_SINGLE_ACT_HINTS: list[tuple[str, re.Pattern]] = [
    ("cgst_rules", re.compile(r"(?i)central\s+goods\s+and\s+services\s+tax\s+rules")),
    ("cgst_act", re.compile(r"(?i)central\s+goods\s+and\s+services\s+tax\s+act")),
    ("igst_rules", re.compile(r"(?i)integrated\s+goods\s+and\s+services\s+tax\s+rules")),
    ("igst_act", re.compile(r"(?i)integrated\s+goods\s+and\s+services\s+tax\s+act")),
    ("utgst_act", re.compile(r"(?i)union\s+territory\s+goods\s+and\s+services\s+tax\s+act")),
    ("compensation_act", re.compile(r"(?i)\(compensation\s+to\s+states\)\s*act")),
]

# Footnotes quote the PRE-amendment text after 'read as:'. Usually the quoted
# provision starts with '“'/'"' (never matched), but some prints omit the
# quote ('it was read as: ¶ Section 42. Matching, …') — those matched as
# headings and created historical-text dupes. Reject any heading whose
# preceding context ends with a 'read as:' intro.
_READ_AS_RE = re.compile(r'read\s+as\s*:?\s*[-–—]?\s*["“\[]?\s*$', re.I)

_PROV_NUM_RE = re.compile(r"(?i)^(?:section|rule)\s+(\d+[A-Z]?)")
_SCHED_NUM_RE = re.compile(r"(?i)^schedule\s+([IVXLCDM]+|\d+)")
_EDITION_NAME_RE = re.compile(r"(\d{2})-(\d{2})-(\d{4})")          # Bare-Law-11-04-2025
_EDITION_UPDATED_RE = re.compile(
    r"(?i)last\s+updated:?\s*(\d{1,2})-([A-Za-z]+)-(\d{4})")       # "Last Updated: 28-September-2022"


def _level(title: str) -> str:
    t = title.strip().lower()
    if t.startswith("chapter"):
        return "chapter"
    if t.startswith("schedule"):
        return "schedule"
    if t.startswith("rule"):
        return "rule"
    return "section"


def _provision_num(title: str, level: str) -> str:
    m = _SCHED_NUM_RE.match(title.strip()) if level == "schedule" else \
        _PROV_NUM_RE.match(title.strip())
    return m.group(1).upper() if m else ""


def detect_edition(path: Path, full_text: str) -> str:
    """Edition tag: date in the filename (Bare-Law-11-04-2025 → 2025-04-11),
    else a 'Last Updated: …' line in the first pages, else ''."""
    m = _EDITION_NAME_RE.search(path.name)
    if m:
        d, mo, y = m.groups()
        return f"{y}-{mo}-{d}"
    m = _EDITION_UPDATED_RE.search(full_text[:3000])
    if m:
        return m.group(3)
    return ""


def _find_act_segments(full_text: str) -> list[tuple[int, str]]:
    """[(char_offset, act)] of body act dividers, sorted. TOC entries
    (trailing page range) rejected; running Title-Case page headers never
    match (patterns are CAPS-literal). First body occurrence per act wins."""
    found: dict[str, int] = {}
    for act, pat in _ACT_DIVIDERS:
        for m in pat.finditer(full_text):
            eol = full_text.find("\n", m.end())
            line_rest = full_text[m.end():eol if eol >= 0 else m.end() + 60]
            if _PAGE_RANGE_RE.search(line_rest):
                continue                        # TOC row (page range before EOL)
            if act not in found:
                found[act] = m.start()
            # rules pattern is a superset guard: skip later repeats
    return sorted(((off, act) for act, off in found.items()))


def _single_act(full_text: str) -> str:
    head = full_text[:2500]
    for act, pat in _SINGLE_ACT_HINTS:
        if pat.search(head):
            return act
    return ""


def parse_statute_pdf(path: Path) -> tuple[list[Chunk], str, int]:
    """→ (chunks, full_text, n_pages). Chunks carry page spans + act metadata."""
    full_text, page_map, n_pages = extract_pdf_text(path)
    edition = detect_edition(path, full_text)

    segments = _find_act_segments(full_text)
    if not segments:
        # Single-act export (2022-edition PDFs) or unknown book.
        segments = [(0, _single_act(full_text))]

    chunks: list[Chunk] = []
    for si, (seg_start, act) in enumerate(segments):
        seg_end = segments[si + 1][0] if si + 1 < len(segments) else len(full_text)
        current_chapter: str | None = None
        matches = [m for m in HEADING_RE.finditer(full_text, seg_start, seg_end)]
        matches = [m for m in matches
                   if not _READ_AS_RE.search(full_text[max(0, m.start() - 60):m.start()])]
        for i, m in enumerate(matches):
            title = re.sub(r"[\s.\-—]+$", "", m.group(1).strip()).strip()
            if not re.match(r"(?i)^(section|rule|chapter|schedule)\b", title):
                title = re.sub(r"\s+\d{1,4}$", "", title).strip()   # page-number bleed
            start = m.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else seg_end
            body = full_text[start:end].strip()
            if len(body) < 60:
                continue
            ps, pe = page_map.span(start, end)

            # Table of Contents Guard: pages <= 15 of Bare Law PDF contain TOC page index, not section text.
            if pe <= 15 and "bare-law" in path.name.lower():
                continue

            level = _level(title)
            # Act-qualified node id: cgst_act__section_17 — kills the
            # cross-act "section_22" collision (survey bug 2).
            nid = f"{act}__{node_slug(title)}" if act else node_slug(title)
            if level == "chapter":
                current_chapter = nid
            chunks.append(Chunk(
                node_id=nid, title=title, text=body, level=level,
                parent_node_id=current_chapter if level != "chapter" else None,
                seq=len(chunks), char_start=start, char_end=end,
                page_start=ps, page_end=pe,
                meta={"act": act, "provision_type": level,
                      "provision_num": _provision_num(title, level),
                      "edition": edition}))

    # DUPLICATE-PROVISION GUARD (2026-07-10): footnote page-flow can interleave
    # a provision's PRE-amendment text after another heading (s.43A historical
    # text surfaced under the s.44 heading region), producing a second chunk
    # for the same act+provision. Print order is current-first, historical-
    # later — keep the first, drop later duplicates.
    seen_prov: set[tuple[str, str, str]] = set()
    deduped: list[Chunk] = []
    for c in chunks:
        key = (c.meta.get("act", ""), c.meta.get("provision_type", ""),
               c.meta.get("provision_num", ""))
        if key[2] and key in seen_prov:
            continue
        seen_prov.add(key)
        deduped.append(c)
    chunks = deduped

    # False-heading guard: <40% coverage → unstructured fallback.
    captured = sum(len(c.text) for c in chunks)
    if not chunks or captured < 0.4 * max(len(full_text), 1):
        chunks = chunk_unstructured(full_text, node_slug(path.stem), path.stem, page_map)
        for c in chunks:
            c.meta.setdefault("edition", edition)

    return chunks, full_text, n_pages
