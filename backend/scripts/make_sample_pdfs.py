"""Generate SAMPLE AUDIT-RESPONSE PDFs for testing OCR, segmentation, RAG & approval.

These are mock taxpayer audit responses — NOT GST law. No GST regulation data is
synthesized here. Produces:
  - sample_audit_response.pdf       (normal, selectable-text PDF)
  - sample_audit_response_scanned.pdf (image-only PDF, forces the OCR path)
"""
from __future__ import annotations

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "samples"

TITLE = "Reply to GST Audit Observations — M/s Example Traders Pvt. Ltd. (GSTIN 27ABCDE1234F1Z5)"

PARAS = [
    "We acknowledge receipt of the audit observation memo and submit our point-wise "
    "reply herein. The figures referenced below are drawn from our audited financial "
    "statements and GST returns filed for the financial year 2022-23.",

    "Observation 1 — Input Tax Credit: The department alleges excess ITC of Rs. 4,18,500 "
    "claimed in GSTR-3B as compared to GSTR-2B. We submit that the difference arose due to "
    "invoices of March 2023 that were reported by our suppliers in April 2023. The credit "
    "has since been reconciled and no excess credit has been retained by us.",

    "Observation 2 — Reverse Charge Mechanism: It is observed that GST under reverse charge "
    "on legal fees and goods transport agency services was not discharged for the months of "
    "July and August 2022. We accept this inadvertent omission and have paid the tax of "
    "Rs. 62,300 along with applicable interest through DRC-03 dated 12.05.2023.",

    "Observation 3 — Place of Supply: The department contends that certain supplies treated "
    "by us as intra-State should have been treated as inter-State. We respectfully disagree, "
    "as the place of supply for these services is determined by the location of the recipient, "
    "which is within the same State, and we have correctly charged CGST and SGST.",

    "Observation 4 — E-way Bill: For three consignments, the e-way bill value did not match "
    "the tax invoice value due to a clerical data-entry error. The goods were nonetheless "
    "accompanied by valid tax invoices and there was no intent to evade tax. We request that "
    "no penalty be levied as the discrepancy is procedural in nature.",

    "Observation 5 — Refund: Our refund claim of Rs. 2,10,000 on account of inverted duty "
    "structure was partially rejected. We submit the recomputed statement and supporting "
    "invoices and pray that the balance refund be sanctioned with interest for the delayed period.",

    "In light of the submissions above and the documentary evidence enclosed, we request that "
    "the audit observations be dropped to the extent explained, and that any admitted liability "
    "already discharged be appropriated accordingly. We undertake to extend full cooperation "
    "for any further verification.",
]


def _text_pdf():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "sample_audit_response.pdf"
    ss = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(out), pagesize=A4,
                            leftMargin=20 * mm, rightMargin=20 * mm,
                            topMargin=20 * mm, bottomMargin=20 * mm)
    story = [Paragraph(f"<b>{TITLE}</b>", ss["Title"]), Spacer(1, 10)]
    for p in PARAS:
        story.append(Paragraph(p, ss["BodyText"]))
        story.append(Spacer(1, 8))
    doc.build(story)
    print(f"wrote {out}")
    return out


def _scanned_pdf():
    """Render the text to an image, then wrap the image in a PDF (no text layer)."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception as exc:
        print(f"skip scanned sample (Pillow missing): {exc}")
        return None

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "sample_audit_response_scanned.pdf"
    W, H = 1654, 2339  # ~200 DPI A4
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 26)
        bold = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 30)
    except Exception:
        font = ImageFont.load_default()
        bold = font

    import textwrap
    y = 90
    for line in textwrap.wrap(TITLE, 70):
        d.text((90, y), line, fill="black", font=bold)
        y += 40
    y += 20
    for p in PARAS:
        for line in textwrap.wrap(p, 86):
            d.text((90, y), line, fill="black", font=font)
            y += 34
        y += 22

    img.save(str(out), "PDF", resolution=200.0)
    print(f"wrote {out} (image-only, OCR path)")
    return out


if __name__ == "__main__":
    _text_pdf()
    _scanned_pdf()
