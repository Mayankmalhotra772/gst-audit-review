#!/usr/bin/env bash
#
# One-command demo launcher. Opens a tmux session with windows:
#   frontend   - builds the Next.js static export (backend then serves it)
#   backend    - uvicorn: OCR API + static UI + Nemotron (loads here) + basic auth
#   cloudflared- public https tunnel -> gives a domain with a login page
#
# Nemotron OCR runs *inside* the backend process (NemotronOCRV2 on import), so it
# needs no separate window. Login for the tunnel: admin / DEMO_2026.
#
# Usage:  ./start.sh            (attaches to the session)
#         PORT=9001 ./start.sh  (override port; default 9000)
#         tmux kill-session -t ocr-demo   (stop everything)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
SESSION="ocr-demo"
PORT="${PORT:-9000}"
DEMO_USER="${DEMO_USER:-admin}"
DEMO_PASS="${DEMO_PASS:-DEMO_2026}"

# Optional python venv on the H100 server (has torch + nemotron_ocr). Auto-sourced
# if present; override with OCR_VENV=/path. Falls back to system python locally.
OCR_VENV="${OCR_VENV:-/workspace/IITH_GST/Subbareddy/mayank/ocr_env}"
PYACT=""
if [ -f "$OCR_VENV/bin/activate" ]; then
  PYACT="source '$OCR_VENV/bin/activate'; uv pip install -q python-multipart fastapi uvicorn pdf2image; "
fi

command -v tmux >/dev/null || { echo "ERROR: tmux not installed"; exit 1; }
command -v cloudflared >/dev/null || echo "WARN: cloudflared not found — the tunnel window will fail. Install it first."

if tmux has-session -t "$SESSION" 2>/dev/null; then
  echo "Session '$SESSION' already running."
  echo "  attach: tmux attach -t $SESSION"
  echo "  stop:   tmux kill-session -t $SESSION"
  exit 0
fi

# 1) frontend: build static export (empty NEXT_PUBLIC_OCR_API -> same-origin /api).
tmux new-session -d -s "$SESSION" -n frontend -c "$ROOT/frontend" \
  "npm install && NEXT_PUBLIC_OCR_API= npm run build \
   && echo '=== frontend built -> served by backend on :$PORT ===' ; exec \$SHELL"

# 2) backend: wait for the build, then serve API + UI + Nemotron with basic auth.
tmux new-window -t "$SESSION" -n backend -c "$ROOT/backend" \
  "${PYACT}until [ -d '$ROOT/frontend/out' ]; do echo 'waiting for frontend build...'; sleep 3; done; \
   DEMO_AUTH=1 DEMO_USER='$DEMO_USER' DEMO_PASS='$DEMO_PASS' \
   python -m uvicorn main:app --host 0.0.0.0 --port $PORT ; exec \$SHELL"

# 3) cloudflared: wait for backend health, then open the public tunnel + print login.
tmux new-window -t "$SESSION" -n cloudflared -c "$ROOT" \
  "until curl -sf http://localhost:$PORT/health >/dev/null 2>&1; do echo 'waiting for backend...'; sleep 3; done; \
   echo '======================================='; \
   echo ' Tunnel starting — look for the trycloudflare.com URL below'; \
   echo \" Login:  $DEMO_USER / $DEMO_PASS\"; \
   echo '======================================='; \
   cloudflared tunnel --url http://localhost:$PORT ; exec \$SHELL"

tmux select-window -t "$SESSION:backend"

echo "Started tmux session '$SESSION' (port $PORT)."
echo "  windows: frontend | backend | cloudflared"
echo "  login:   $DEMO_USER / $DEMO_PASS"
echo "  stop:    tmux kill-session -t $SESSION"
echo
# Attach if we're in an interactive terminal.
[ -t 1 ] && exec tmux attach -t "$SESSION"
echo "Not a TTY — attach manually: tmux attach -t $SESSION"
