"""CLI: ingest the GST PDF(s) into SQLite as a section tree (BM25 index)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.rag.ingest import ingest_pdfs  # noqa: E402

if __name__ == "__main__":
    paths = sys.argv[1:] or None
    print("Ingesting GST PDF(s) into section tree...")
    result = ingest_pdfs(paths, summarize=True)
    print(result)
