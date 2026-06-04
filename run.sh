#!/usr/bin/env bash
# Start backend (FastAPI) + frontend (Next.js) together. Ctrl-C stops both.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cd "$ROOT/backend"
source .venv/bin/activate
uvicorn app.main:app --port 8000 --reload &
BACK=$!

cd "$ROOT/frontend"
npm run dev &
FRONT=$!

trap 'kill $BACK $FRONT 2>/dev/null || true' INT TERM
echo "Backend  -> http://localhost:8000  (docs: /docs)"
echo "Frontend -> http://localhost:3000"
wait
