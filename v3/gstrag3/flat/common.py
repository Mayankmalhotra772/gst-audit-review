"""Shared parser primitives: cleaned PDF extraction with a char→page map,
Chunk dataclass with offsets/pages, and generic size-bounded chunking."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Chunk:
    node_id: str
    title: str
    text: str
    level: str = "document"
    parent_node_id: str | None = None
    seq: int = 0
    char_start: int = 0
    char_end: int = 0
    page_start: int = 0        # 0 = unknown (HTML sources)
    page_end: int = 0
    meta: dict = field(default_factory=dict)


class PageMap:
    """char offset → 1-based page number, built during PDF extraction."""

    def __init__(self, offsets: list[tuple[int, int]]):
        self._offsets = offsets   # [(char_offset_of_page_start, page_no)]

    def page_at(self, offset: int) -> int:
        page = 1
        for off, pg in self._offsets:
            if off <= offset:
                page = pg
            else:
                break
        return page

    def span(self, start: int, end: int) -> tuple[int, int]:
        return self.page_at(start), self.page_at(max(start, end - 1))


def clean_text(text: str) -> str:
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)     # de-hyphenate
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf_text(path: Path) -> tuple[str, PageMap, int]:
    """pdfplumber extraction preserving a char→page map.

    NOTE: cleaning is applied PER PAGE (not to the joined text) so page offsets
    stay valid after cleanup — a V2 requirement for the reference viewer."""
    import pdfplumber

    offsets: list[tuple[int, int]] = []
    parts: list[str] = []
    cursor = 0
    with pdfplumber.open(str(path)) as pdf:
        n_pages = len(pdf.pages)
        for i, page in enumerate(pdf.pages):
            raw = page.extract_text() or ""
            cleaned = clean_text(raw)
            offsets.append((cursor, i + 1))
            parts.append(cleaned)
            cursor += len(cleaned) + 2
    return "\n\n".join(parts), PageMap(offsets), n_pages


def node_slug(s: str, maxlen: int = 60) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.lower().strip())[:maxlen].strip("_")


def chunk_unstructured(full_text: str, base_node: str, title: str,
                       page_map: PageMap | None, size: int = 900,
                       min_len: int = 60) -> list[Chunk]:
    """Size-bounded packing on paragraph boundaries, offsets preserved."""
    out: list[Chunk] = []
    blocks: list[tuple[int, str]] = []
    cursor = 0
    for block in re.split(r"\n\s*\n", full_text):
        blocks.append((cursor, block))
        cursor += len(block) + 2

    buf, buf_start = "", 0

    def _flush(text: str, start: int):
        text_s = text.strip()
        if len(text_s) < min_len:
            return
        end = start + len(text)
        idx = len(out) + 1
        ps, pe = page_map.span(start, end) if page_map else (0, 0)
        out.append(Chunk(
            node_id=f"{base_node}__c{idx}",
            title=title if idx == 1 else f"{title} (cont. {idx - 1})",
            text=text_s, char_start=start, char_end=end,
            page_start=ps, page_end=pe, seq=idx - 1,
            parent_node_id=None if idx == 1 else f"{base_node}__c1"))

    for start, block in blocks:
        if buf and len(buf) + len(block) > size:
            _flush(buf, buf_start)
            buf, buf_start = block, start
        else:
            if not buf:
                buf_start = start
            buf = f"{buf}\n\n{block}" if buf else block
    _flush(buf, buf_start)
    return out
