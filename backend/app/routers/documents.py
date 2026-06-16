from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from .. import repo
from ..config import settings
from ..rag.ingest import ingest_context_pdf
from ..rag.store import count_scope as context_count, delete_scope
from ..services.export_pdf import build_export_pdf
from ..services.pdf_extract import extract_pdf
from ..services.remarks import generate_remark
from ..services.segment import segment_paragraphs

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("")
def list_documents():
    return repo.list_documents()


@router.post("", status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    tax_period_start: str | None = Form(None),
    tax_period_end: str | None = Form(None),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are accepted.")

    stored = f"{uuid.uuid4().hex}.pdf"
    dest = settings.uploads_path / stored
    dest.write_bytes(await file.read())

    result = extract_pdf(dest)
    paras = segment_paragraphs(result.text)
    if not paras:
        raise HTTPException(422, "No readable text found in the PDF (even after OCR).")

    doc_id = repo.create_document(
        file.filename, stored, result.method, result.page_count,
        tax_period_start=tax_period_start or None,
        tax_period_end=tax_period_end or None,
    )
    repo.add_paragraphs(doc_id, paras)

    return {"document": repo.get_document(doc_id), "paragraphs": repo.get_paragraphs(doc_id)}


@router.get("/{document_id}")
def get_document(document_id: int):
    doc = repo.get_document(document_id)
    if not doc:
        raise HTTPException(404, "Document not found.")
    return {"document": doc, "paragraphs": repo.get_paragraphs(document_id)}


def _run_generation(document_id: int, todo: list[dict]) -> None:
    """Background task: generate remarks concurrently, write each as it completes."""
    as_of = repo.doc_as_of_date(document_id)  # law in force in the audit period
    scope = f"doc:{document_id}"               # include this case's own context
    workers = max(1, min(settings.gen_concurrency, len(todo)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(generate_remark, p["original_text"], as_of, scope): p["id"] for p in todo
        }
        for fut in as_completed(futures):
            pid = futures[fut]
            try:
                gen = fut.result()
            except Exception as exc:
                gen = {"remark": f"[Generation error: {exc}]", "gst_reference": ""}
            repo.update_remark(pid, gen["remark"], gen["gst_reference"], source="ai")


@router.post("/{document_id}/generate")
def generate_remarks(document_id: int, background_tasks: BackgroundTasks, force: bool = False):
    doc = repo.get_document(document_id)
    if not doc:
        raise HTTPException(404, "Document not found.")

    paragraphs = repo.get_paragraphs(document_id)
    todo = [p for p in paragraphs if force or not p["remark"]]

    # Clear remarks first so frontend poll sees 0→N progress from the start.
    if force and todo:
        for p in todo:
            repo.update_remark(p["id"], "", "", source="ai")

    if todo:
        background_tasks.add_task(_run_generation, document_id, todo)

    # Return immediately — frontend polls /documents/{id} for progress.
    return {"document": repo.get_document(document_id), "paragraphs": repo.get_paragraphs(document_id)}


@router.post("/{document_id}/submit")
def submit_document(document_id: int):
    doc = repo.get_document(document_id)
    if not doc:
        raise HTTPException(404, "Document not found.")
    counts = doc["counts"]
    if counts["total"] == 0 or counts["pending"] > 0:
        raise HTTPException(
            409, f"All paragraphs must be accepted first ({counts['pending']} pending)."
        )

    paragraphs = repo.get_paragraphs(document_id)
    out_path = build_export_pdf(doc, paragraphs)
    repo.finalize_document(document_id, str(out_path))
    return {"document": repo.get_document(document_id), "export": out_path.name}


@router.get("/{document_id}/export")
def download_export(document_id: int):
    doc = repo.get_document(document_id)
    if not doc or not doc.get("export_path"):
        raise HTTPException(404, "No export available. Submit the review first.")
    path = Path(doc["export_path"])
    if not path.exists():
        raise HTTPException(404, "Export file missing on disk.")
    return FileResponse(path, media_type="application/pdf", filename=path.name)


@router.get("/{document_id}/audit")
def get_audit(document_id: int):
    return repo.get_audit(document_id)


# --- P4: per-case context PDFs (DESIGN.md §7) ---

@router.post("/{document_id}/context", status_code=201)
async def add_context(document_id: int, file: UploadFile = File(...)):
    if not repo.get_document(document_id):
        raise HTTPException(404, "Document not found.")
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are accepted.")
    stored = f"ctx_{document_id}_{uuid.uuid4().hex}.pdf"
    dest = settings.uploads_path / stored
    dest.write_bytes(await file.read())
    result = ingest_context_pdf(dest, scope=f"doc:{document_id}")
    return {"document_id": document_id, **result, "context_chunks": context_count(f"doc:{document_id}")}


@router.get("/{document_id}/context")
def list_context(document_id: int):
    return repo.list_context(f"doc:{document_id}")


@router.delete("/{document_id}/context", status_code=204)
def clear_context(document_id: int):
    delete_scope(f"doc:{document_id}")


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: int):
    delete_scope(f"doc:{document_id}")  # remove this case's context chunks/vectors
    repo.delete_document(document_id)
