#!/usr/bin/env python3
"""Curated verified-corrections ingest — moves the hand-verified amendment
timelines OUT of the chat system prompts and INTO the corpus, so they arrive
via retrieval only when relevant (2026-07-06; prompts were carrying ~2K
tokens of facts on every request).

Append-only generations: re-running with changed text bumps the source
generation, marks old chunks excluded, inserts + FTS-indexes + embeds the new
ones. Unchanged content is a no-op.

Run from v2/:  python3 scripts/ingest_corrections.py
"""
from __future__ import annotations

import hashlib
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gstrag.config import settings                      # noqa: E402
from gstrag.db import fts_add_rows, get_conn, init_db, now  # noqa: E402

FILENAME = "curated-gst-corrections.md"
LABEL = "Curated GST Corrections"

_PREFIX = ("Curated verified note (maintained by the project; authoritative "
           "over model memory — follow it exactly). ")

CORRECTIONS: list[dict] = [
    {
        "title": "Rule 36(4) provisional ITC — verified amendment timeline",
        "keywords": "rule 36(4), provisional credit, ITC restriction, 20%, 10%, 5%, GSTR-2B matching, notification 49/2019, 75/2019, 94/2020, 40/2021",
        "text": _PREFIX + "Rule 36(4) CGST Rules (provisional ITC for invoices "
        "not uploaded by the supplier) timeline: 20% of eligible uploaded "
        "credit w.e.f. 09.10.2019 (Ntf 49/2019-CT); 10% w.e.f. 01.01.2020 "
        "(Ntf 75/2019-CT); 5% w.e.f. 01.01.2021 (Ntf 94/2020-CT); from "
        "01.01.2022 (Ntf 40/2021-CT) no provisional credit at all — ITC only "
        "for invoices communicated in GSTR-2B, aligned with Section "
        "16(2)(aa) (Finance Act 2021, effective 01.01.2022 via Ntf "
        "39/2021-CT). Rule 36(4) was AMENDED into the GSTR-2B form — it was "
        "never omitted and still exists. Never present a superseded "
        "percentage as the current rule.",
    },
    {
        "title": "Section 16(4) ITC time limit and 16(5)/(6) — verified timeline",
        "keywords": "section 16(4), time limit ITC, 30 November, September return, finance act 2022, notification 18/2022, section 16(5), 16(6), finance (no. 2) act 2024, 17/2024, retrospective",
        "text": _PREFIX + "Section 16(4) CGST (last date to take ITC): "
        "original = due date of the September return following the financial "
        "year. Changed to 30 NOVEMBER following the FY by the Finance Act "
        "2022, notified w.e.f. 01.10.2022 (Ntf 18/2022-CT), applicable from "
        "FY 2021-22 claims onwards. There were NO intermediate 16(4) "
        "amendments — Ntf 49/2019, 75/2019 and 94/2020 are Rule 36(4) "
        "instruments and must never be cited for 16(4); Ntf 39/2021-CT "
        "notified Section 16(2)(aa) w.e.f. 01.01.2022, not the 30-Nov "
        "change. Sections 16(5) and 16(6) were inserted by the Finance "
        "(No. 2) Act 2024 (Ntf 17/2024-CT), retrospective from 01.07.2017: "
        "16(5) permits ITC of FY 2017-18 to 2020-21 in any return filed up "
        "to 30.11.2021; 16(6) covers revoked-then-restored registrations.",
    },
    {
        "title": "E-invoicing threshold (Rule 48(4)) — verified timeline",
        "keywords": "e-invoicing, e-invoice, IRN, invoice registration portal, turnover threshold, 500 crore, 100 crore, 50 crore, 20 crore, 10 crore, 5 crore, notification 13/2020, 61/2020, 88/2020, 05/2021, 01/2022, 17/2022, 10/2023",
        "text": _PREFIX + "E-invoicing threshold under Rule 48(4) CGST Rules: "
        "mandated at ≥₹100cr by Ntf 13/2020-CT dt. 21.03.2020, raised to "
        "₹500cr before rollout on 01.10.2020 (Ntf 61/2020-CT dt. 30.07.2020, "
        "adding the SEZ-unit exclusion); ₹100cr from 01.01.2021 (Ntf "
        "88/2020-CT dt. 10.11.2020); ₹50cr from 01.04.2021 (Ntf 05/2021-CT "
        "dt. 08.03.2021); ₹20cr from 01.04.2022 (Ntf 01/2022-CT dt. "
        "24.02.2022); ₹10cr from 01.10.2022 (Ntf 17/2022-CT dt. 01.08.2022); "
        "₹5cr from 01.08.2023 (Ntf 10/2023-CT dt. 10.05.2023) — CURRENT. "
        "Test: aggregate turnover in ANY preceding financial year from "
        "2017-18 onwards. Excluded categories (SEZ units, banks/insurers/"
        "NBFC, GTA, passenger transport, cinema admission, and government "
        "departments/local authorities per Ntf 23/2021-CT) continue. Never "
        "present the ₹500cr rollout value as current.",
    },
    {
        "title": "GSTR-3B late fee (Section 47) — verified caps timeline",
        "keywords": "late fee, GSTR-3B, section 47, notification 64/2017, 76/2018, 52/2020, 19/2021, amnesty, cap, nil return",
        "text": _PREFIX + "Late fee for delayed GSTR-3B (Section 47 CGST): "
        "statutory = ₹100 CGST + ₹100 SGST per day, capped ₹5,000 each Act. "
        "Reduced by Ntf 64/2017-CT to ₹25+₹25 per day (nil return ₹10+₹10). "
        "COVID amnesty Ntf 52/2020-CT: for Jul-2017–Jul-2020 returns filed "
        "by 30.09.2020, nil-liability fee ₹0, otherwise capped ₹500 total. "
        "CURRENT structure from June 2021 (Ntf 19/2021-CT): daily rates "
        "unchanged, caps by aggregate turnover — nil return ₹500 total; "
        "AATO ≤₹1.5cr ₹2,000; ₹1.5-5cr ₹5,000; >₹5cr ₹10,000. The Finance "
        "Act 2020 did NOT restructure GSTR-3B late fee.",
    },
    {
        "title": "Supplier non-filing and ITC (Section 16(2)(aa)) — verified position",
        "keywords": "supplier not uploaded invoice, GSTR-1, GSTR-2B, 16(2)(aa), 16(2)(ba), circular 183/15/2022, circular 193/05/2023, ITC denial, condition precedent",
        "text": _PREFIX + "Supplier non-filing, answer PERIOD-WISE: for tax "
        "periods from 01.01.2022, Section 16(2)(aa) read with Rule 36(4) "
        "makes GSTR-2B reflection a mandatory statutory CONDITION — if the "
        "supplier has not reported the invoice, ITC is NOT available even if "
        "the supplier otherwise paid tax; it is not a mere procedural "
        "facilitator. Circular No. 183/15/2022-GST gives transitional "
        "verification relief for FY 2017-18 and 2018-19 ONLY; Circular No. "
        "193/05/2023-GST extends that procedure to 01.04.2019–31.12.2021 "
        "subject to the Rule 36(4) caps then in force. Pre-2(aa) "
        "'substantive right' rulings must not be applied to post-01.01.2022 "
        "periods. Lead with Section 16(2)(aa) as the operative condition.",
    },
    {
        "title": "Section 74A CGST — verified summary",
        "keywords": "section 74A, unified demand, determination of tax, FY 2024-25, finance (no. 2) act 2024, notification 17/2024, section 73, section 74",
        "text": _PREFIX + "Section 74A CGST EXISTS: inserted by the Finance "
        "(No. 2) Act, 2024, notified w.e.f. 01.11.2024 (Ntf 17/2024-CT). It "
        "is the unified provision for determination of tax not paid, short "
        "paid, erroneously refunded, or ITC wrongly availed/utilised for FY "
        "2024-25 onwards, replacing the separate Section 73 (non-fraud) and "
        "Section 74 (fraud) routes for those periods; fraud vs non-fraud now "
        "drives penalty tier and time limits within 74A. Sections 73/74 "
        "continue to govern periods up to FY 2023-24. Never deny 74A's "
        "existence.",
    },
    {
        "title": "Section 17(5) blocked credits — verified clause map",
        "keywords": "section 17(5), blocked credit, motor vehicles, works contract, construction, personal consumption, gifts, free samples, composition, 74 129 130, exempt supplies apportionment 17(2), rule 42, rule 43",
        "text": _PREFIX + "Section 17(5) CGST clause map: (a) motor vehicles "
        "≤13 seats (exceptions: further supply, passenger transport, driving "
        "training); (aa) vessels/aircraft; (ab) insurance/servicing/repair "
        "of those; (b) food & beverages, outdoor catering, beauty treatment, "
        "health services, club & fitness memberships, travel benefits to "
        "employees (exception: same-category onward supply / statutory "
        "obligation); (c) works contract services for immovable property "
        "other than plant & machinery, unless for further supply of works "
        "contract; (d) goods or services for construction of immovable "
        "property on own account; (e) composition-scheme supplies; (f) "
        "supplies received by a non-resident taxable person; (g) personal "
        "consumption; (h) goods lost, stolen, destroyed, written off or "
        "disposed as gifts/free samples; (i) tax paid under sections 74, "
        "129, 130 (for periods up to FY 2023-24 per the 2024 amendment). "
        "Section 17(5) has NO 'exempt supplies' clause — exempt "
        "apportionment is Section 17(2)-(3) with Rules 42/43; Rule 31 is a "
        "valuation rule, unrelated to blocked credit.",
    },
    {
        "title": "ITC governing provisions and inverted-duty refund (VKC) — verified",
        "keywords": "input tax credit provisions, section 16 eligibility, section 17 apportionment, section 49 utilisation, 49A, 49B, rule 88A, inverted duty structure, section 54(3), VKC Footsteps, supreme court, rule 89(5), input services refund",
        "text": _PREFIX + "ITC governing provisions: eligibility/conditions "
        "= Section 16; apportionment & blocked credits = Section 17; payment "
        "& utilisation = Section 49, order of utilisation = Sections 49A/49B "
        "and Rule 88A (IGST credit exhausted first, w.e.f. 01.02.2019, CGST "
        "Amendment Act 2018). Section 9 is levy & collection / reverse "
        "charge — never cite it for ITC; the CGST Act has NO Section 9A or "
        "9B. Inverted duty structure refund: Union of India v. VKC "
        "Footsteps India Pvt Ltd (Supreme Court, 13.09.2021) upheld Section "
        "54(3)(ii) — refund of unutilised ITC is limited to inputs (goods); "
        "input services are excluded (Rule 89(5) formula as amended).",
    },
]


