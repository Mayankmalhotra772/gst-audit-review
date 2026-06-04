"""Render the finalized review as a PDF using ReportLab."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from ..config import settings

ACCENT = colors.HexColor("#4f46e5")
MUTED = colors.HexColor("#6b7280")
LINE = colors.HexColor("#e5e7eb")


def _styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle("DocTitle", parent=ss["Title"], fontSize=18, spaceAfter=2, textColor=colors.HexColor("#111827")))
    ss.add(ParagraphStyle("Sub", parent=ss["Normal"], fontSize=9, textColor=MUTED, spaceAfter=10))
    ss.add(ParagraphStyle("Orig", parent=ss["Normal"], fontSize=9.5, leading=13, alignment=TA_LEFT))
    ss.add(ParagraphStyle("Remark", parent=ss["Normal"], fontSize=9.5, leading=13, textColor=colors.HexColor("#111827")))
    ss.add(ParagraphStyle("Ref", parent=ss["Normal"], fontSize=8.5, textColor=ACCENT))
    ss.add(ParagraphStyle("Cell", parent=ss["Normal"], fontSize=9, leading=12))
    ss.add(ParagraphStyle("Head", parent=ss["Normal"], fontSize=9, textColor=colors.white, fontName="Helvetica-Bold"))
    return ss


def build_export_pdf(document: dict, paragraphs: list[dict]) -> Path:
    ss = _styles()
    out = settings.exports_path / f"review_{document['id']}.pdf"

    doc = SimpleDocTemplate(
        str(out), pagesize=A4,
        leftMargin=16 * mm, rightMargin=16 * mm,
        topMargin=16 * mm, bottomMargin=16 * mm,
        title=f"GST Audit Review — {document['original_name']}",
    )

    story = []
    story.append(Paragraph("GST Audit Response — Reviewed", ss["DocTitle"]))
    accepted = sum(1 for p in paragraphs if p["status"] == "accepted")
    reported = sum(1 for p in paragraphs if p["status"] == "reported")
    flagged = f", {reported} flagged" if reported else ""
    story.append(Paragraph(
        f"Source: {document['original_name']} &nbsp;•&nbsp; "
        f"Extraction: {document.get('extraction_method', 'text')} &nbsp;•&nbsp; "
        f"Paragraphs: {len(paragraphs)} ({accepted} accepted{flagged}) &nbsp;•&nbsp; "
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        ss["Sub"],
    ))
    story.append(HRFlowable(width="100%", color=LINE, spaceAfter=10))

    header = [
        Paragraph("#", ss["Head"]),
        Paragraph("Original Paragraph", ss["Head"]),
        Paragraph("Reviewer Remark", ss["Head"]),
        Paragraph("GST Reference", ss["Head"]),
    ]
    data = [header]
    for i, p in enumerate(paragraphs, 1):
        remark_html = _esc(p["remark"]) or "<i>—</i>"
        if p["status"] == "reported":
            note = _esc(p.get("report_note") or "")
            flag = "<b><font color='#b45309'>&#9873; Flagged for review</font></b>"
            if note:
                flag += f" <font color='#b45309'>— {note}</font>"
            remark_html = f"{flag}<br/>{remark_html}"
        data.append([
            Paragraph(str(i), ss["Cell"]),
            Paragraph(_esc(p["original_text"]), ss["Orig"]),
            Paragraph(remark_html, ss["Remark"]),
            Paragraph(_esc(p["gst_reference"]) or "<i>—</i>", ss["Ref"]),
        ])

    table = Table(data, colWidths=[8 * mm, 70 * mm, 70 * mm, 30 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f9fafb")]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("BOX", (0, 0), (-1, -1), 0.4, LINE),
    ]))
    story.append(table)
    story.append(Spacer(1, 10))
    story.append(Paragraph(
        "This document was reviewed with RAG over the supplied GST Acts & Rules. "
        "Remarks were verified and accepted by the auditor.",
        ss["Sub"],
    ))

    doc.build(story)
    return out


def _esc(text: str) -> str:
    return (
        (text or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
