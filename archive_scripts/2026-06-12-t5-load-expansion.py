#!/usr/bin/env python3
"""T5a — load doc2query expansion phrasings into gst_sections.expansion_text.

Reads backend/data/expansion_text.clean.jsonl (QC output of T5-prep) and writes
the joined phrasings into the new gst_sections.expansion_text column, keyed by
node_id. Idempotent and reversible: re-run to switch arms, or --mode clear to
empty the column.

A/B arms (F-T5P.1):
  strict : 'phrasings' only            (clean, guardrail-passed vocabulary)
  full   : 'phrasings' + 'phrasings_flagged' (adds form_not_in_text — mixed:
           intended bridge vocab AND pollution; measured against strict)
  clear  : empty the column (rollback)

Usage:
  python 2026-06-12-t5-load-expansion.py --mode strict
  python 2026-06-12-t5-load-expansion.py --mode full
  python 2026-06-12-t5-load-expansion.py --mode clear
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
JSONL = ROOT / "backend" / "data" / "expansion_text.clean.jsonl"
DB = ROOT / "backend" / "data" / "app.db"


def rebuild_fts(conn) -> None:
    """Sync the lexical leg with the current expansion_text. FTS5 columns can't
    be ALTERed, so add expansion_text by drop+recreate if missing, then rebuild
    from gst_sections external content. Run on every arm switch (incl. clear)."""
    try:
        fts_cols = {r["name"] for r in conn.execute("PRAGMA table_info(gst_fts)")}
    except Exception:
        return
    if not fts_cols:
        return
    if "expansion_text" not in fts_cols:
        conn.execute("DROP TABLE IF EXISTS gst_fts")
        conn.execute(
            "CREATE VIRTUAL TABLE gst_fts USING fts5("
            " title, summary, text, expansion_text,"
            " content='gst_sections', content_rowid='id')"
        )
    conn.execute("INSERT INTO gst_fts(gst_fts) VALUES('rebuild')")
    conn.commit()
    print("gst_fts rebuilt — expansion_text synced into the lexical leg")


def load_rows():
    rows = []
    with open(JSONL) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["strict", "full", "clear"], default="strict")
    ap.add_argument("--db", default=str(DB))
    args = ap.parse_args()

    conn = sqlite3.connect(args.db)
    conn.row_factory = sqlite3.Row
    # Ensure column exists (mirrors db._migrate; standalone-safe).
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(gst_sections)")}
    if "expansion_text" not in cols:
        conn.execute("ALTER TABLE gst_sections ADD COLUMN expansion_text TEXT DEFAULT ''")

    if args.mode == "clear":
        n = conn.execute("UPDATE gst_sections SET expansion_text=''").rowcount
        conn.commit()
        print(f"cleared expansion_text on {n} rows")
        rebuild_fts(conn)
        return

    # Reset first so an arm switch (full→strict) can't leave stale phrasings on
    # rows the new arm has no text for — the loaded arm is then exactly on disk.
    conn.execute("UPDATE gst_sections SET expansion_text=''")

    rows = load_rows()
    matched = 0
    unmatched = []
    by_type = Counter()
    empty_phr = 0
    for r in rows:
        node_id = r["node_id"]
        phr = list(r.get("phrasings") or [])
        if args.mode == "full":
            phr += list(r.get("phrasings_flagged") or [])
        if not phr:
            empty_phr += 1
            continue
        text = " ".join(p.strip() for p in phr if p.strip())
        cur = conn.execute(
            "UPDATE gst_sections SET expansion_text=? WHERE node_id=?",
            (text, node_id),
        )
        if cur.rowcount:
            matched += cur.rowcount
            by_type[r.get("doc_type", "?")] += 1
        else:
            unmatched.append(node_id)
    conn.commit()

    total_with = conn.execute(
        "SELECT COUNT(*) FROM gst_sections WHERE expansion_text<>''"
    ).fetchone()[0]
    print(f"mode={args.mode}  jsonl_rows={len(rows)}  empty_phrasings={empty_phr}")
    print(f"rows updated (node_id matched): {matched}  by_doc_type={dict(by_type)}")
    print(f"unmatched node_ids: {len(unmatched)}" + (f"  e.g. {unmatched[:3]}" if unmatched else ""))
    print(f"gst_sections with expansion_text now: {total_with}")
    rebuild_fts(conn)


if __name__ == "__main__":
    main()
