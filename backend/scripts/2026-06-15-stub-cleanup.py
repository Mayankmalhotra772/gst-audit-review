"""Corpus hygiene — identify TOC/chapter-divider stub chunks polluting rank-1.

WHY: per-query analysis of the locked config showed navigation stubs (e.g.
'CHAPTER V: INPUT TAX CREDIT 26-34', a table-of-contents chunk with no operative
text) ranking #1 over the real provision for topical queries — q2 (S17), q33
(S67), q37 (S74), q6 (S22), etc. Removing them from the retrieval pool lifts the
real section to rank-1 → MRR/R@1 (the one failing golden gate). idea.txt §3
flagged this TOC class but it was never cleaned.

CLASSIFIER (per-line, conservative — validated to PRESERVE all real content,
incl. mis-titled provisions like Rule 138 living under a 'CHAPTER XVI - E-WAY
RULES' title): a chunk is a STUB iff every non-blank line is either a
CHAPTER/Schedule heading or a TOC entry ('N. Title pagenum') — i.e. NO line
carries an operative marker (shall/means/sub-section/(1)/(a)/prose run).

TWO CLASSES, handled DIFFERENTLY:
  SET_A  chapter/schedule TOC dividers  -> SAFE TO DEMOTE (real sections exist
         as separate chunks; these are pure navigation). Written to the
         exclusion file on --apply.
  SET_B  short Section/Rule stubs (e.g. 'Section 105', 'Rule 38')  -> NOT
         demoted. These are the Rule-86A coverage-gap class: a heading whose
         operative body may be un-ingested. Demoting could make a needed
         provision unretrievable. REPORTED for ingest review (idea.txt
         obligation A), never auto-excluded.

Demotion mechanism = a retriever-level exclusion set (backend/data/
excluded_section_ids.json), applied in retriever._filt. Uniform across FTS +
sqlite-vec + Qdrant, NO index mutation, NO re-embed, reverts by deleting the
file. gst_sections rows are never touched.

Usage (repo root, backend venv):
  backend/.venv/bin/python backend/scripts/2026-06-15-stub-cleanup.py            # dry-run: report only
  backend/.venv/bin/python backend/scripts/2026-06-15-stub-cleanup.py --apply    # write exclusion file
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "backend" / "data" / "app.db"
EXCL = ROOT / "backend" / "data" / "excluded_section_ids.json"
REPORT = ROOT / "eval" / "2026-06-15-stub-cleanup-report.md"

_OPERATIVE = re.compile(
    r"\b(shall|means|provided that|sub-section|hereby|notwithstanding|"
    r"with effect|substituted|omitted|inserted|payable|furnish)\b", re.I)
_SUBSEC = re.compile(r"\([0-9]+\)|\([a-z]\)")
_TOC_LINE = re.compile(r"^\s*\d+[A-Z]?\.")          # 'N.' / 'NA.' = TOC entry
_HEAD = re.compile(r"^\s*(CHAPTER|Schedule|SCHEDULE)\b")
_PROSE_LOW = re.compile(r"(?:\b[a-z]{2,}\b[ ,]+){4,}")
_DIVIDER_TITLE = re.compile(r"^\s*(CHAPTER|Schedule|SCHEDULE)\b")


def is_stub(text: str) -> bool:
    lines = [l for l in (text or "").splitlines() if l.strip()]
    if not lines:
        return True
    for l in lines:
        if _HEAD.match(l) or _TOC_LINE.match(l):
            continue                                # navigation line
        if _OPERATIVE.search(l) or _SUBSEC.search(l) or _PROSE_LOW.search(l):
            return False                            # real content present
    return True


def main() -> None:
    apply = "--apply" in sys.argv
    con = sqlite3.connect(DB)
    rows = con.execute(
        "SELECT id, title, length(text) AS L, text FROM gst_sections"
        " WHERE doc_type IN ('act','rule') ORDER BY id").fetchall()
    stubs = [(i, t, L) for (i, t, L, txt) in rows if is_stub(txt)]
    set_a = [(i, t, L) for (i, t, L) in stubs if _DIVIDER_TITLE.match(t or "")]
    set_b = [(i, t, L) for (i, t, L) in stubs if not _DIVIDER_TITLE.match(t or "")]

    lines = [
        "# Stub-chunk cleanup report (2026-06-15)",
        "",
        f"Scanned {len(rows)} act/rule chunks. Classified {len(stubs)} as stubs.",
        "",
        f"## SET_A — chapter/schedule TOC dividers (SAFE TO DEMOTE): {len(set_a)}",
        "Pure navigation; real provisions exist as separate chunks. Excluded on --apply.",
        "",
        "| id | len | title |",
        "|----|-----|-------|",
    ]
    lines += [f"| {i} | {L} | {t} |" for (i, t, L) in set_a]
    lines += [
        "",
        f"## SET_B — short Section/Rule stubs (COVERAGE REVIEW, NOT demoted): {len(set_b)}",
        "Possible un-ingested operative bodies (Rule-86A class, idea.txt obligation A).",
        "Demoting could hide a needed provision — left in the index; flagged for ingest.",
        "",
        "| id | len | title |",
        "|----|-----|-------|",
    ]
    lines += [f"| {i} | {L} | {t} |" for (i, t, L) in set_b]
    REPORT.write_text("\n".join(lines) + "\n")

    print(f"act/rule chunks: {len(rows)} | stubs: {len(stubs)}")
    print(f"  SET_A chapter/schedule dividers (safe demote): {len(set_a)}")
    print(f"  SET_B short sec/rule stubs (coverage review)  : {len(set_b)}")
    print(f"report -> {REPORT}")

    if apply:
        ids = sorted(i for (i, _, _) in set_a)
        EXCL.write_text(json.dumps({"excluded_section_ids": ids,
                                    "source": "2026-06-15-stub-cleanup SET_A",
                                    "note": "TOC/chapter dividers; delete file to revert"},
                                   indent=2) + "\n")
        print(f"\nAPPLIED: wrote {len(ids)} ids -> {EXCL}")
        print("  → FULL app restart to load; re-gate golden+holdout.")
        print("  → revert: delete the file + restart.")
    else:
        print("\n(dry-run) re-run with --apply to write the exclusion file.")


if __name__ == "__main__":
    main()
