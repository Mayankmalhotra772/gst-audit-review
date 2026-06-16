"""Testing aid — dump the FULL text behind each GST reference.

During review/testing it's useful to see the actual provision text a citation
resolves to (not the truncated card). This resolves references through the SAME
store.get_by_reference the app uses, so the output matches the app exactly
(including the Rule 86A authority fallback and stub-demotion).

Usage (repo root, backend venv):
  # all references in a reviewed document -> one markdown file
  backend/.venv/bin/python backend/scripts/dump_reference_content.py --doc-id 3
  # the latest reviewed document
  backend/.venv/bin/python backend/scripts/dump_reference_content.py --latest
  # a single reference, ad-hoc
  backend/.venv/bin/python backend/scripts/dump_reference_content.py --ref "Rule 36(4)"
Output: <repo>/reference_dump_<doc|ref>_<date>.md  (override with --out)
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.rag.store import get_by_reference  # noqa: E402

DB = ROOT / "backend" / "data" / "app.db"


def _split_refs(field: str) -> list[str]:
    """gst_reference is a comma-joined label list. Strip our display tags so the
    label resolves: 'Rule 36 (cont.)' / 'Section 17(5)(d) (unverified)' -> base."""
    out = []
    for raw in (field or "").split(","):
        lab = raw.strip()
        if not lab:
            continue
        # keep judgment citations intact ('[2025] 181 taxmann.com 389 (Karnataka)')
        if "taxmann.com" not in lab.lower():
            lab = re.sub(r"\s*\((cont\.?|unverified)\)\s*$", "", lab, flags=re.I).strip()
        if lab:
            out.append(lab)
    return out


def _dump_one(ref: str) -> str:
    hits = get_by_reference(ref, limit=3)
    if not hits:
        return f"### {ref}\n\n_(no chunk resolved)_\n"
    blocks = [f"### {ref}  →  {len(hits)} chunk(s)"]
    for h in hits:
        # get_by_reference returns two shapes: the judgment branch yields raw rows
        # (key 'title'), the rest yield {'reference','text','source'}.
        label = h.get("reference") or h.get("title") or "(?)"
        blocks.append(f"\n**{label}**  · source: {h.get('source','?')}\n\n"
                      f"```\n{(h.get('text') or '').strip()}\n```")
    return "\n".join(blocks) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc-id", type=int)
    ap.add_argument("--latest", action="store_true")
    ap.add_argument("--ref", help="ad-hoc single reference")
    ap.add_argument("--out")
    args = ap.parse_args()

    if args.ref:
        md = f"# Reference dump — {args.ref}\n\n" + _dump_one(args.ref)
        tag = re.sub(r"\W+", "_", args.ref)[:30]
    else:
        con = sqlite3.connect(DB)
        con.row_factory = sqlite3.Row
        doc_id = args.doc_id
        if args.latest or doc_id is None:
            row = con.execute("SELECT id FROM documents ORDER BY id DESC LIMIT 1").fetchone()
            doc_id = row["id"] if row else None
        if doc_id is None:
            sys.exit("no document found; pass --doc-id or --ref")
        paras = con.execute(
            "SELECT id, original_text, remark, gst_reference FROM paragraphs"
            " WHERE document_id=? ORDER BY id", (doc_id,)).fetchall()
        lines = [f"# Reference content dump — document {doc_id}",
                 f"_{len(paras)} paragraphs · generated {date.today().isoformat()}_\n"]
        for p in paras:
            refs = _split_refs(p["gst_reference"])
            lines.append(f"\n---\n## Paragraph {p['id']}")
            lines.append(f"\n**Original:** {(p['original_text'] or '')[:300]}…")
            lines.append(f"\n**Remark:** {p['remark'] or ''}")
            lines.append(f"\n**GST Reference:** {p['gst_reference'] or '(none)'}\n")
            for r in refs:
                lines.append(_dump_one(r))
        md = "\n".join(lines)
        tag = f"doc{doc_id}"

    out = Path(args.out) if args.out else ROOT / f"reference_dump_{tag}_{date.today().isoformat()}.md"
    out.write_text(md)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
