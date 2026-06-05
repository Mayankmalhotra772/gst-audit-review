from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException

from ..config import settings
from ..rag.ingest import ingest_pdfs
from ..rag.retriever import retrieve
from ..rag.store import get_by_reference, section_count

router = APIRouter(prefix="/api/rag", tags=["rag"])


@router.get("/status")
def status():
    return {
        "indexed_chunks": section_count(),
        "gst_pdf": settings.gst_pdf_path.name,
        "gst_pdf_present": settings.gst_pdf_path.exists(),
        "index_type": "bm25-tree",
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
    text = re.sub(r"\s+(\(\d+[A-Z]?\))(?=\s+[A-Z])", r"\n\1", text)
    text = re.sub(r"(?<![A-Za-z])\s+(\([a-z]{1,4}\))(?=\s)", r"\n   \1", text)
    text = re.sub(r"\s+(Explanation\s*[.\-—]+)", r"\n\1", text)
    text = re.sub(r"\s+(Provided)", r"\n\1", text)
    text = re.sub(r"\s+((?:Section|Rule)\s+\d+[A-Z]?\.)", r"\n\n\1", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _tidy(text: str) -> str:
    text = " ".join(text.split()).strip()
    if not text:
        return text
    if text[0].islower():
        sp = text.find(" ")
        if 0 < sp <= 15:
            text = text[sp + 1:]
        text = "… " + text
    if text[-1] not in ".!?)\"'":
        text = text + " …"
    return _structure(text)


def _dedupe(passages: list[dict]) -> list[dict]:
    out: list[dict] = []
    for p in passages:
        t = _tidy(p["text"])
        head = t[:120]
        if any(head and head in q["text"] for q in out):
            continue
        out.append({**p, "text": t})
    return out


@router.get("/reference")
def reference(ref: str, context: str = "", k: int = 2):  # noqa: ARG001
    exact = get_by_reference(ref, limit=k + 2)
    if exact:
        return {"reference": ref, "mode": "exact", "passages": _dedupe(exact)[:k]}

    # Always search by the reference label, not the full context paragraph —
    # the context could pull unrelated sections via keyword overlap.
    hits = retrieve(ref, top_k=k + 2)
    passages = [{"text": h.text, "reference": h.reference, "source": h.source} for h in hits]
    return {"reference": ref, "mode": "bm25", "passages": _dedupe(passages)[:k]}
