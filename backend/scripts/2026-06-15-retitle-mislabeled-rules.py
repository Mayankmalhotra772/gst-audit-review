"""Corpus hygiene #2 — re-title rule chunks mislabeled with a chapter heading.

WHY: a handful of RULE chunks carry a chapter-divider TITLE ('CHAPTER XVI -
E-WAY RULES') even though the chunk body IS the rule (Rule 138 …). The eval
matches expected ['Rule 138'] against hit.reference (= the title), so these rank
#1 on content yet are scored as MISSES (q61, q130). It also makes the live app's
reference chip show 'CHAPTER XVI …' instead of 'Rule 138'. Pure labeling defect
— distinct from the TOC stubs (those have no content and are demoted, not
retitled; see 2026-06-15-stub-cleanup.py).

TARGETS (Class-1 only): act/rule chunks whose title is a CHAPTER heading and
whose body begins (within the first ~90 chars) with a single 'Rule N. <heading>'
or 'Section N. <heading>'. TOC-list chunks (many 'N. title page' lines, NO
'Rule/Section' keyword) and Schedules (already correctly titled) are NOT touched.

EFFECT: title fix flips the eval reference-match (the content already ranks #1)
and corrects the app display. gst_fts is rebuilt so the new title is searchable.
A re-embed file is emitted for the affected ids so the DENSE vector can also
reflect the new title — optional (these chunks already win on body), recommended
for consistency.

Reversible: old titles saved to data/retitle_backup_<date>.json; restore by
writing them back + rebuilding FTS.

Usage (repo root, backend venv):
  backend/.venv/bin/python backend/scripts/2026-06-15-retitle-mislabeled-rules.py          # dry-run
  backend/.venv/bin/python backend/scripts/2026-06-15-retitle-mislabeled-rules.py --apply
"""
import json
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "backend" / "data" / "app.db"
BACKUP = ROOT / "backend" / "data" / f"retitle_backup_{date.today().isoformat()}.json"
EMBED_OUT = ROOT / "backend" / "data" / "embed_texts_retitle.jsonl"

_EXTRACT = re.compile(r"\b(Rule|Section)\s+(\d+[A-Z]*)\.\s*([^\n]+)")
RECIPE = "{title}. {title}. {body}"   # nosum recipe (matches the live index)


def _clean(h: str) -> str:
    h = re.sub(r"\s*\d+\s*\[?\**$", "", h.strip())
    h = re.sub(r"\s+", " ", h)
    return h[:75].strip(" .-*")


def find_targets(con) -> list[tuple]:
    rows = con.execute(
        "SELECT id, title, text FROM gst_sections"
        " WHERE doc_type IN ('act','rule') AND title LIKE 'CHAPTER%'"
        " AND length(text) > 300").fetchall()
    out = []
    for rid, title, text in rows:
        head = (text or "").lstrip()[:160]
        m = _EXTRACT.search(head)
        if m and m.start() < 90:
            new = f"{m.group(1)} {m.group(2)}. {_clean(m.group(3))}"
            out.append((rid, title, new, text))
    return out


def main() -> None:
    apply = "--apply" in sys.argv
    con = sqlite3.connect(DB)
    targets = find_targets(con)
    print(f"Class-1 mislabeled-rule chunks: {len(targets)}")
    for rid, old, new, _ in targets:
        print(f"  id{rid:<5} {old[:32]!r:36} -> {new!r}")
    if not apply:
        print("\n(dry-run) re-run with --apply to update titles.")
        return

    backup = {str(rid): old for rid, old, _, _ in targets}
    BACKUP.write_text(json.dumps(backup, indent=2, ensure_ascii=False) + "\n")
    cur = con.cursor()
    for rid, _, new, _ in targets:
        cur.execute("UPDATE gst_sections SET title=? WHERE id=?", (new, rid))
    con.commit()
    # rebuild external-content FTS so the new titles are searchable
    try:
        con.execute("INSERT INTO gst_fts(gst_fts) VALUES('rebuild')")
        con.commit()
        print("gst_fts rebuilt.")
    except Exception as exc:
        print(f"WARN: FTS rebuild failed ({exc}); run a manual rebuild.")
    # emit embed texts for optional dense re-embed (new title in the vector)
    with EMBED_OUT.open("w") as f:
        for rid, _, new, text in targets:
            body = RECIPE.format(title=new, body=(text or "")[:1500])
            f.write(json.dumps({"id": rid, "text": body.strip()},
                               ensure_ascii=False) + "\n")
    print(f"\nAPPLIED: retitled {len(targets)} chunks. backup -> {BACKUP}")
    print(f"optional dense re-embed: {EMBED_OUT}")
    print("  → GPU embed that file → t8_qdrant_import.py (upsert by id), then re-gate.")
    print("  → eval-only fix needs no re-embed: titles + FTS already flip q61/q130.")


if __name__ == "__main__":
    main()
