from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from .. import repo
from ..config import settings
from ..services.export_pdf import build_export_pdf
from ..services.pdf_extract import extract_pdf
from ..services.remarks import generate_remark
from ..services.segment import segment_paragraphs

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("")
def list_documents():
    return repo.list_documents()


@router.post("", status_code=201)
async def upload_document(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are accepted.")

    stored = f"{uuid.uuid4().hex}.pdf"
    dest = settings.uploads_path / stored
    dest.write_bytes(await file.read())

    result = extract_pdf(dest)
    paras = segment_paragraphs(result.text)
    if not paras:
        raise HTTPException(422, "No readable text found in the PDF (even after OCR).")

    doc_id = repo.create_document(file.filename, stored, result.method, result.page_count)
    repo.add_paragraphs(doc_id, paras)

    return {"document": repo.get_document(doc_id), "paragraphs": repo.get_paragraphs(doc_id)}


@router.get("/{document_id}")
def get_document(document_id: int):
    doc = repo.get_document(document_id)
    if not doc:
        raise HTTPException(404, "Document not found.")
    return {"document": doc, "paragraphs": repo.get_paragraphs(document_id)}


@router.post("/{document_id}/generate")
def generate_remarks(document_id: int, force: bool = False):
    doc = repo.get_document(document_id)
    if not doc:
        raise HTTPException(404, "Document not found.")

    paragraphs = repo.get_paragraphs(document_id)
    todo = [p for p in paragraphs if force or not p["remark"]]

    # Run the Groq calls concurrently but capped (settings.gen_concurrency) so we
    # never burst all paragraphs at once. generate_remark never raises (it returns
    # an error remark on failure), so one bad call won't sink the batch. DB writes
    # are done serially afterwards to avoid SQLite write contention.
    results: dict[int, dict] = {}
    if todo:
        workers = max(1, min(settings.gen_concurrency, len(todo)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(generate_remark, p["original_text"]): p["id"] for p in todo}
            for fut in as_completed(futures):
                pid = futures[fut]
                try:
                    results[pid] = fut.result()
                except Exception as exc:  # one bad paragraph must not 500 the batch
                    results[pid] = {"remark": f"[Generation error: {exc}]", "gst_reference": ""}

    updated = []
    for p in paragraphs:
        if p["id"] in results:
            gen = results[p["id"]]
            updated.append(
                repo.update_remark(p["id"], gen["remark"], gen["gst_reference"], source="ai")
            )
        else:
            updated.append(p)
    return {"document": repo.get_document(document_id), "paragraphs": updated}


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


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: int):
    repo.delete_document(document_id)
