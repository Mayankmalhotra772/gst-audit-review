"""Ingest the user-provided GST regulation PDF(s) into ChromaDB.

Extract -> clean -> chunk (with section/rule tagging) -> embed -> store.
No synthetic GST data is created; only the supplied PDF text is used.
"""
from __future__ import annotations

import re
from pathlib import Path

import pdfplumber

from ..config import settings
from .store import get_collection, reset_collection

# Headings like: "Section 16.", "Rule 42", "Section 9(1)", "Chapter V", circulars.
HEADING_RE = re.compile(
    r"\b((?:Section|Sec\.?|Rule|Chapter|Schedule|Circular|Notification)\s+"
    r"[0-9IVXLC]+[A-Z]?(?:\([0-9a-z]+\))?)",
    re.IGNORECASE,
)


def _clean(text: str) -> str:
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _nearest_reference(text: str, upto: int) -> str:
    """Last Section/Rule heading at or before position `upto`."""
    ref = ""
    for m in HEADING_RE.finditer(text, 0, max(upto, 1)):
        ref = m.group(1).strip()
    return ref


def _chunk(text: str, size: int, overlap: int):
    step = max(size - overlap, 1)
    for start in range(0, len(text), step):
        chunk = text[start : start + size].strip()
        if len(chunk) < 80:
            continue
        yield start, chunk


def ingest_pdfs(pdf_paths: list[str | Path] | None = None, reset: bool = True) -> dict:
    if pdf_paths is None:
        pdf_paths = [settings.gst_pdf_path]
    pdf_paths = [Path(p) for p in pdf_paths]

    col = reset_collection() if reset else get_collection()

    ids: list[str] = []
    docs: list[str] = []
    metas: list[dict] = []
    total_chunks = 0

    for pdf_path in pdf_paths:
        if not pdf_path.exists():
            raise FileNotFoundError(f"GST PDF not found: {pdf_path}")

        with pdfplumber.open(str(pdf_path)) as pdf:
            full = "\n\n".join(
                (page.extract_text() or "") for page in pdf.pages
            )
        full = _clean(full)
        source = pdf_path.name

        for start, chunk in _chunk(full, settings.chunk_size, settings.chunk_overlap):
            ref = _nearest_reference(full, start) or "GST Acts & Rules"
            cid = f"{source}:{start}"
            ids.append(cid)
            docs.append(chunk)
            metas.append({"source": source, "reference": ref, "offset": start})
            total_chunks += 1

            if len(ids) >= 100:
                col.add(ids=ids, documents=docs, metadatas=metas)
                ids, docs, metas = [], [], []

    if ids:
        col.add(ids=ids, documents=docs, metadatas=metas)

    return {
        "sources": [Path(p).name for p in pdf_paths],
        "chunks": total_chunks,
        "collection_count": col.count(),
    }
