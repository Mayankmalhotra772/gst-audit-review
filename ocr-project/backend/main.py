import base64
import os
import secrets
import shutil
from pathlib import Path
from typing import List

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from pydantic import BaseModel
from PIL import Image
from pdf2image import convert_from_path

# Nemotron loads onto GPU. On a machine without it (local Mac), fall back to mock.
try:
    from nemotron_ocr.inference.pipeline_v2 import NemotronOCRV2

    ocr_engine = NemotronOCRV2()
except Exception as e:  # ImportError, or CUDA/model init failure
    print(f"[Warning] NemotronOCRV2 unavailable ({e}). Running in mock mode.")
    ocr_engine = None

app = FastAPI(title="Nemotron OCR Viewer")

# Frontend is served from Cloudflare Pages (different origin) -> allow CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["POST", "GET"],
    allow_headers=["*"],
)

# HTTP Basic auth for the tunneled demo. Off by default; start.sh sets DEMO_AUTH=1.
# Gates everything (API + static UI) except /health, so the tunnel shows a login.
DEMO_AUTH = os.getenv("DEMO_AUTH") == "1"
DEMO_USER = os.getenv("DEMO_USER", "admin")
DEMO_PASS = os.getenv("DEMO_PASS", "DEMO_2026")


@app.middleware("http")
async def basic_auth(request, call_next):
    if DEMO_AUTH and request.url.path != "/health":
        header = request.headers.get("authorization", "")
        ok = False
        if header.startswith("Basic "):
            try:
                user, _, pw = base64.b64decode(header[6:]).decode().partition(":")
                ok = secrets.compare_digest(user, DEMO_USER) and secrets.compare_digest(pw, DEMO_PASS)
            except Exception:
                ok = False
        if not ok:
            return Response(
                "Authentication required",
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="Nemotron OCR Demo"'},
            )
    return await call_next(request)

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

ALLOWED_EXT = {".pdf", ".png", ".jpg", ".jpeg"}


class OCRLine(BaseModel):
    text: str
    confidence: float
    left: float
    upper: float
    right: float
    lower: float


class OCRPage(BaseModel):
    page_num: int
    width: int          # source pixel dims -> lets frontend scale bboxes
    height: int
    image_base64: str
    lines: List[OCRLine]
    full_text: str      # reading-order text for copy / display


class OCRResponse(BaseModel):
    filename: str
    pages: List[OCRPage]


def _s(val) -> str:
    """numpy np.str_ / scalar -> plain str."""
    return str(val.item()) if hasattr(val, "item") else str(val)


def run_ocr(image_path: Path) -> List[OCRLine]:
    if ocr_engine is None:
        return [
            OCRLine(text="MOCK MODE: Nemotron OCR not installed here.", confidence=1.0,
                    left=20, upper=20, right=400, lower=50),
            OCRLine(text="Run on the H100 server for real extraction.", confidence=0.95,
                    left=20, upper=60, right=400, lower=90),
        ]
    lines: List[OCRLine] = []
    for p in ocr_engine(str(image_path)):
        try:
            lines.append(OCRLine(
                text=_s(p.get("text", "")),
                confidence=float(p.get("confidence", 0.0)),
                left=float(p.get("left", 0.0)),
                upper=float(p.get("upper", 0.0)),
                right=float(p.get("right", 0.0)),
                lower=float(p.get("lower", 0.0)),
            ))
        except Exception as e:
            print(f"[Error] parsing OCR line: {e}")
    return lines


def _page_from_image(image_path: Path, page_num: int) -> OCRPage:
    lines = run_ocr(image_path)
    with Image.open(image_path) as im:
        w, h = im.size
    b64 = base64.b64encode(image_path.read_bytes()).decode("utf-8")
    return OCRPage(
        page_num=page_num, width=w, height=h, image_base64=b64,
        lines=lines, full_text="\n".join(l.text for l in lines),
    )


@app.get("/health")
def health():
    return {"status": "ok", "engine": "nemotron" if ocr_engine else "mock"}


@app.post("/api/ocr", response_model=OCRResponse)
async def upload_and_ocr(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(400, "Invalid filename")
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(400, "Unsupported format. Upload PDF or PNG/JPG.")

    temp_file = UPLOAD_DIR / file.filename
    with temp_file.open("wb") as buf:
        shutil.copyfileobj(file.file, buf)

    pages: List[OCRPage] = []
    try:
        if ext == ".pdf":
            for idx, img in enumerate(convert_from_path(str(temp_file), dpi=200)):
                page_path = UPLOAD_DIR / f"{temp_file.stem}_p{idx + 1}.png"
                img.save(str(page_path), "PNG")
                pages.append(_page_from_image(page_path, idx + 1))
                page_path.unlink(missing_ok=True)
        else:
            pages.append(_page_from_image(temp_file, 1))
    except Exception as e:
        raise HTTPException(500, f"Failed to process file: {e}")
    finally:
        temp_file.unlink(missing_ok=True)

    return OCRResponse(filename=file.filename, pages=pages)


# Serve the built Next.js static export (frontend/out) at "/" so one origin/tunnel
# hosts both UI and API. Mounted last -> /api and /health match first. No-op if unbuilt.
FRONTEND_OUT = BASE_DIR / "frontend" / "out"
if FRONTEND_OUT.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_OUT), html=True), name="frontend")
