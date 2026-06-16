"""Data-access helpers over SQLite."""
from __future__ import annotations

from .db import get_conn, log_event, now


def _doc_dict(row, counts) -> dict:
    d = dict(row)
    d["counts"] = counts
    return d


def create_document(original_name: str, stored_name: str, method: str, page_count: int,
                    tax_period_start: str | None = None,
                    tax_period_end: str | None = None) -> int:
    ts = now()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO documents (original_name, stored_name, extraction_method,"
            " page_count, status, tax_period_start, tax_period_end, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, 'processing', ?, ?, ?, ?)",
            (original_name, stored_name, method, page_count,
             tax_period_start, tax_period_end, ts, ts),
        )
        doc_id = cur.lastrowid
        period = f", period={tax_period_start}..{tax_period_end}" if tax_period_end else ""
        log_event(conn, doc_id, "upload", detail=f"{original_name} ({method}, {page_count}p{period})")
    return doc_id


def doc_as_of_date(document_id: int) -> str | None:
    """The audit's as-of date for retrieval = end of its tax period (DESIGN.md §5)."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT tax_period_end FROM documents WHERE id=?", (document_id,)
        ).fetchone()
    return row["tax_period_end"] if row else None


def add_paragraphs(document_id: int, texts: list[str]) -> None:
    ts = now()
    with get_conn() as conn:
        conn.executemany(
            "INSERT INTO paragraphs (document_id, idx, original_text, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?)",
            [(document_id, i, t, ts, ts) for i, t in enumerate(texts)],
        )
        conn.execute(
            "UPDATE documents SET status='ready', updated_at=? WHERE id=?", (ts, document_id)
        )
        log_event(conn, document_id, "segment", detail=f"{len(texts)} paragraphs")


def _counts(conn, document_id: int) -> dict:
    rows = conn.execute(
        "SELECT status, COUNT(*) c FROM paragraphs WHERE document_id=? GROUP BY status",
        (document_id,),
    ).fetchall()
    by = {r["status"]: r["c"] for r in rows}
    total = sum(by.values())
    accepted = by.get("accepted", 0)
    reported = by.get("reported", 0)
    # Reported rows are "resolved" (flagged) — they don't block submit.
    return {
        "total": total,
        "accepted": accepted,
        "reported": reported,
        "pending": total - accepted - reported,
    }


def list_documents() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM documents ORDER BY id DESC").fetchall()
        return [_doc_dict(r, _counts(conn, r["id"])) for r in rows]


def get_document(document_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
        if not row:
            return None
        return _doc_dict(row, _counts(conn, document_id))


def get_paragraphs(document_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM paragraphs WHERE document_id=? ORDER BY idx", (document_id,)
        ).fetchall()
        return [dict(r) for r in rows]


def get_paragraph(paragraph_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM paragraphs WHERE id=?", (paragraph_id,)).fetchone()
        return dict(row) if row else None


def update_remark(paragraph_id: int, remark: str, gst_reference: str, source: str = "ai") -> dict:
    ts = now()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM paragraphs WHERE id=?", (paragraph_id,)).fetchone()
        conn.execute(
            "UPDATE paragraphs SET remark=?, gst_reference=?, updated_at=? WHERE id=?",
            (remark, gst_reference, ts, paragraph_id),
        )
        action = "generate" if source == "ai" else "edit"
        log_event(conn, row["document_id"], action, paragraph_id, detail=f"ref={gst_reference}")
    # Read after the transaction commits so the returned row is fresh.
    return get_paragraph(paragraph_id)


def set_status(paragraph_id: int, status: str) -> dict:
    ts = now()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM paragraphs WHERE id=?", (paragraph_id,)).fetchone()
        conn.execute(
            "UPDATE paragraphs SET status=?, updated_at=? WHERE id=?", (status, ts, paragraph_id)
        )
        log_event(conn, row["document_id"], status, paragraph_id)
    return get_paragraph(paragraph_id)


def set_report(paragraph_id: int, note: str) -> dict:
    ts = now()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM paragraphs WHERE id=?", (paragraph_id,)).fetchone()
        conn.execute(
            "UPDATE paragraphs SET status='reported', report_note=?, updated_at=? WHERE id=?",
            (note, ts, paragraph_id),
        )
        log_event(conn, row["document_id"], "report", paragraph_id,
                  detail=(note[:120] if note else "(no reason given)"))
    return get_paragraph(paragraph_id)


def clear_report(paragraph_id: int) -> dict:
    """Reopen: back to pending and drop the report note."""
    ts = now()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM paragraphs WHERE id=?", (paragraph_id,)).fetchone()
        conn.execute(
            "UPDATE paragraphs SET status='pending', report_note='', updated_at=? WHERE id=?",
            (ts, paragraph_id),
        )
        log_event(conn, row["document_id"], "pending", paragraph_id)
    return get_paragraph(paragraph_id)


def finalize_document(document_id: int, export_path: str) -> None:
    ts = now()
    with get_conn() as conn:
        conn.execute(
            "UPDATE documents SET status='reviewed', export_path=?, updated_at=? WHERE id=?",
            (export_path, ts, document_id),
        )
        log_event(conn, document_id, "submit", detail=export_path)


def delete_document(document_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM documents WHERE id=?", (document_id,))


def list_context(scope: str) -> list[dict]:
    """Per-case context files attached to a document, with chunk counts."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT source, COUNT(*) chunks FROM gst_sections WHERE scope=?"
            " GROUP BY source ORDER BY source",
            (scope,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_audit(document_id: int) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM audit_events WHERE document_id=? ORDER BY id DESC", (document_id,)
        ).fetchall()
        return [dict(r) for r in rows]
