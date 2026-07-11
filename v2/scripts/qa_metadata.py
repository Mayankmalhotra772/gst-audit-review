"""Post-ingest QA for the 2026-07-10 metadata schema.

Run after a full re-ingest:  python scripts/qa_metadata.py
Checks the DB against the corpus-survey expectations
(2026-07-10-corpus-survey-metadata-schema.md). Non-zero exit on failure.
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gstrag.config import settings  # noqa: E402

FAIL = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global FAIL
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
    if not ok:
        FAIL += 1


def main() -> None:
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    q = conn.execute

    # 1. Statute act coverage (survey table; tolerances for edition drift).
    exp = {"cgst_act": (180, 195), "cgst_rules": (185, 205),
           "igst_act": (24, 30), "igst_rules": (2, 10),
           "utgst_act": (24, 31), "compensation_act": (13, 22),
           "constitution_amendment": (18, 25)}
    for act, (lo, hi) in exp.items():
        n = q("SELECT COUNT(*) FROM chunks WHERE act=? AND excluded=0"
              " AND provision_type IN ('section','rule')", (act,)).fetchone()[0]
        check(f"statute act={act}", lo <= n <= hi, f"n={n} expected {lo}-{hi}")

    # 2. No duplicate provision within an act (current edition).
    dups = q("SELECT act, provision_type, provision_num, COUNT(*) c FROM chunks"
             " WHERE act!='' AND provision_num!='' AND excluded=0"
             " GROUP BY 1,2,3 HAVING c>1").fetchall()   # excluded=0 keeps one edition
    check("no duplicate act+provision", not dups,
          str([tuple(d)[:3] for d in dups[:5]]))

    # 3. Every statute title well-formed.
    bad = q("SELECT COUNT(*) FROM chunks WHERE act!='' AND excluded=0"
            " AND provision_type IN ('section','rule','schedule','chapter')"
            " AND title NOT LIKE 'Section %' AND title NOT LIKE 'Rule %'"
            " AND title NOT LIKE 'Chapter%' AND title NOT LIKE 'Schedule%'"
            " AND title NOT LIKE 'SCHEDULE%' AND title NOT LIKE 'CHAPTER%'"
            ).fetchone()[0]
    check("statute titles well-formed", bad == 0, f"bad={bad}")

    # 4. Non-current editions excluded.
    leak = q("SELECT COUNT(*) FROM chunks WHERE edition!='' AND edition!=?"
             " AND edition!=? AND excluded=0",
             (settings.current_statute_edition,
              settings.current_statute_edition[:4])).fetchone()[0]
    check("old editions retrieval-excluded", leak == 0, f"leaked={leak}")

    # 5. No multi-act mega-chunks: a section chunk must not contain another
    #    act's divider.
    # GLOB, not LIKE: LIKE is case-insensitive and matches ordinary prose
    # cross-references ("the Integrated Goods and Services Tax Act").
    mega = q("SELECT COUNT(*) FROM chunks WHERE act!='' AND excluded=0 AND"
             " (text GLOB '*THE INTEGRATED GOODS AND SERVICES TAX ACT*'"
             "  OR text GLOB '*THE UNION TERRITORY GOODS AND SERVICES TAX ACT*')"
             " AND provision_type IN ('section','rule')"
             " AND act NOT IN ('igst_act','utgst_act')").fetchone()[0]
    check("no multi-act mega-chunks", mega == 0, f"n={mega}")

    # 6. Guidance instrument classification rate ≥ 97% (survey: 19/1822 fail).
    tot, cls = q("SELECT COUNT(*), SUM(instrument_type!='') FROM chunks c"
                 " JOIN sources s ON s.id=c.source_id"
                 " WHERE s.corpus='guidance_html' AND c.seq=0").fetchone()
    if tot:
        check("guidance classified ≥97%", (cls or 0) / tot >= 0.97,
              f"{cls}/{tot}")

    # 7. Judgment metadata coverage.
    tot, lv, fam = q("SELECT COUNT(*), SUM(court_level!=''), SUM(tax_family!='')"
                     " FROM chunks WHERE doc_type='judgment'").fetchone()
    if tot:
        check("judgment court_level coverage", (lv or 0) / tot > 0.99, f"{lv}/{tot}")
        check("judgment tax_family coverage", (fam or 0) / tot > 0.99, f"{fam}/{tot}")

    # 8. Act-qualified pins resolve for the collision provisions.
    from gstrag.citations import build_statute_map
    m = build_statute_map(conn)
    for key in ("CGST:S:17", "IGST:S:17", "CGST:S:22", "IGST:S:22",
                "UTGST:S:22", "CGST:R:36", "CGST:R:138", "CGST:S:38",
                "CGST:S:51", "CESS:S:8"):
        check(f"pin {key}", key in m, m.get(key, "missing"))

    # 9. Constitution Amendment never a pin target.
    check("no constitution pins",
          not any("constitution" in v for v in m.values()))

    conn.close()
    print(f"\n{'ALL PASS' if FAIL == 0 else f'{FAIL} FAILURES'}")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
