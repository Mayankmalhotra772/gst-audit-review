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
    r"Observation\s+\d+"           # "Observation 1 — ..."
    r"|Reply to\b"
    r"|In light of\b"
    r"|Point\s+\d+[\s.:—-]"
    r"|Para(?:graph)?\s+\d+[\s.:—-]"
    r")"
)


def segment_paragraphs(text: str) -> list[str]:
    if not text.strip():
        return []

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

    # 3) Merge tiny dangling fragments into the previous paragraph.
    merged: list[str] = []
    for p in paras:
        if len(p) < MIN_PARA_CHARS and merged:
            merged[-1] = f"{merged[-1]} {p}"
        else:
            merged.append(p)

    return [p for p in merged if len(p) >= MIN_PARA_CHARS] or paras


def _group_sentences(block: str) -> list[str]:
    """Group sentences into paragraphs around TARGET_PARA_CHARS."""
    sentences = re.split(r"(?<=[.!?])\s+", block)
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
