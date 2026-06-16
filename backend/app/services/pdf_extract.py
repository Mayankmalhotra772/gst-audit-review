"""Extract text from a PDF. Direct text first; OCR fallback (NVIDIA or Tesseract)
for scanned or mashed (e.g. multi-column) pages."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pdfplumber

from ..config import settings


@dataclass
class ExtractResult:
    text: str
    method: str  # "text", "ocr", or "mixed"
    page_count: int


# A page yielding fewer than this many chars is treated as scanned -> OCR it.
MIN_CHARS_PER_PAGE = 40
# A page whose longest "word" exceeds this is a mashed text layer (e.g. a
# 2-column PDF whose columns merged with lost spaces) -> re-OCR it for layout.
MAX_TOKEN_LEN = 45


def _is_bad_text(txt: str) -> bool:
    """True if the page text looks too sparse or mashed to trust."""
    if len(txt) < MIN_CHARS_PER_PAGE:
        return True
    tokens = txt.split()
    if not tokens:
        return True
    return max(len(t) for t in tokens) > MAX_TOKEN_LEN


def _ocr_pages(pdf_path: Path, page_indexes: list[int]) -> dict[int, str]:
    """OCR the given 0-based page indexes using the configured provider
    (NVIDIA hosted, local Nemotron, falling back to local Tesseract). Imports are local so the
    app still runs for text PDFs even if poppler/tesseract are missing."""
    from pdf2image import convert_from_path

    use_nemotron = settings.ocr_provider == "nemotron"
    use_nvidia = (settings.ocr_provider == "nvidia" or use_nemotron) and settings.nvidia_api_key
    dpi = settings.ocr_dpi if (settings.ocr_provider == "nvidia" or use_nemotron) else 300

    out: dict[int, str] = {}
    for i in page_indexes:
        images = convert_from_path(str(pdf_path), dpi=dpi, first_page=i + 1, last_page=i + 1)
        if not images:
            continue
        img = images[0]
        
        # 1. Try local GPU Nemotron OCR (if configured)
        if use_nemotron:
            try:
                from .ocr_nemotron import ocr_image as nemotron_ocr
                out[i] = nemotron_ocr(img)
                continue
            except Exception as exc:
                print(f"[pdf_extract] Nemotron OCR failed on page {i + 1}, "
                      f"attempting fallback: {exc}")
        
        # 2. Try NVIDIA API (either directly selected, or as a fallback for Nemotron)
        if use_nvidia:
            try:
                from .ocr_nvidia import ocr_image as nvidia_ocr
                out[i] = nvidia_ocr(img)
                continue
            except Exception as exc:
                print(f"[pdf_extract] NVIDIA OCR failed on page {i + 1}, "
                      f"falling back to Tesseract: {exc}")
                      
        # 3. Last resort fallback to local offline Tesseract
        import pytesseract
        out[i] = pytesseract.image_to_string(img, lang="eng")
    return out


def extract_pdf(pdf_path: str | Path) -> ExtractResult:
    pdf_path = Path(pdf_path)
    page_texts: list[str] = []
    scanned_pages: list[int] = []

    with pdfplumber.open(str(pdf_path)) as pdf:
        for i, page in enumerate(pdf.pages):
            txt = (page.extract_text() or "").strip()
            page_texts.append(txt)
            if _is_bad_text(txt):
                scanned_pages.append(i)

    used_ocr = False
    if scanned_pages:
        try:
            ocr_map = _ocr_pages(pdf_path, scanned_pages)
            for i, txt in ocr_map.items():
                if txt.strip():
                    page_texts[i] = txt.strip()
                    used_ocr = True
        except Exception as exc:  # poppler/tesseract not installed, etc.
            # Keep going with whatever text we have rather than failing the upload.
            print(f"[pdf_extract] OCR skipped: {exc}")

    full = "\n\n".join(t for t in page_texts if t.strip())
    full = _normalize(full)

    has_text = any(len(t) >= MIN_CHARS_PER_PAGE for t in page_texts)
    if used_ocr and has_text:
        method = "mixed"
    elif used_ocr:
        method = "ocr"
    else:
        method = "text"

    return ExtractResult(text=full, method=method, page_count=len(page_texts))


def _normalize(text: str) -> str:
    # de-hyphenate words split across line breaks
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    # collapse hard-wrapped single newlines into spaces, keep blank lines as breaks
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
