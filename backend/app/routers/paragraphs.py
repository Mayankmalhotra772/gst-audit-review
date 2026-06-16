from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import repo
from ..services.remarks import generate_remark

router = APIRouter(prefix="/api/paragraphs", tags=["paragraphs"])


class RemarkUpdate(BaseModel):
    remark: str
    gst_reference: str = ""


class ReportBody(BaseModel):
    note: str = ""  # optional — "what's the problem", not required


@router.patch("/{paragraph_id}")
def edit_remark(paragraph_id: int, body: RemarkUpdate):
    if not repo.get_paragraph(paragraph_id):
        raise HTTPException(404, "Paragraph not found.")
    return repo.update_remark(paragraph_id, body.remark, body.gst_reference, source="auditor")


@router.post("/{paragraph_id}/accept")
def accept(paragraph_id: int):
    p = repo.get_paragraph(paragraph_id)
    if not p:
        raise HTTPException(404, "Paragraph not found.")
    if not (p["remark"] or "").strip():
        raise HTTPException(409, "Cannot accept an empty remark.")
    return repo.set_status(paragraph_id, "accepted")


@router.post("/{paragraph_id}/report")
def report(paragraph_id: int, body: ReportBody):
    if not repo.get_paragraph(paragraph_id):
        raise HTTPException(404, "Paragraph not found.")
    return repo.set_report(paragraph_id, body.note.strip())


@router.post("/{paragraph_id}/reopen")
def reopen(paragraph_id: int):
    if not repo.get_paragraph(paragraph_id):
        raise HTTPException(404, "Paragraph not found.")
    return repo.clear_report(paragraph_id)


@router.post("/{paragraph_id}/regenerate")
def regenerate(paragraph_id: int):
    p = repo.get_paragraph(paragraph_id)
    if not p:
        raise HTTPException(404, "Paragraph not found.")
    as_of = repo.doc_as_of_date(p["document_id"])
    gen = generate_remark(p["original_text"], as_of, scope=f"doc:{p['document_id']}")
    updated = repo.update_remark(paragraph_id, gen["remark"], gen["gst_reference"], source="ai")
    return {**updated, "sources": gen.get("sources", [])}
