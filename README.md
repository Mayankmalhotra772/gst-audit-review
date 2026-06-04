# GST Audit-Response Review — Local MVP

An offline-first MVP for reviewing GST audit-response documents. Upload an audit
response PDF, extract and segment it into paragraphs, generate **RAG-grounded
review remarks** from your own GST regulation PDF, edit/accept each remark, and
export a final reviewed PDF.

- **LLM (remarks):** Groq Cloud — `llama-3.3-70b-versatile`
- **RAG retrieval:** ChromaDB + local `all-MiniLM-L6-v2` embeddings (offline after first download)
- **OCR:** Tesseract (scanned PDFs) + pdfplumber (text PDFs)
- **Export:** ReportLab
- **Knowledge base:** *your* `GST-Acts-and-Rules-Bare-Law-11-04-2025.pdf` — no synthetic GST data is generated

> The only sample data created is mock **audit-response** PDFs (to test OCR,
> segmentation, RAG and the approval flow). GST law itself comes solely from your PDF.

---

## Stack

| Layer        | Tech |
|--------------|------|
| Frontend     | Next.js 15, TypeScript, Tailwind CSS, shadcn-style UI, TanStack Table, Framer Motion, Lucide |
| Backend      | FastAPI, Uvicorn |
| RAG          | ChromaDB, Groq SDK |
| PDF / OCR    | pdfplumber, pdf2image, pytesseract, ReportLab |
| Persistence  | SQLite + filesystem (`backend/data/`) |

---

## Prerequisites (macOS)

- [Homebrew](https://brew.sh)
- Node.js 18+ (already present if `node -v` works)
- A Groq API key (already placed in `backend/.env` for this build)

`setup.sh` installs the rest: `python@3.12`, `tesseract`, `poppler`.

---

## Quick start

```bash
# 1. Install everything (system deps, Python venv, Node deps, sample PDFs, GST index)
./setup.sh

# 2. Run backend + frontend together
./run.sh
# Backend  -> http://localhost:8000  (Swagger at /docs)
# Frontend -> http://localhost:3000
```

Then open **http://localhost:3000** and:

1. Confirm the sidebar shows **GST Knowledge Base → N chunks** (run *Index* if not).
2. Drag a sample PDF from `backend/data/samples/` onto the upload zone:
   - `sample_audit_response.pdf` — normal text PDF
   - `sample_audit_response_scanned.pdf` — image-only PDF (exercises OCR)
3. Remarks generate automatically. Edit any remark (auto-saves), then **Accept** each row.
4. **Submit** unlocks once every paragraph is accepted → a final reviewed PDF is generated and downloadable.

### Manual run (two terminals)

```bash
# Terminal 1 — backend
cd backend && source .venv/bin/activate
uvicorn app.main:app --port 8000 --reload

# Terminal 2 — frontend
cd frontend && npm run dev
```

---

## How it works

```
PDF upload ─► extract (pdfplumber │ Tesseract OCR fallback)
          ─► segment into paragraphs
          ─► per paragraph: retrieve top-k GST chunks from ChromaDB
          ─► Groq (Llama 3.3 70B) writes a grounded remark + cites a section/rule
          ─► auditor edits / accepts each row
          ─► all accepted ► Submit ► ReportLab reviewed PDF
```

Every upload, generation, edit, accept and submit is written to an **audit trail**
(`audit_events` table, viewable at `GET /api/documents/{id}/audit`).

---

## Configuration — `backend/.env`

| Key | Default | Notes |
|-----|---------|-------|
| `GROQ_API_KEY` | *(set)* | Groq cloud key |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | remark LLM |
| `EMBED_MODEL` | `all-MiniLM-L6-v2` | local embedding model |
| `GST_PDF` | `../GST-Acts-and-Rules-Bare-Law-11-04-2025.pdf` | your knowledge base |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `900` / `150` | RAG chunking |
| `TOP_K` | `4` | retrieved chunks per paragraph |

Re-index after changing the GST PDF or chunk params:

```bash
cd backend && source .venv/bin/activate
python scripts/ingest_gst.py            # default GST PDF
python scripts/ingest_gst.py path/to/another_gst.pdf   # extra PDFs
```

---

## Key API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/rag/ingest` | index GST PDF(s) into ChromaDB |
| `GET`  | `/api/rag/search?q=` | inspect retrieval |
| `POST` | `/api/documents` | upload + extract + segment |
| `POST` | `/api/documents/{id}/generate` | generate remarks for all paragraphs |
| `PATCH`| `/api/paragraphs/{id}` | edit remark/reference (auto-save) |
| `POST` | `/api/paragraphs/{id}/accept` | accept a paragraph |
| `POST` | `/api/paragraphs/{id}/regenerate` | regenerate one remark |
| `POST` | `/api/documents/{id}/submit` | finalize → reviewed PDF |
| `GET`  | `/api/documents/{id}/export` | download reviewed PDF |
| `GET`  | `/api/documents/{id}/audit` | audit trail |

---

## Features delivered

- PDF upload (drag & drop) with text extraction + automatic OCR fallback
- Paragraph segmentation
- 5-column review table: original · AI remark · GST reference · status · actions
- RAG-grounded remark generation citing the most relevant GST section/rule/circular
- Editable remarks with debounced **auto-save**
- Per-row **Accept** / Reopen / Regenerate
- **Submit disabled until every paragraph is accepted**
- Final reviewed PDF export (ReportLab)
- Progress tracker (total / approved / pending), search within paragraphs, audit trail
- Premium dashboard UI: dark/light mode, animations, loading skeletons, empty states, toasts

---

## Notes & limitations

- **All LLM generation uses Groq Cloud (`llama-3.3-70b-versatile`).** No local LLM,
  no Ollama — retrieval, embeddings and OCR run locally; only remark generation calls out.
- Embeddings use a small local **sentence-embedding** model (`all-MiniLM-L6-v2`, ~80 MB
  ONNX) — this is an embedding model, **not an LLM**. Groq has no embeddings API, so RAG
  retrieval needs a local embedder. Downloaded once on first `ingest`, offline thereafter.
- Data lives under `backend/data/` (SQLite db, uploads, chroma, exports). Delete it to reset.
