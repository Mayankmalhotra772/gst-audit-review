"""Recover CGST Section 44 (known 2025-book extraction loss) from the
2022-edition PDF. Idempotent. Run once:  python3 scripts/fix_section_44.py
Retrieval works immediately via FTS + pin; include in the next embed pass
for dense coverage (export-embed picks it up automatically).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gstrag3.db import fts_add_rows, get_conn  # noqa: E402

REPO = Path(__file__).resolve().parent.parent.parent

NOTE = ("[Recovered from the 2022-edition CGST Act PDF — this provision's "
        "body was lost in the 2025 bare-law book extraction (known artifact). "
        "Text as substituted by Finance Act 2021 w.e.f. 01.08.2021; verify "
        "later amendments (Finance (No.2) Act 2024 added FY-relaxation "
        "powers) against the official bare act.]")


def main():
    with get_conn() as conn:
        if conn.execute("SELECT 1 FROM chunks WHERE act='cgst_act' AND"
                        " provision_num='44' AND role='parent' AND excluded=0"
                        ).fetchone():
            print("[fix44] already present — nothing to do")
            return
    import pdfplumber
    with pdfplumber.open(str(REPO / "dataset/download (1).pdf")) as pdf:
        t = pdf.pages[47].extract_text() or ""
    a = t.find("44. Annual return")
    b = t.find("45. Final return")
    body = "Section " + t[a:b if b > a else None].strip()
    body = re.sub(r"\n?Page \d+ of \d+.*", "", body)
    assert "self-certified reconciliation" in body and len(body) > 600
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT OR REPLACE INTO nodes (node_id, kind, act, num, label,"
            " heading, seq) VALUES ('cgst_act/s-44','section','cgst_act','44',"
            "'Section 44','Annual return',0)")
        npk = cur.lastrowid
        cur = conn.execute(
            "INSERT INTO chunks (node_id, role, title, path, text, doc_type,"
            " scope, act, provision_type, provision_num, edition,"
            " effective_from, excluded) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,0)",
            (npk, "parent", "Section 44, CGST Act — Annual return",
             "CGST Act > Section 44 (Annual return)", body + "\n\n" + NOTE,
             "act", "global", "cgst_act", "section", "44", "2022",
             "2021-08-01"))
        fts_add_rows(conn, [cur.lastrowid])
    print(f"[fix44] inserted ({len(body)} chars). Pin maps rebuild on next "
          "process start — restart uvicorn.")


if __name__ == "__main__":
    main()