def main() -> None:
    init_db()
    blob = "\n\n".join(c["text"] for c in CORRECTIONS)
    sha = hashlib.sha256(blob.encode()).hexdigest()
    with get_conn() as conn:
        prev = conn.execute(
            "SELECT id, generation, sha256 FROM sources WHERE filename=?"
            " ORDER BY generation DESC LIMIT 1", (FILENAME,)).fetchone()
        if prev and prev["sha256"] == sha:
            print("corrections unchanged — nothing to do")
            return
        gen = (prev["generation"] + 1) if prev else 1
        if prev:
            conn.execute(
                "UPDATE chunks SET excluded=1 WHERE source_id IN"
                " (SELECT id FROM sources WHERE filename=?)", (FILENAME,))
        cur = conn.execute(
            "INSERT INTO sources(filename, path, corpus, sha256, doc_type,"
            " label, effective_from, generation, pages, chunks, ingested_at)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (FILENAME, FILENAME, "context", sha, "guideline", LABEL,
             now()[:10], gen, 0, len(CORRECTIONS), now()))
        sid = cur.lastrowid
        ids: list[int] = []
        for i, c in enumerate(CORRECTIONS):
            cur = conn.execute(
                "INSERT INTO chunks(node_id, version, source_id, seq, level,"
                " title, text, doc_type, scope, keywords, effective_from)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (f"curated_corrections__g{gen}__{i}", 1, sid, i, "document",
                 c["title"], c["text"], "guideline", "global",
                 c["keywords"], now()[:10]))
            ids.append(cur.lastrowid)
        fts_add_rows(conn, ids)

    # embed + upsert vectors (same recipe as the main export)
    from sentence_transformers import SentenceTransformer

    from gstrag.embed import doc_embed_text
    from gstrag.index.qdrant_index import QdrantIndex
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    ph = ",".join("?" * len(ids))
    rows = conn.execute(
        f"SELECT id, title, summary, keywords, questions, text, doc_type"
        f" FROM chunks WHERE id IN ({ph})", ids).fetchall()
    model = SentenceTransformer(settings.embed_model)
    vecs = model.encode([doc_embed_text(dict(r)) for r in rows],
                        normalize_embeddings=True)
    QdrantIndex().upsert([(r["id"], v.tolist(), r["id"], r["doc_type"])
                          for r, v in zip(rows, vecs)])
    print(f"ingested generation {gen}: {len(ids)} correction chunks"
          " (+FTS, +vectors)")


if __name__ == "__main__":
    main()
