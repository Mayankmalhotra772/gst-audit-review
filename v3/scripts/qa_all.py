"""V3 QA gates (plan.md S9): S1 structure, S3 timeline, metadata, retrieval
policy. Run after every ingest:  python scripts/qa_all.py"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gstrag3.config import settings  # noqa: E402

FAIL = 0


def check(name, ok, detail=""):
    global FAIL
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
    FAIL += 0 if ok else 1


def main():
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    q = conn.execute

    # --- S1: node counts per act (survey tolerances) ---
    exp = {"cgst_act": (180, 195), "cgst_rules": (185, 205),
           "igst_act": (24, 30), "igst_rules": (2, 10), "utgst_act": (24, 31),
           "compensation_act": (13, 22), "constitution_amendment": (18, 25)}
    for act, (lo, hi) in exp.items():
        n = q("SELECT COUNT(*) FROM nodes WHERE act=? AND kind IN"
              " ('section','rule')", (act,)).fetchone()[0]
        check(f"S1 nodes {act}", lo <= n <= hi, f"n={n}∈[{lo},{hi}]")
    dup = q("SELECT act, kind, num, COUNT(*) c FROM nodes WHERE num!=''"
            " AND kind IN ('section','rule') GROUP BY 1,2,3 HAVING c>1").fetchall()
    check("S1 no duplicate provisions", not dup, str([tuple(d)[:3] for d in dup[:4]]))

    # --- S3: timeline sanity ---
    n_am = q("SELECT COUNT(*) FROM amendments").fetchone()[0]
    n_note = q("SELECT COUNT(*) FROM amendments WHERE amend_type='note'").fetchone()[0]
    check("S3 amendments parsed", n_am > 500 and n_note / max(n_am, 1) < 0.35,
          f"total={n_am} note_only={n_note}")
    ov = q("""SELECT COUNT(*) FROM versions v1 JOIN versions v2
              ON v1.node_id=v2.node_id AND v1.version < v2.version
              AND (v1.effective_to IS NULL OR v1.effective_to >= v2.effective_from)
           """).fetchone()[0]
    check("S3 version ranges non-overlapping", ov == 0, f"overlaps={ov}")
    r36 = q("""SELECT COUNT(*) FROM versions v JOIN nodes n ON n.id=v.node_id
               WHERE n.node_id='cgst_rules/r-36'""").fetchone()[0]
    check("S3 Rule 36 has multiple versions", r36 >= 4, f"versions={r36}")
    lk = q("SELECT COUNT(*) FROM amendments WHERE instrument_chunk_id IS NOT NULL"
           ).fetchone()[0]
    check("S3 amendment→notification links", lk > 200, f"linked={lk}")

    # --- S4: chunk integrity ---
    orphan = q("SELECT COUNT(*) FROM chunks WHERE role='child' AND"
               " parent_chunk_id IS NULL").fetchone()[0]
    check("S4 children linked", orphan == 0, f"orphans={orphan}")
    fts_n = q("SELECT COUNT(*) FROM chunks_fts").fetchone()[0]
    ch_n = q("SELECT COUNT(*) FROM chunks").fetchone()[0]
    check("S5 FTS complete", fts_n == ch_n, f"fts={fts_n} chunks={ch_n}")
    old = q("SELECT COUNT(*) FROM chunks c JOIN versions v ON v.id=c.version_id"
            " WHERE v.effective_to IS NOT NULL AND c.excluded=0").fetchone()[0]
    check("S4 historical versions excluded", old == 0, f"leaked={old}")

    # --- metadata coverage ---
    tot, lv = q("SELECT COUNT(*), SUM(court_level!='') FROM chunks"
                " WHERE doc_type='judgment'").fetchone()
    if tot:
        check("S2 judgment metadata", (lv or 0) / tot > 0.99, f"{lv}/{tot}")
    g_tot, g_cls = q("SELECT COUNT(*), SUM(instrument_type!='') FROM chunks"
                     " WHERE role='parent' AND doc_type IN ('circular',"
                     "'notification','instruction','letter','faq',"
                     "'press_release','guideline')").fetchone()
    if g_tot:
        check("S2 guidance classified ≥95%", (g_cls or 0) / g_tot >= 0.95,
              f"{g_cls}/{g_tot}")

    # --- S8 retrieval policy (FTS path; dense adds recall only) ---
    from gstrag3.retriever import retrieve
    h = retrieve("CGST Section 17 blocked credit", top_k=4)
    check("S8 CGST query → only CGST statute",
          h and all(x.act.startswith("cgst") for x in h if x.kind == "statute"),
          str([(x.act, x.label[:25]) for x in h]))
    check("S8 CGST S17 rank-1 pin", h and h[0].provision_num == "17",
          h[0].label[:40] if h else "none")
    h = retrieve("IGST section 5 levy", top_k=4)
    check("S8 IGST query → no CGST leak",
          h and all(x.act.startswith("igst") for x in h if x.kind == "statute"),
          str([(x.act, x.label[:25]) for x in h]))
    h = retrieve("judgments on blocked input tax credit", top_k=4)
    check("S8 judgment intent → judgments only",
          h and all(x.kind == "judgment" for x in h), str([x.kind for x in h]))
    h = retrieve("rule 36 CGST as it existed on 15.06.2021", top_k=1)
    check("S8 as_of version note", h and "2018-09-04" in h[0].version_note,
          h[0].version_note[:60] if h else "none")
    h = retrieve("When was Rule 36 of CGST Rules amended?", top_k=1)
    check("S8 timeline attached", h and len(h[0].timeline) >= 3,
          f"events={len(h[0].timeline) if h else 0}")
    check("S8 timeline links notification chunks",
          h and any(t.get("instrument_chunk_id") for t in h[0].timeline))

    # --- chat citation guards (backend/app/routers/chat.py) ---
    # Run as a subprocess: those guards pull FastAPI, which V3 QA shouldn't
    # import directly. Exit 0=pass, 1=fail, 2=skip (deps absent → not a gate
    # failure, just noted). 2026-07-13: _unverified_instruments regression.
    import subprocess
    repo_root = Path(__file__).resolve().parents[2]
    guard_test = repo_root / "eval" / "2026-07-13-test-citation-guards.py"
    if guard_test.exists():
        r = subprocess.run([sys.executable, str(guard_test)],
                           capture_output=True, text=True)
        if r.returncode == 2:
            check("chat citation guards (skipped — app deps absent)", True,
                  r.stdout.strip().splitlines()[0] if r.stdout.strip() else "")
        else:
            check("chat citation guards", r.returncode == 0,
                  (r.stdout + r.stderr).strip().replace("\n", " | ")[-160:])
    else:
        check("chat citation guards", False, f"missing {guard_test}")

    print(f"\n{'ALL PASS' if FAIL == 0 else f'{FAIL} FAILURES'}")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
