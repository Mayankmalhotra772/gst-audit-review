"""CLI: ingest the supplied GST PDF(s) into ChromaDB."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.rag.ingest import ingest_pdfs  # noqa: E402

if __name__ == "__main__":
    paths = sys.argv[1:] or None
    print("Ingesting GST PDF(s)... (first run downloads the embedding model)")
    result = ingest_pdfs(paths)
    print(result)
