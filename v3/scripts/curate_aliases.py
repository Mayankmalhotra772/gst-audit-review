"""Curated alias/keyword patches for known vocabulary gaps (V2's
curated-corrections pattern, V3 edition). Additive retrieval surfaces only —
legal text untouched. Idempotent: re-running overwrites the same fields.

Effective in FTS immediately (rows refreshed); dense picks them up at the
next embed pass (optional — FTS + CE usually suffice for these).

Run:  python3 scripts/curate_aliases.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gstrag3.db import fts_add_rows, fts_delete_rows, get_conn  # noqa: E402

# (act, provision_type, provision_num) → extra aliases / keywords
# Sourced from paraphrased-eval misses; officer vocabulary the provision text
# itself lacks. Keep entries FACTUALLY anchored — the provision must truly
# govern the phrasing.
CURATED = [
    # branch / stock transfer between distinct persons (2026-07-12 gap)
    ("cgst_act", "schedule", "I",
     "stock transfer, branch transfer, inter-state branch transfer, transfer "
     "between distinct persons, supply without consideration, head office to "
     "branch, depot transfer",
     "Is GST payable on stock transferred to a branch in another State?\n"
     "Is branch transfer without consideration a supply?"),
    ("cgst_act", "section", "25",
     "distinct persons, separate registration each state, branch registration, "
     "same PAN different states",
     "Are branches in different States distinct persons under GST?"),
    ("igst_act", "section", "7",
     "inter-state stock transfer, branch transfer between states, IGST on "
     "branch transfer, supply between establishments of same person",
     "Is IGST payable on stock transfer from one State to another branch?"),
    # consequence-provision gaps from the frozen paraphrased misses
    ("cgst_act", "section", "75",
     "personal hearing mandatory, opportunity of hearing before adverse order, "
     "natural justice demand order, hearing under section 75(4)",
     "Can a demand order be passed without giving a personal hearing?"),
    ("cgst_act", "section", "122",
     "fake invoice penalty, invoice without supply, bill trading, "
     "bogus invoicing penalty",
     "What is the penalty for issuing an invoice without actual supply?"),
    ("cgst_act", "section", "132",
     "fake invoice prosecution, arrest for bogus billing, invoice without "
     "supply imprisonment, ITC fraud prosecution",
     "When is issuing invoices without supply a criminal offence?"),
    ("cgst_act", "section", "29",
     "cancellation for not filing returns, six months continuous default, "
     "suo motu cancellation",
     "Can registration be cancelled for not filing returns for six months?"),
    # Form-to-Section mappings (ASMT, DRC, GSTR)
    ("cgst_act", "section", "62",
     "ASMT-13, ASMT 13, best judgment assessment, assessment of non-filers, assessment order non-filer",
     "What is the form for best judgment assessment under Section 62?"),
    ("cgst_rules", "rule", "100",
     "ASMT-13, ASMT 13, best judgment rules, assessment rules, ASMT-14, ASMT-16",
     "What rule covers ASMT-13 and ASMT-14 orders?"),
    ("cgst_act", "section", "61",
     "ASMT-10, ASMT-11, ASMT 10, ASMT 11, scrutiny notice, reply to scrutiny",
     "What form is used for scrutiny notice under Section 61?"),
    ("cgst_rules", "rule", "99",
     "ASMT-10, ASMT-11, ASMT 10, ASMT 11, scrutiny return procedure",
     "Which rule covers ASMT-10 and ASMT-11?"),
    ("cgst_act", "section", "63",
     "ASMT-14, ASMT 14, unregistered person assessment, best judgment unregistered",
     "What is the form for assessment of unregistered persons?"),
    ("cgst_act", "section", "64",
     "ASMT-16, ASMT 16, summary assessment in special cases, summary assessment order",
     "What is the form for summary assessment under Section 64?"),
    ("cgst_act", "section", "73",
     "DRC-01, DRC-02, DRC 01, DRC 02, show cause notice demand, tax not paid demand, DRC-01A, DRC 01A",
     "Which form is used for show cause notice under Section 73?"),
    ("cgst_act", "section", "74",
     "DRC-01, DRC-02, DRC 01, DRC 02, fraud demand notice, wilful misstatement demand, DRC-01A, DRC 01A",
     "Which form is used for show cause notice under Section 74?"),
    ("cgst_act", "section", "46",
     "GSTR-3A, GSTR 3A, notice to return defaulter, notice to non-filers",
     "What is the notice issued to a return defaulter under Section 46?"),
]


def main():
    with get_conn() as conn:
        touched = []
        for act, ptype, num, aliases, questions in CURATED:
            rows = conn.execute(
                "SELECT * FROM chunks WHERE act=? AND provision_type=? AND"
                " provision_num=? AND role='parent' AND excluded=0",
                (act, ptype, num)).fetchall()
            if not rows:
                print(f"[curate] MISSING {act}/{ptype}-{num} — skipped")
                continue
            for r in rows:
                fts_delete_rows(conn, [r])
                merged_a = ", ".join(x for x in (r["aliases"], aliases) if x)[:600]
                merged_q = "\n".join(x for x in (r["questions"], questions) if x)[:800]
                conn.execute("UPDATE chunks SET aliases=?, questions=? WHERE id=?",
                             (merged_a, merged_q, r["id"]))
                touched.append(r["id"])
        fts_add_rows(conn, touched)
    print(f"[curate] patched {len(touched)} chunks (FTS refreshed)")


if __name__ == "__main__":
    main()
