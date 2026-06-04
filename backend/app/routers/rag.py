from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException

from ..config import settings
from ..rag.ingest import ingest_pdfs
from ..rag.retriever import retrieve
from ..rag.store import collection_count, get_by_reference

router = APIRouter(prefix="/api/rag", tags=["rag"])


@router.get("/status")
def status():
    return {
        "indexed_chunks": collection_count(),
        "gst_pdf": settings.gst_pdf_path.name,
        "gst_pdf_present": settings.gst_pdf_path.exists(),
        "embed_model": settings.embed_model,
    }


@router.post("/ingest")
def ingest():
    if not settings.gst_pdf_path.exists():
        raise HTTPException(400, f"GST PDF not found at {settings.gst_pdf_path}")
    return ingest_pdfs()


@router.get("/search")
def search(q: str, k: int = 4):
    hits = retrieve(q, top_k=k)
    return [{"reference": h.reference, "score": h.score, "text": h.text} for h in hits]


def _structure(text: str) -> str:
    """Put each GST clause on its own line, but only at real clause boundaries.

    A '(n)' that begins a clause is followed by a Capitalized word; an inline
    cross-reference like 'sub-section (5) of section 54' is followed by lowercase
    ('of', 'and', …) and is left untouched so the sentence stays intact.
    """
    # Sub-section header: (1)/(1A)/(6) followed by a capitalised word.
    text = re.sub(r"\s+(\(\d+[A-Z]?\))(?=\s+[A-Z])", r"\n\1", text)
    # Lettered/roman clauses: (a) (i) (ii) — genuine sub-clauses, indent them.
    text = re.sub(r"(?<![A-Za-z])\s+(\([a-z]{1,4}\))(?=\s)", r"\n   \1", text)
    text = re.sub(r"\s+(Explanation\s*[.\-—]+)", r"\n\1", text)
    text = re.sub(r"\s+(Provided)", r"\n\1", text)
    # Next section / rule header (e.g. 'Rule 92.', 'Section 66.').
    text = re.sub(r"\s+((?:Section|Rule)\s+\d+[A-Z]?\.)", r"\n\n\1", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _tidy(text: str) -> str:
    """Clean a char-chunked passage for display: drop a dangling partial leading
    word, mark continuation/cutoff with an ellipsis, and break clauses onto lines."""
    text = " ".join(text.split()).strip()
    if not text:
        return text
    # If it starts mid-sentence, drop a short broken leading token and prefix '…'.
    if text[0].islower():
        sp = text.find(" ")
        if 0 < sp <= 15:
            text = text[sp + 1:]
        text = "… " + text
    # If it ends mid-sentence, suffix '…'.
    if text[-1] not in ".!?)\"'":
        text = text + " …"
    return _structure(text)


def _dedupe(passages: list[dict]) -> list[dict]:
    """Tidy passages and drop ones whose text is largely contained in an earlier one."""
    out: list[dict] = []
    for p in passages:
        t = _tidy(p["text"])
        head = t[:120]
        if any(head and head in q["text"] for q in out):
            continue
        out.append({**p, "text": t})
    return out


@router.get("/reference")
def reference(ref: str, context: str = "", k: int = 2):
    """Return the GST law text behind a cited reference.

    First tries an exact metadata match on the reference label; falls back to
    semantic retrieval (using the paragraph context if given, else the label).
    """
    exact = get_by_reference(ref, limit=k + 2)
    if exact:
        return {"reference": ref, "mode": "exact", "passages": _dedupe(exact)[:k]}

    hits = retrieve(context or ref, top_k=k + 2)
    passages = [{"text": h.text, "reference": h.reference, "source": h.source} for h in hits]
    return {"reference": ref, "mode": "semantic", "passages": _dedupe(passages)[:k]}
