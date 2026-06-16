"""SQLite FTS5 lexical index (BM25) — replaces the in-RAM rank_bm25.

External-content FTS5 over gst_sections; on-disk, scales to millions of rows,
and excels at the exact statutory references legal text depends on (DESIGN.md §4).
"""
from __future__ import annotations

import re

from ...db import get_conn


# A2 (query hygiene): the raw audit paragraph is otherwise reduced to an OR-bag
# of EVERY alphanumeric token. Two noise classes mislead BM25 because they carry
# the same IDF as a real statutory token:
#  - rupee amounts ("3,17,905" -> "3","17","905": the "17" collides with S.17);
#  - dates / FY years ("2021-22", "2017"): high-frequency, non-discriminative.
# Statutory section/rule numbers are 1-3 digits (+ optional letter); instrument
# numbers embed a slash ("13/2020", "2/2022-2023") and must be preserved.
_AMOUNT_RE = re.compile(r"(?:₹|\brs\.?)\s*[\d,]+(?:\.\d+)?|\b\d{1,3}(?:,\d{2,3})+\b", re.I)
_FY_RE = re.compile(r"\b(?:19|20)\d{2}\s*[-/]\s*\d{2,4}\b")     # 2021-22, 2017/2018
_YEAR_RE = re.compile(r"(?<![\d/])(?:19|20)\d{2}(?![\d/])")     # standalone year, NOT 13/2020
# Generic English function words — near-zero IDF, pure OR-bag noise. Deliberately
# NO domain nouns (tax/credit/input/supply are signal and stay).
_STOP = {
    "the", "of", "and", "to", "in", "is", "for", "on", "by", "with", "as", "that",
    "it", "an", "be", "this", "are", "was", "were", "has", "have", "had", "not",
    "no", "which", "at", "from", "its", "their", "such", "any", "all", "been",
    "being", "but", "if", "into", "than", "then", "there", "these", "those",
    "they", "we", "our", "you", "your", "he", "she", "his", "her", "or", "shall",
    "will", "would", "may", "can", "also", "been", "under", "upon",
}
# A3: high-value legal collocations boosted as exact phrases when present.
_PHRASES = (
    "personal hearing", "reverse charge", "inverted duty", "show cause",
    "input tax credit", "electronic credit ledger", "electronic cash ledger",
    "e-way bill", "place of supply", "time of supply", "advance ruling",
    "reasonable opportunity", "natural justice", "provisional attachment",
    "best judgment", "composition scheme", "anti-profiteering", "casual taxable",
)


def _fts_query(text: str) -> str:
    """Turn free text into a safe, de-noised FTS5 OR-query.

    FTS5 treats many characters as operators; legal refs like "16(2)(b)" would
    raise a syntax error. We extract bare tokens and OR them so any overlap hits.
    A2: strip rupee amounts + dates (whose digit fragments collide with section
    numbers) and generic stopwords before tokenizing, so the rare statutory and
    operational tokens dominate the BM25 score.
    """
    text = text.lower()
    text = _AMOUNT_RE.sub(" ", text)
    text = _FY_RE.sub(" ", text)
    text = _YEAR_RE.sub(" ", text)
    tokens = re.findall(r"[a-z0-9]+", text)
    tokens = [t for t in tokens
              if (len(t) > 1 or t.isdigit()) and t not in _STOP
              and not (t.isdigit() and len(t) >= 4)]   # drop residual long IDs/amounts
    if not tokens:
        return ""
    # Quote each token (defuses FTS keywords like "or"/"near") and OR-join.
    q = " OR ".join(f'"{t}"' for t in tokens)
    # A3: boost high-value multi-word legal concepts as exact phrases. ADDITIVE
    # (OR'd alongside the unigram bag) so recall can only rise — a paraphrased
    # query naming "personal hearing"/"reverse charge" then matches the provision
    # whose text/expansion carries that exact phrase, which the OR-bag dilutes.
    phr = [p for p in _PHRASES if p in text]
    if phr:
        q = q + " OR " + " OR ".join(f'"{p}"' for p in phr)
    return q


class Fts5Index:
    """Lexical search returning (chunk_id, score) ranked best-first."""

    def search(self, query: str, limit: int) -> list[tuple[int, float]]:
        match = _fts_query(query)
        if not match:
            return []
        with get_conn() as conn:
            try:
                rows = conn.execute(
                    "SELECT rowid, bm25(gst_fts) AS score FROM gst_fts"
                    " WHERE gst_fts MATCH ? ORDER BY score LIMIT ?",
                    (match, limit),
                ).fetchall()
            except Exception as exc:
                print(f"[fts5] search failed: {exc}")
                return []
        # bm25() is more-negative = better; flip sign so higher = better.
        return [(int(r["rowid"]), -float(r["score"])) for r in rows]
