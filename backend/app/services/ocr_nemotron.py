import base64
import io
import requests
from PIL import Image

import os

OCR_URL = os.getenv("NEMOTRON_OCR_URL", "http://localhost:9002/ocr")

def _b64_jpeg(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode()

def ocr_image(img: Image.Image) -> str:
    """Sends a page image to the local SSH-tunnelled Nemotron-OCR-v2 service."""
    b64 = _b64_jpeg(img)
    resp = requests.post(
        OCR_URL,
        json={"image_b64": b64, "merge_level": "paragraph"},
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json().get("text", "")
