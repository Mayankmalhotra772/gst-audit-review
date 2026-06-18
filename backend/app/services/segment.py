"""Split extracted document text into reviewable paragraphs.

Robust to PDFs/OCR that don't emit blank lines between paragraphs: we add
structural breaks at common audit-reply cues, then fall back to sentence
grouping so a wall of text still becomes readable, review-sized paragraphs.
"""
from __future__ import annotations

import re

MIN_PARA_CHARS = 40       # drop/merge fragments shorter than this
TARGET_PARA_CHARS = 550   # aim for paragraphs around this size
MAX_PARA_CHARS = 900      # hard cap before forcing a sentence split

# Strong cues that begin a new paragraph in audit responses / legal text.
# Kept deliberately structural (not every sentence) so each observation/point
# stays whole; long ones are still size-split by _group_sentences.
_BOUNDARY = re.compile(
    r"\s+(?="
    # A heading: "Observation 1:" / "Observation 2 Reverse Charge" / "Observation Input…".
    # NOT a mid-sentence cross-ref ("…under Observation 2; and") — there the number is
    # followed by ";"/","/lowercase, which none of these branches accept.
    r"Observation\s+(?:\d+\s*[:.—–-]|\d+\s+[A-Z]|[A-Z][a-z]{2,})"
    r"|Reply to\b"
    r"|Prayer and Conclusion\b"
    r"|In light of\b"
    r"|Point\s+\d+[\s.:—-]"
    r"|Para(?:graph)?\s+\d+[\s.:—-]"
    r")"
)

# A short, capitalized, punctuation-free line is a heading — it leads the NEXT
# paragraph rather than dangling at the end of the previous one.
_HEADING = re.compile(r"^[A-Z][A-Za-z][A-Za-z &/-]{2,48}$")

# Abbreviations whose trailing period is NOT a sentence end — don't split after these.
_ABBREV = re.compile(
    r"(?:\b(?:No|Nos|Rs|Sl|Mr|Mrs|Ms|Dr|Pvt|Ltd|Co|Vol|Sr|Smt|Hon|Art|Sec|Notif"
    r"|Cir|vs|v|etc|Fig|Annexure| No)\.|\b[A-Z]\.)\s*$",
    re.I,
)


def segment_paragraphs(text: str) -> list[str]:
    if not text.strip():
        return []

    # Remove evaluation mapping tags (e.g. [multi_provision -> ...])
    text = re.sub(r"\[[^\]]*->[^\]]*\]", "", text)

    # 1) Fully de-wrap: collapse all line breaks/whitespace to single spaces.
    #    This erases hard-wrap noise from PDFs and OCR (which breaks lines, even
    #    mid-sentence) so segmentation never depends on the source's line breaks.
    text = " ".join(text.split())

    # 2) Insert paragraph breaks only at structural cues.
    text = _BOUNDARY.sub("\n\n", text)

    # 3) Split on those structural breaks.
    blocks = re.split(r"\n\s*\n", text)

    paras: list[str] = []
    for block in blocks:
        block = " ".join(block.split()).strip()
        if not block:
            continue
        if len(block) <= MAX_PARA_CHARS:
            paras.append(block)
        else:
            paras.extend(_group_sentences(block))

    # 3) Tidy fragments: a short heading line leads the NEXT paragraph; any other
    #    short dangling fragment merges into the PREVIOUS one.
    merged: list[str] = []
    pending = ""  # a carried heading waiting to prefix the next block
    for p in paras:
        if pending:
            p, pending = f"{pending} {p}", ""
        if len(p) < MIN_PARA_CHARS:
            if _HEADING.match(p):
                pending = p
            elif merged:
                merged[-1] = f"{merged[-1]} {p}"
            else:
                pending = p
        else:
            merged.append(p)
    if pending:
        if merged:
            merged[-1] = f"{merged[-1]} {pending}"
        else:
            merged.append(pending)

    return [p for p in merged if len(p) >= MIN_PARA_CHARS] or paras


def _group_sentences(block: str) -> list[str]:
    """Group sentences into paragraphs around TARGET_PARA_CHARS."""
    raw = re.split(r"(?<=[.!?])\s+", block)
    # Re-join splits that landed after an abbreviation ("…Circular No." | "78/52…")
    # so citations and amounts (Rs., Sl., No., v.) stay on one sentence.
    sentences: list[str] = []
    for s in raw:
        if sentences and _ABBREV.search(sentences[-1]):
            sentences[-1] = f"{sentences[-1]} {s}"
        else:
            sentences.append(s)
    chunks: list[str] = []
    cur = ""
    for s in sentences:
        candidate = f"{cur} {s}".strip() if cur else s
        if len(candidate) > TARGET_PARA_CHARS and cur:
            chunks.append(cur.strip())
            cur = s
        else:
            cur = candidate
    if cur:
        chunks.append(cur.strip())
    return chunks
