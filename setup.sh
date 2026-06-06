#!/usr/bin/env bash
# One-shot macOS setup for the GST Audit Review MVP.
# Installs system deps (Homebrew), Python venv + packages, and Node packages.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY=python3.12
BLUE='\033[1;34m'; GREEN='\033[1;32m'; YELLOW='\033[1;33m'; NC='\033[0m'
step() { echo -e "\n${BLUE}==>${NC} $1"; }

# ---------------------------------------------------------------- Homebrew deps
step "Checking Homebrew"
if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew not found. Install from https://brew.sh then re-run." ; exit 1
fi

step "Installing system dependencies (python@3.12, tesseract, poppler)"
brew list python@3.12 >/dev/null 2>&1 || brew install python@3.12
brew list tesseract   >/dev/null 2>&1 || brew install tesseract
brew list poppler     >/dev/null 2>&1 || brew install poppler

if ! command -v $PY >/dev/null 2>&1; then
  PY="$(brew --prefix python@3.12)/bin/python3.12"
fi
echo -e "${GREEN}Using Python:${NC} $($PY --version)"

# --------------------------------------------------------------------- Backend
step "Setting up Python backend (venv + requirements)"
cd "$ROOT/backend"
[ -d .venv ] || $PY -m venv .venv
.venv/bin/pip install --upgrade pip wheel >/dev/null
.venv/bin/pip install -r requirements.txt
[ -f .env ] || cp .env.example .env

step "Generating sample audit-response PDFs"
.venv/bin/python scripts/make_sample_pdfs.py

step "Indexing dataset into SQLite (hybrid: FTS5 + sqlite-vec embeddings)"
# Fast first-time index: skip LLM summaries (they need SUMMARIZER_* in .env).
# Add them later with:  .venv/bin/python scripts/ingest_gst.py --summaries-only
.venv/bin/python scripts/ingest_gst.py --no-summary

# -------------------------------------------------------------------- Frontend
step "Installing Next.js frontend dependencies"
cd "$ROOT/frontend"
[ -f .env.local ] || cp .env.local.example .env.local
npm install

echo -e "\n${GREEN}Setup complete.${NC}"
echo -e "${YELLOW}Run it with two terminals (or ./run.sh):${NC}"
echo "  1) cd backend && .venv/bin/uvicorn app.main:app --port 8000 --reload"
echo "  2) cd frontend && npm run dev"
echo "  Open http://localhost:3000"
