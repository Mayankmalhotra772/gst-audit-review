import os
import shutil
import base64
from pathlib import Path
from typing import List
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from pdf2image import convert_from_path

# Local import from the active python environment
try:
    from nemotron_ocr.inference.pipeline_v2 import NemotronOCRV2
    ocr_engine = NemotronOCRV2()
except ImportError:
    print("[Warning] Could not import NemotronOCRV2. Running in mock mode.")
    ocr_engine = None

app = FastAPI(title="Nemotron OCR Viewer")

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "frontend"
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class OCRLine(BaseModel):
    text: str
    confidence: float
    left: float
    upper: float
    right: float
    lower: float


class OCRPage(BaseModel):
    page_num: int
    image_base64: str
    lines: List[OCRLine]


class OCRResponse(BaseModel):
    filename: str
    pages: List[OCRPage]


def numpy_to_str(val) -> str:
    """Helper to convert numpy np.str_ wrappers to regular strings."""
    if hasattr(val, "item"):
        return str(val.item())
    return str(val)


def run_ocr_on_file(file_path: Path) -> List[OCRLine]:
    """Runs the local Nemotron OCR engine on a single image file."""
    if not ocr_engine:
        # Mock mode fallback for local Mac runs
        return [
            OCRLine(text="MOCK MODE: Nemotron OCR not installed on this system", confidence=1.0, left=0.1, upper=0.1, right=0.9, lower=0.15),
            OCRLine(text="Please run on the server to use the real H100 pipeline", confidence=0.95, left=0.1, upper=0.2, right=0.9, lower=0.25)
        ]
    
    results = []
    # Run the native pipeline
    for p in ocr_engine(str(file_path)):
        try:
            # Safely handle the structure returned by NemotronOCRV2
            text_val = numpy_to_str(p.get("text", ""))
            results.append(OCRLine(
                text=text_val,
                confidence=float(p.get("confidence", 0.0)),
                left=float(p.get("left", 0.0)),
                upper=float(p.get("upper", 0.0)),
                right=float(p.get("right", 0.0)),
                lower=float(p.get("lower", 0.0))
            ))
        except Exception as e:
            print(f"[Error] Parsing OCR line item: {e}")
            
    return results


@app.post("/api/ocr", response_model=OCRResponse)
async def upload_and_ocr(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
        
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in [".pdf", ".png", ".jpg", ".jpeg"]:
        raise HTTPException(status_code=400, detail="Unsupported file format. Please upload PDF or image (PNG/JPG).")
        
    # Save file to temp upload location
    temp_file = UPLOAD_DIR / file.filename
    with temp_file.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    pages_data = []
    
    try:
        if file_ext == ".pdf":
            # Convert PDF pages to high-quality images
            images = convert_from_path(str(temp_file), dpi=200)
            for idx, img in enumerate(images):
                page_num = idx + 1
                page_img_path = UPLOAD_DIR / f"{temp_file.stem}_page_{page_num}.png"
                img.save(str(page_img_path), "PNG")
                
                # Run OCR
                lines = run_ocr_on_file(page_img_path)
                
                # Read image to base64
                with page_img_path.open("rb") as f:
                    b64_data = base64.b64encode(f.read()).decode("utf-8")
                    
                pages_data.append(OCRPage(
                    page_num=page_num,
                    image_base64=b64_data,
                    lines=lines
                ))
                
                # Cleanup temp page image
                if page_img_path.exists():
                    page_img_path.unlink()
        else:
            # Process single image directly
            lines = run_ocr_on_file(temp_file)
            with temp_file.open("rb") as f:
                b64_data = base64.b64encode(f.read()).decode("utf-8")
                
            pages_data.append(OCRPage(
                page_num=1,
                image_base64=b64_data,
                lines=lines
            ))
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process file: {str(e)}")
    finally:
        # Cleanup uploaded source file
        if temp_file.exists():
            temp_file.unlink()
            
    return OCRResponse(filename=file.filename, pages=pages_data)


@app.get("/", response_class=HTMLResponse)
async def serve_ui():
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found")
    with index_file.open("r", encoding="utf-8") as f:
        return f.read()
