"""NVIDIA NeMo Retriever OCR (hosted NIM) — layout/column-aware text extraction.

Sends a page image to the hosted endpoint and reconstructs reading order from
the returned bounding boxes (handles 1- and 2-column layouts).
"""
from __future__ import annotations

import base64
import io

import requests

from ..config import settings


def _b64_jpeg(img) -> str:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=82)
    return base64.b64encode(buf.getvalue()).decode()


def ocr_image(img) -> str:
    """OCR a single PIL image via the NVIDIA hosted endpoint. Raises on failure
    so the caller can fall back to Tesseract."""
    b64 = _b64_jpeg(img)
    resp = requests.post(
        settings.nvidia_ocr_url,
        headers={
            "Authorization": f"Bearer {settings.nvidia_api_key}",
            "Accept": "application/json",
        },
        json={"input": [{"type": "image_url", "url": f"data:image/jpeg;base64,{b64}"}]},
        timeout=120,
    )
    resp.raise_for_status()
    data = resp.json().get("data", [])
    if not data:
        return ""
    return _reconstruct(data[0].get("text_detections", []))


def _reconstruct(detections: list[dict]) -> str:
    """Order detected text blocks into human reading order using normalized
    bounding boxes. Full-width lines first, then left column, then right column
    for 2-column pages; plain top-to-bottom for single-column pages."""
    rows = []
    for d in detections:
        text = (d.get("text_prediction", {}).get("text") or "").strip()
        if not text:
            continue
        pts = d.get("bounding_box", {}).get("points", [])
        if not pts:
            continue
        xs = [p["x"] for p in pts]
        ys = [p["y"] for p in pts]
        rows.append({
            "t": text,
            "cx": sum(xs) / len(xs),
            "top": min(ys),
            "w": max(xs) - min(xs),
        })
    if not rows:
        return ""

    body = [r for r in rows if r["w"] <= 0.55]
    left = sum(1 for r in body if r["cx"] < 0.45)
    right = sum(1 for r in body if r["cx"] > 0.55)
    two_col = left >= 3 and right >= 3

    if two_col:
        full = sorted((r for r in rows if r["w"] > 0.6), key=lambda r: r["top"])
        col_l = sorted((r for r in rows if r["w"] <= 0.6 and r["cx"] < 0.5), key=lambda r: r["top"])
        col_r = sorted((r for r in rows if r["w"] <= 0.6 and r["cx"] >= 0.5), key=lambda r: r["top"])
        ordered = full + col_l + col_r
    else:
        ordered = sorted(rows, key=lambda r: (round(r["top"], 3), r["cx"]))

    return "\n".join(r["t"] for r in ordered)
