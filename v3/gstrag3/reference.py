"""GST Reference viewer backend — V2.

Requirements implemented:
- Always show the COMPLETE ORIGINAL source document for any retrieved chunk.
- PDF sources (dataset/, guidance PDFs): serve the original file, open at the
  chunk's stored page span, highlight the retrieved passage.
- HTML sources (Taxmann judgments + guidance): converted to a display PDF
  ON DEMAND ONLY (never for ingestion/indexing/embeddings/LLM context),
  cached under data/refcache/.
- Page numbers: PDFs use ingest-time page spans; for generated display PDFs
  (and as a fallback for originals) the passage is LOCATED at view time by
  text search (PyMuPDF), which also produces highlight rectangles.
- Highlighting: PyMuPDF highlight annotations baked into a cached copy, so any
  standard PDF viewer (browser embed, PDF.js) shows them without frontend work.

Every response includes: original document name, resolved page(s), and the
snippet — the whole document stays scrollable because it IS the whole document.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from .config import settings
from .db import get_conn


@dataclass
class ReferenceView:
    chunk_id: int
    title: str
    doc_type: str
    source_filename: str        # original document name (displayed)
    pdf_path: str               # file served to the viewer (original or display copy)
    page: int                   # 1-based page to open at
    page_end: int
    snippet: str                # the retrieved passage (for the side panel)
    highlighted: bool           # highlight annotations applied?
    generated: bool             # True = display PDF converted from HTML


def _chunk_with_source(chunk_id: int) -> tuple[dict, dict]:
    with get_conn() as conn:
        c = conn.execute("SELECT * FROM chunks WHERE id=?", (chunk_id,)).fetchone()
        if not c:
            raise KeyError(f"chunk {chunk_id} not found")
        s = conn.execute("SELECT * FROM sources WHERE id=?",
                         (c["source_id"],)).fetchone()
    return dict(c), dict(s or {})


# --------------------------------------------------- HTML → display PDF

def _display_pdf_for_html(src_path: Path) -> Path:
    """Deterministic text-layout PDF from a Taxmann HTML source. Display-only.
    Cached by source content hash; regenerating is safe and idempotent."""
    from .flat.taxmann_html import html_to_text

    raw = src_path.read_bytes()
    key = hashlib.sha256(raw).hexdigest()[:16]
    out = settings.refcache_path / f"{src_path.stem}_{key}.pdf"
    if out.exists():
        return out

    text = html_to_text(raw.decode("utf-8", errors="replace"))

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    styles = getSampleStyleSheet()
    body = styles["BodyText"]
    body.fontSize = 10
    body.leading = 13.5
    doc = SimpleDocTemplate(str(out), pagesize=A4,
                            leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title=src_path.name)
    flow = []
    for para in text.split("\n"):
        para = para.strip()
        if not para:
            continue
        safe = (para.replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;"))
        flow.append(Paragraph(safe, body))
        flow.append(Spacer(1, 3))
    doc.build(flow)
    return out


# --------------------------------------------------- locate + highlight

def _needles(snippet: str, n: int = 3, width: int = 60) -> list[str]:
    """Distinctive search strings from the passage: head, middle, tail windows,
    whitespace-normalized (PDF text extraction normalizes differently)."""
    s = " ".join((snippet or "").split())
    if len(s) <= width:
        return [s] if s else []
    picks = [s[:width]]
    if len(s) > 2 * width:
        mid = len(s) // 2
        picks.append(s[mid:mid + width])
    picks.append(s[-width:])
    # avoid needles broken mid-word at the ends
    out = []
    for p in picks:
        p = re.sub(r"^\S{0,10}\s", "", p)
        p = re.sub(r"\s\S{0,10}$", "", p)
        if len(p) > 20:
            out.append(p)
    return out[:n]


def _locate_and_highlight(pdf_path: Path, snippet: str,
                          page_hint: int = 0) -> tuple[Path, int, int, bool]:
    """→ (served_pdf, page_start, page_end, highlighted). Searches the passage,
    adds highlight annotations to a cached copy. Falls back to the original
    with the page hint when PyMuPDF is unavailable or nothing matches."""
    try:
        import fitz  # PyMuPDF
    except Exception:
        return pdf_path, max(page_hint, 1), max(page_hint, 1), False

    needles = _needles(snippet)
    if not needles:
        return pdf_path, max(page_hint, 1), max(page_hint, 1), False

    key = hashlib.sha256(
        (str(pdf_path) + "||" + snippet[:500]).encode()).hexdigest()[:16]
    out = settings.refcache_path / f"hl_{pdf_path.stem}_{key}.pdf"

    doc = fitz.open(str(pdf_path))
    try:
        pages_hit: list[int] = []
        # Search near the hint first, then everywhere.
        order = list(range(len(doc)))
        if page_hint:
            h = page_hint - 1
            order = sorted(order, key=lambda i: abs(i - h))
        found_any = False
        for needle in needles:
            for i in order:
                rects = doc[i].search_for(needle, quads=False)
                if rects:
                    for r in rects:
                        doc[i].add_highlight_annot(r)
                    pages_hit.append(i + 1)
                    found_any = True
                    break
        if not found_any:
            return pdf_path, max(page_hint, 1), max(page_hint, 1), False
        if not out.exists():
            doc.save(str(out), garbage=3, deflate=True)
        return out, min(pages_hit), max(pages_hit), True
    finally:
        doc.close()


def clean_display_text(text: str) -> str:
    """Trim bare-law book duplicate layouts (original as-enacted pages printed
    after the amended text)."""
    t = text or ""
    m = re.match(r"\s*((?:Section|Rule)\s+\d+[A-Z]?)\.", t)
    if m:
        pattern = rf"\*\s+{re.escape(m.group(1))}\."
        match = re.search(pattern, t[len(m.group(0)):])
        if match:
            dup = len(m.group(0)) + match.start()
            t = t[:dup].rstrip()
    return t


# --------------------------------------------------- public API

def resolve_reference(chunk_id: int, highlight: bool = True) -> ReferenceView:
    c, s = _chunk_with_source(chunk_id)
    raw_path = s.get("path") or ""
    
    # Translate absolute MacBook paths from database ingestion to local server repository paths
    from .config import REPO_DIR
    if not Path(raw_path).exists() and "gst-audit-review/" in raw_path:
        rel = raw_path.split("gst-audit-review/", 1)[1]
        src_path = REPO_DIR / rel
    else:
        src_path = Path(raw_path)

    corpus = s.get("corpus", "")
    generated = False

    if corpus in ("judgment_html", "guidance_html") or src_path.suffix.lower() == ".html":
        pdf = _display_pdf_for_html(src_path)
        generated = True
        page_hint = 0                       # generated layout: locate by search
    else:
        pdf = src_path
        page_hint = c.get("page_start") or 1

    # V3 child chunks carry a synthetic '{label} — {heading}. ' prefix that is
    # NOT in the PDF — strip it before text search so highlights land.
    snippet_src = c["text"]
    if c.get("role") == "child" and ". " in snippet_src[:160]:
        snippet_src = snippet_src.split(". ", 1)[1]

    page, page_end, highlighted = (page_hint or 1), (c.get("page_end") or page_hint or 1), False
    if highlight and pdf.exists():
        pdf, page, page_end, highlighted = _locate_and_highlight(
            pdf, snippet_src, page_hint=page_hint)
        if not highlighted and page_hint:
            page, page_end = page_hint, c.get("page_end") or page_hint

    return ReferenceView(
        chunk_id=chunk_id, title=c["title"], doc_type=c["doc_type"],
        source_filename=s.get("filename", src_path.name),
        pdf_path=str(pdf), page=page, page_end=page_end,
        snippet=clean_display_text(c["text"])[:4000], highlighted=highlighted, generated=generated)



def resolve_by_node(node_id: str, highlight: bool = True) -> ReferenceView:
    with get_conn() as conn:
        r = conn.execute("SELECT id FROM chunks WHERE node_id=? LIMIT 1",
                         (node_id,)).fetchone()
    if not r:
        raise KeyError(f"node {node_id} not found")
    return resolve_reference(r["id"], highlight=highlight)
