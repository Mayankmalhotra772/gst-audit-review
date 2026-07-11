"""FTS5 lexical leg — denoised OR-bag query (V1 eval-proven hygiene: strip
rupee amounts + FY years whose digit fragments collide with section numbers;
preserve slash instrument numbers; boost legal collocations as phrases).
V2 FTS also matches enrichment columns (summary, keywords, questions)."""
from __future__ import annotations

import re

from ..db import get_conn

_AMOUNT_RE = re.compile(r"(?:₹|\brs\.?)\s*[\d,]+(?:\.\d+)?|\b\d{1,3}(?:,\d{2,3})+\b", re.I)
_FY_RE = re.compile(r"\b(?:19|20)\d{2}\s*[-/]\s*\d{2,4}\b")
_YEAR_RE = re.compile(r"(?<![\d/])(?:19|20)\d{2}(?![\d/])")
_STOP = {
    "the", "of", "and", "to", "in", "is", "for", "on", "by", "with", "as", "that",
    "it", "an", "be", "this", "are", "was", "were", "has", "have", "had", "not",
    "no", "which", "at", "from", "its", "their", "such", "any", "all", "been",
    "being", "but", "if", "into", "than", "then", "there", "these", "those",
    "they", "we", "our", "you", "your", "he", "she", "his", "her", "or", "shall",
    "will", "would", "may", "can", "also", "under", "upon",
}
_PHRASES = (
    "personal hearing", "reverse charge", "inverted duty", "show cause",
    "input tax credit", "electronic credit ledger", "electronic cash ledger",
    "e-way bill", "place of supply", "time of supply", "advance ruling",
    "reasonable opportunity", "natural justice", "provisional attachment",
    "best judgment", "composition scheme", "anti-profiteering", "casual taxable",
)


def fts_query(text: str) -> str:
    text = text.lower()
    text = _AMOUNT_RE.sub(" ", text)
    text = _FY_RE.sub(" ", text)
    text = _YEAR_RE.sub(" ", text)
    tokens = re.findall(r"[a-z0-9]+", text)
    tokens = [t for t in tokens
              if (len(t) > 1 or t.isdigit()) and t not in _STOP
              and not (t.isdigit() and len(t) >= 4)]
    if not tokens:
        return ""
    q = " OR ".join(f'"{t}"' for t in tokens)
    phr = [p for p in _PHRASES if p in text]
    if phr:
        q += " OR " + " OR ".join(f'"{p}"' for p in phr)
    return q


def search(query: str, limit: int) -> list[tuple[int, float]]:
    match = fts_query(query)
    if not match:
        return []
    with get_conn() as conn:
        try:
            rows = conn.execute(
                "SELECT rowid, bm25(chunks_fts) s FROM chunks_fts"
                " WHERE chunks_fts MATCH ? ORDER BY s LIMIT ?",
                (match, limit)).fetchall()
        except Exception as exc:
            print(f"[fts] search failed: {exc}")
            return []
    return [(int(r["rowid"]), -float(r["s"])) for r in rows]
