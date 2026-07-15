#!/usr/bin/env bash
# Server: /workspace/IITH_GST/Subbareddy/mayank/ocr_env (uv, py3.12, H100)
# Needs system poppler-utils for pdf2image.
set -e
cd "$(dirname "$0")"
exec uvicorn main:app --host 0.0.0.0 --port 8000
