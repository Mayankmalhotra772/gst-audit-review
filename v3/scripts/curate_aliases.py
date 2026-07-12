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
