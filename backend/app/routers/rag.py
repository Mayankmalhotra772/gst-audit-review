from __future__ import annotations

import re

from fastapi import APIRouter, HTTPException

from ..config import settings
from ..rag.ingest import gather_dataset_pdfs, ingest_pdfs
from ..rag.retriever import retrieve
from ..rag.store import get_by_reference, section_count

router = APIRouter(prefix="/api/rag", tags=["rag"])


@router.get("/status")
def status():
    try:
        import sqlite3
        from pathlib import Path
        v2_db = Path(__file__).resolve().parents[3] / "v2" / "data" / "app_v2.db"
        if v2_db.exists():
            conn = sqlite3.connect(v2_db)
            c = conn.execute("SELECT COUNT(*) FROM chunks WHERE excluded=0").fetchone()[0]
            conn.close()
            if c > 0:
                return {
                    "indexed_chunks": c,
                    "dataset_dir": str(settings.dataset_path),
                    "dataset_present": True,
                    "index_type": "v2 hybrid (fts5 + qdrant)",
                }
    except Exception:
        pass
    return {
        "indexed_chunks": section_count(),
        "dataset_dir": str(settings.dataset_path),
        "dataset_present": settings.dataset_path.is_dir(),
        "index_type": f"hybrid ({settings.lexical_index} + {settings.vector_index})",
    }



@router.post("/ingest")
def ingest(reset: bool = False):
    """Incremental by default (skips unchanged files). reset=True rebuilds all."""
    pdfs = gather_dataset_pdfs()
    if not pdfs or not pdfs[0].exists():
        raise HTTPException(400, f"No PDFs found in {settings.dataset_path}")
    return ingest_pdfs(pdfs, reset=reset)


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


# Split a compound citation ("Section 17(1) and Rule 42", "Rule 42 r/w Section 17(2)")
# into its individual provisions so each is looked up — otherwise everything after
# the first "(" / connector is dropped and the second provision is lost.
_REF_SPLIT = re.compile(r"\s+(?:and|r/?w|read with|along with)\s+|\s*;\s*", re.I)


def _split_refs(ref: str) -> list[str]:
    parts = [p.strip(" ,.") for p in _REF_SPLIT.split(ref) if p.strip(" ,.")]
    # Only treat as compound when 2+ parts actually name a provision.
    prov = [p for p in parts if re.match(r"(?i)^(section|rule|schedule|notification)\b", p)]
    return prov if len(prov) > 1 else [ref]


@router.get("/reference")
def reference(ref: str, context: str = "", k: int = 2, as_of: str | None = None):  # noqa: ARG001
    # as_of (the audit's tax-period end) scopes the lookup to the law in force
    # then, so the popup shows the version the remark was grounded in (DESIGN.md §5).
    parts = _split_refs(ref)
    if len(parts) > 1:
        merged: list[dict] = []
        for part in parts:
            merged.extend(get_by_reference(part, limit=2, as_of=as_of))
        if merged:
            return {"reference": ref, "mode": "exact",
                    "passages": _dedupe(merged)[:max(k, len(parts))]}

    exact = get_by_reference(ref, limit=k + 2, as_of=as_of)
    if exact:
        return {"reference": ref, "mode": "exact", "passages": _dedupe(exact)[:k]}

    # Always search by the reference label, not the full context paragraph —
    # the context could pull unrelated sections via keyword overlap.
    hits = retrieve(ref, top_k=k + 2, as_of_date=as_of)
    passages = [{"text": h.text, "reference": h.reference, "source": h.source} for h in hits]
    return {"reference": ref, "mode": "bm25", "passages": _dedupe(passages)[:k]}
