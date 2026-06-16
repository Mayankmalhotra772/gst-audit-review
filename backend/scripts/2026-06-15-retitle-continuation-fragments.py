"""Corpus hygiene #3 — re-title CONTINUATION fragments via predecessor inference.

Class (validated, review_10 Obs 2 root cause): the bare-law PDF ingest produced
chunks whose TITLE is a mid-sentence OCR fragment ("Chapter VI are contained in
the said document…") while the BODY is the continuation of the previous
provision. The worst case is id1022 — it carries the verbatim Rule 36(4) GSTR-2B
restriction but is invisible as "Rule 36", so the pin resolves the wrong sub-rule
and the eval/citation never matches.

Task 13's re-titler only caught fragments whose body LEADS with 'Rule N.'. These
start mid-sentence, so we infer the parent from DOCUMENT ORDER instead: the
node_id trailing integer preserves ingest sequence, and a continuation fragment
immediately follows its parent provision.

CONFIDENCE GATE (all must hold — avoids mis-propagation on reordered/structural
boundaries, e.g. a Schedule heading that merely follows the last Section):
  (1) title is fragmentary       — contains a 3+ lowercase-word prose run;
  (2) body is statutory          — has sub-section markers / 'shall' / etc.;
  (3) body length > 300          — excludes short schedule/heading stubs
                                   (already handled by stub-exclusion, Task 12);
  (4) predecessor exists         — same source doc, node_seq == this seq - 1;
  (5) predecessor is a heading   — its title matches '(Rule|Section) N'.
Only then: new_title = '{parent} (cont.)'. '(cont.)' is stripped by the
retriever's _slot_key, so the fragment competes for its parent's slot (best rank
wins) — which is why id1022 ALSO needs its GSTR-2B expansion regenerated to win
that slot on a GSTR-2B query (handled below).

Reversible: old titles saved to a backup manifest. Affected ids are exported for
re-embed (title is in the embed recipe).

Usage (repo root, backend venv):
  backend/.venv/bin/python backend/scripts/2026-06-15-retitle-continuation-fragments.py          # dry-run
  backend/.venv/bin/python backend/scripts/2026-06-15-retitle-continuation-fragments.py --apply
"""
import json
import re
import sqlite3
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "backend" / "data" / "app.db"
BACKUP = Path("/Users/mayankmalhotra/Developer/thesis/remarks llm") / f"retitle_cont_backup_{date.today().isoformat()}.json"
EMBED_OUT = Path("/Users/mayankmalhotra/Developer/thesis/remarks llm") / "embed_texts_continuation.jsonl"


_PROSE = re.compile(r"\b[a-z]{2,}\s+[a-z]{2,}\s+[a-z]{2,}\b")          # gate (1)
_STAT = re.compile(r"\b(shall|provided that|sub-section|sub-rule|"
                   r"input tax credit|registered person)\b|\([0-9]+\)", re.I)  # (2)
_HEADING = re.compile(r"^\s*(Rule|Section)\s+\d+[A-Z]?\b", re.I)        # (5)
RECIPE = "{title}. {title}. {body}"

# Curated GSTR-2B bridge expansion for the Rule 36(4) chunk (id1022). Hand-written
# (not LLM) — faithful to 36(4), injects the vocabulary the paragraph uses. The
# auto-generated expansion was wrong (ECL/Rule 86 content).
ID1022_EXPANSION = (
    "ITC claimed in GSTR-3B exceeds the credit auto-populated in GSTR-2B. "
    "Excess input tax credit availed over the auto-generated inward supply "
    "statement. Input tax credit restricted where invoices are not furnished by "
    "suppliers in GSTR-1. ITC shall not exceed the eligible credit reflected in "
    "GSTR-2B. GSTR-2B mismatch; reversal of excess credit."
)


def _src_seq(nid: str):
    if not nid:
        return None, None
    src = nid.split("__g1__")[0]
    nums = re.findall(r"(\d+)", nid.split("__g1__")[-1])
    return src, (int(nums[-1]) if nums else None)


def _parent(prev_title: str) -> str:
    m = _HEADING.match(prev_title or "")
    return f"{m.group(1).title()} {prev_title.split()[1]}" if m else ""


def main() -> None:
    apply = "--apply" in sys.argv
    con = sqlite3.connect(DB)
    rows = con.execute(
        "SELECT id,title,node_id,length(text),text FROM gst_sections"
        " WHERE doc_type IN ('act','rule')").fetchall()
    by_src_seq = {}
    for rid, title, nid, L, _ in rows:
        s, q = _src_seq(nid)
        if q is not None:
            by_src_seq[(s, q)] = (rid, title)

    targets = []
    for rid, title, nid, L, text in rows:
        if not _PROSE.search(title or ""):            # (1)
            continue
        if _HEADING.match(title or ""):               # already clean (Task 13)
            continue
        if L <= 300 or not _STAT.search(text or ""):  # (2)(3)
            continue
        s, q = _src_seq(nid)
        prev = by_src_seq.get((s, q - 1)) if q else None   # (4)
        if not prev:
            continue
        parent = _parent(prev[1])                     # (5)
        if not parent:
            continue
        targets.append((rid, title, f"{parent} (cont.)", text))

    print(f"continuation fragments to retitle (gated): {len(targets)}")
    for rid, old, new, _ in targets:
        tag = "  [+GSTR-2B expansion]" if rid == 1022 else ""
        print(f"  id{rid:<5} {old[:46]!r:50} -> {new!r}{tag}")
    if not apply:
        print("\n(dry-run) re-run with --apply.")
        return

    manifest = {str(rid): {"old_title": old, "new_title": new}
                for rid, old, new, _ in targets}
    BACKUP.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    cur = con.cursor()
    for rid, _, new, _ in targets:
        cur.execute("UPDATE gst_sections SET title=? WHERE id=?", (new, rid))
    # Obs-2: fix the wrong auto-expansion on the Rule 36(4) chunk
    cur.execute("UPDATE gst_sections SET expansion_text=? WHERE id=?",
                (ID1022_EXPANSION, 1022))
    con.commit()
    try:
        con.execute("INSERT INTO gst_fts(gst_fts) VALUES('rebuild')")
        con.commit()
        print("gst_fts rebuilt.")
    except Exception as exc:
        print(f"WARN: FTS rebuild failed ({exc})")
    # affected-only re-embed file (new title + current expansion in the recipe)
    with EMBED_OUT.open("w") as f:
        for rid, _, new, text in targets:
            exp = con.execute("SELECT coalesce(expansion_text,'') FROM gst_sections WHERE id=?",
                              (rid,)).fetchone()[0]
            body = RECIPE.format(title=new, body=(text or "")[:1500])
            if exp:
                body += f" {exp}"
            f.write(json.dumps({"id": rid, "text": body.strip()}, ensure_ascii=False) + "\n")
    print(f"\nAPPLIED: retitled {len(targets)} | backup -> {BACKUP}")
    print(f"re-embed (affected only) -> {EMBED_OUT}")
    print("  next: GPU embed that file -> t8_qdrant_import.py -> rerun trace + e2e.")


if __name__ == "__main__":
    main()
