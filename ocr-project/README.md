# Nemotron OCR Viewer

Reads text from scanned PDFs / images with NVIDIA **Nemotron OCR v2** and shows
the extraction **side-by-side** with the original source (hover a text line to
highlight its box on the image).

```
ocr-project/
├── backend/     FastAPI wrapper around NemotronOCRV2 — runs on the H100 server
├── frontend/    Next.js 15 static app — deploys to Cloudflare Pages
└── ocr_samples/ test PDFs + images
```

The OCR model needs a GPU, so it **cannot** run on Cloudflare. Split deployment:
**backend on the H100 server**, **frontend on Cloudflare Pages** calling it over
the network.

## Backend (H100 server — iit-hyderabad)

Env: `/workspace/IITH_GST/Subbareddy/mayank/ocr_env` (uv, py3.12, H100 96GB),
already has `torch`, `nemotron_ocr`, `pdf2image`. Needs system `poppler-utils`.

```bash
cd backend
pip install -r requirements.txt        # fastapi/uvicorn/pillow (skip if present)
./run.sh                                # uvicorn on 0.0.0.0:8000
```

Endpoints: `POST /api/ocr` (multipart `file=` → JSON pages w/ image + lines +
`full_text` + bbox), `GET /health`. Without a GPU it auto-falls back to **mock
mode** so you can test the wiring on a laptop.

Expose it publicly for Cloudflare to reach — e.g. `cloudflared tunnel --url
http://localhost:8000` — and note the URL.

## Frontend (Cloudflare Pages)

```bash
cd frontend
npm install
NEXT_PUBLIC_OCR_API="https://<your-backend-url>" npm run build   # -> out/
```

Deploy the static `out/`:

```bash
npx wrangler pages deploy out --project-name ocr-viewer
```

Or in the Cloudflare dashboard: connect the repo, build command `npm run build`,
output dir `out`, and set env var `NEXT_PUBLIC_OCR_API` to the backend URL.

Local dev: `npm run dev` (defaults `NEXT_PUBLIC_OCR_API` to `http://localhost:8000`).

## Notes

- Bounding boxes are Nemotron pixel coords; the frontend scales them to the
  rendered image via the page `width`/`height` the backend returns.
- `merge_level` (word/sentence/paragraph) can be passed to the engine in
  `backend/main.py:run_ocr` if you want finer/coarser grouping.
