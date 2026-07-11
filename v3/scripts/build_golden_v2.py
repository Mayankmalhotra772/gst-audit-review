"""Build eval/golden_v2.json — balanced benchmark (2026-07-11 design).

Composition (~230): section_lookup 40 · rule_lookup 30 · notification 25 ·
circular 15 · instruction 15 · judgment_issue 20 · judgment_exact 8 ·
paraphrased 40 · timeline 20 · multi_hop 15.

Grounding rules:
- lookup/instrument/judgment/multi_hop entries are GENERATED from the DB —
  the gold label provably exists in the corpus.
- paraphrased/timeline entries are hand-curated (audit-objection phrasing)
  with MULTI-AUTHORITY expected lists (OR semantics); every expected label is
  verified against the DB before writing — unverifiable entries are dropped
  with a warning.
- judgment tasks are SPLIT: judgment_exact (case named in query → that case)
  vs judgment_issue (fact pattern → any of several verified cases).
Old golden.json / holdout.json stay FROZEN as regression sets.
"""
from __future__ import annotations

import json
import random
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gstrag3.config import settings  # noqa: E402

REPO = Path(__file__).resolve().parent.parent.parent
random.seed(42)

# ---------------- hand-curated: paraphrased (audit-objection register) ------
# expected = multi-authority OR lists; every label verified against DB below.
PARAPHRASED = [
    ("ITC availed in GSTR-3B exceeds credit reflected in GSTR-2B",
     ["Rule 36", "Section 16", "Rule 88D"]),
    ("Supplier did not file GSTR-1 and the recipient's credit is not appearing in 2B",
     ["Rule 36", "Section 16", "Rule 37A"]),
    ("Turnover declared in GSTR-1 does not match GSTR-3B",
     ["Section 37", "Section 59", "Rule 88C"]),
    ("ITC claimed on invoices older than the September deadline of the next year",
     ["Section 16"]),
    ("Credit availed but payment to supplier not made within 180 days",
     ["Section 16", "Rule 37"]),
    ("ITC claimed on motor vehicles used for directors' travel",
     ["Section 17"]),
    ("ITC on food, beverages and outdoor catering for employees",
     ["Section 17"]),
    ("Common credit used for taxable and exempt supplies not reversed proportionately",
     ["Section 17", "Rule 42", "Rule 43"]),
    ("Tax collected from customers but not deposited with the government",
     ["Section 76"]),
    ("No opportunity of personal hearing was given before passing the adverse order",
     ["Section 75"]),
    ("Order passed beyond the limitation period for issuing notice",
     ["Section 73", "Section 74"]),
    ("Suppression of taxable turnover detected during audit with intent to evade",
     ["Section 74"]),
    ("Registered person failed to file returns for six consecutive months",
     ["Section 29", "Rule 22"]),
    ("Application to restore registration cancelled for non-filing",
     ["Section 30", "Rule 23"]),
    ("Interest on tax paid late through the electronic cash ledger",
     ["Section 50", "Rule 88B"]),
    ("Refund of unutilised ITC on account of inverted duty structure",
     ["Section 54", "Rule 89"]),
    ("Refund claim filed after two years from the relevant date",
     ["Section 54"]),
    ("Export made without payment of tax under LUT but refund of ITC pending",
     ["Section 54", "Rule 96A", "Rule 89"]),
    ("Goods in transit intercepted without an e-way bill",
     ["Rule 138", "Section 129"]),
    ("Vehicle detained and penalty demanded for expired e-way bill",
     ["Section 129"]),
    ("Issuing invoices without any actual supply of goods to pass on credit",
     ["Section 122", "Section 132"]),
    ("Fake firms created to fraudulently avail and pass input tax credit",
     ["Section 132", "Section 122"]),
    ("Blocking of electronic credit ledger by the Commissioner",
     ["Rule 86A"]),
    ("Provisional attachment of bank account during investigation",
     ["Section 83"]),
    ("Composition dealer collected tax from customers",
     ["Section 10"]),
    ("Turnover exceeded the threshold but the supplier did not obtain registration",
     ["Section 22", "Section 25"]),
    ("Liability under reverse charge on services of an advocate not discharged",
     ["Section 9", "src:13/2017"]),
    ("GTA services received but tax not paid under reverse charge",
     ["Section 9", "src:13/2017"]),
    ("Annual return not filed by the due date",
     ["Section 44", "Rule 80"]),
    ("Reconciliation statement shows unexplained difference between books and returns",
     ["Section 44", "Rule 80"]),
    ("Goods sent for job work not returned within the prescribed period",
     ["Section 143", "Section 19"]),
    ("Stock transferred to a branch in another State without paying IGST",
     ["Section 7", "Section 25"]),
    ("Discount given after supply through credit notes reduced taxable value",
     ["Section 15", "Section 34"]),
    ("Recovery proceedings initiated for self-assessed tax declared in returns",
     ["Section 75", "Section 79"]),
    ("Summons issued to produce documents during an enquiry",
     ["Section 70"]),
    ("Goods seized during search of business premises without recording reasons",
     ["Section 67"]),
    ("Best judgment assessment done because returns were not filed",
     ["Section 62"]),
    ("Audit by the department commenced at the taxpayer's premises",
     ["Section 65"]),
    ("Special audit ordered on direction of the Commissioner",
     ["Section 66"]),
    ("Advance received for services but tax not paid at time of receipt",
     ["Section 13"]),
]

# ---------------- hand-curated: timeline / as_of ---------------------------
TIMELINE = [
    ("What percentage of unmatched ITC could be claimed under rule 36(4) as on 15-06-2021",
     ["Rule 36"], "2021-06-15"),
    ("rule 36 CGST as it existed on 01-03-2019", ["Rule 36"], "2019-03-01"),
    ("Section 38 CGST as on 01-01-2020", ["Section 38"], "2020-01-01"),
    ("Section 44 annual return provision as it stood in FY 2019-20",
     ["Section 44"], "2020-03-31"),
    ("Rule 61 as applicable for returns of March 2020", ["Rule 61"], "2020-03-31"),
    ("Section 50 interest provision as on 01-06-2020", ["Section 50"], "2020-06-01"),
    ("e-way bill rule as it existed on 01-02-2018", ["Rule 138"], "2018-02-01"),
    ("Rule 89 refund application rule as on 30-09-2019", ["Rule 89"], "2019-09-30"),
    ("Section 16(4) time limit for availing ITC as on 30-11-2021",
     ["Section 16"], "2021-11-30"),
    ("Rule 96A export under LUT as on 01-10-2017", ["Rule 96A"], "2017-10-01"),
    ("Section 129 detention provision before the 2021 amendment",
     ["Section 129"], "2021-01-01"),
    ("Rule 46 invoice particulars as on 01-04-2021", ["Rule 46"], "2021-04-01"),
    ("Section 30 revocation time limit as on 01-01-2021", ["Section 30"], "2021-01-01"),
    ("Rule 23 revocation procedure as on 01-01-2021", ["Rule 23"], "2021-01-01"),
    ("Section 54 refund provision as on 01-02-2019", ["Section 54"], "2019-02-01"),
    ("Rule 86A credit blocking power when introduced", ["Rule 86A"], "2020-01-01"),
    ("composition scheme turnover limit under section 10 as on 01-04-2019",
     ["Section 10"], "2019-04-01"),
    ("Section 62 best judgment assessment as on 01-01-2024", ["Section 62"], "2024-01-01"),
    ("Rule 88C when was it inserted", ["Rule 88C"], None),
    ("When was rule 36(4) amended and what changed", ["Rule 36"], None),
]


def _exists_provision(conn, label: str) -> bool:
    m = re.match(r"(Section|Rule)\s+(\d+[A-Z]*)$", label)
    if not m:
        return True                     # src:/other handled elsewhere
    ptype = "section" if m.group(1) == "Section" else "rule"
    return conn.execute(
        "SELECT 1 FROM chunks WHERE provision_type=? AND provision_num=?"
        " AND excluded=0 LIMIT 1", (ptype, m.group(2))).fetchone() is not None


def main():
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    q = conn.execute
    out: list[dict] = []
    qid = 0

    def add(cat, query, expected, as_of=None):
        nonlocal qid
        qid += 1
        e = {"id": qid, "category": cat, "query": query, "expected": expected}
        if as_of:
            e["as_of"] = as_of
        out.append(e)

    # ---- section/rule lookup (generated from real headings) ----
    def lookups(ptype, act_like, n, cat):
        rows = q("SELECT DISTINCT provision_num, title FROM chunks"
                 " WHERE provision_type=? AND act LIKE ? AND role='parent'"
                 " AND excluded=0 AND title LIKE '%—%'", (ptype, act_like)).fetchall()
        rows = [r for r in rows if len(r["title"].split("—")[1].strip()) > 15]
        random.shuffle(rows)
        for r in rows[:n]:
            heading = r["title"].split("—")[1].strip().rstrip(".")
            label = f"{'Section' if ptype == 'section' else 'Rule'} {r['provision_num']}"
            add(cat, heading, [label])

    lookups("section", "cgst_act", 30, "section_lookup")
    lookups("section", "igst_act", 6, "section_lookup")
    lookups("section", "utgst_act", 4, "section_lookup")
    lookups("rule", "cgst_rules", 30, "rule_lookup")

    # ---- instruments (query from subject text; expected = its source file) ----
    def instruments(itype, n, cat):
        rows = q("SELECT c.instrument_no, c.issued_date, c.text, s.filename"
                 " FROM chunks c JOIN sources s ON s.id=c.source_id"
                 " WHERE c.instrument_type=? AND c.role='parent'"
                 " AND c.instrument_no != '' AND length(c.text) > 400",
                 (itype,)).fetchall()
        random.shuffle(rows)
        used = set()
        for r in rows:
            if len(used) >= n:
                break
            if r["instrument_no"] in used:
                continue
            # 2026-07-11 rebuild: the DISTINCTIVE part of a Taxmann subject is
            # the TAIL after the last ' - ' (the operative description); the
            # head is statutory boilerplate ('SECTION 9 OF THE CGST ACT…')
            # shared by dozens of instruments — head-built queries were
            # non-unique and statute-dominated.
            subj = " ".join(r["text"].split("\n")[0].split())
            parts = [p.strip() for p in re.split(r"\s[-–]\s", subj) if p.strip()]
            tail = parts[-1] if parts else ""
            if len(tail) < 25 or tail.upper().startswith(("SECTION", "RULE")):
                continue
            # 2026-07-11: reject BOILERPLATE tails — 'Central Tax, Dated …',
            # 'F. No. …', 'Notification No. …' are unanswerable-by-design
            # (dozens of instruments share them); prefer the previous segment
            # if it is descriptive, else skip the doc.
            _boiler = re.compile(
                r"(?i)^(central tax|integrated tax|union territory tax|"
                r"f\.?\s*no|notification no|circular no|instruction no|"
                r"order no|dated\b|\[?cbec|\[?cbic|"
                r"amendment in notification|corrigendum)")
            # OCR-garbled tails ('I 9. Gst/Inv/…'): need ≥3 real words
            if len(re.findall(r"[A-Za-z]{3,}", tail)) < 3:
                continue
            if _boiler.match(tail):
                tail = parts[-2].strip() if len(parts) >= 2 else ""
                if (len(tail) < 25 or _boiler.match(tail)
                        or tail.upper().startswith(("SECTION", "RULE"))):
                    continue
            yr = (r["issued_date"] or "")[:4]
            query = f"{itype.replace('_', ' ')} regarding {tail.title()[:110]}"
            if yr:
                query += f" ({yr})"
            used.add(r["instrument_no"])
            add(cat, query, [f"src:{r['instrument_no']}",
                             f"src:{r['filename'][:40]}"])
    instruments("notification", 25, "notification")
    instruments("circular", 15, "circular")
    instruments("instruction", 15, "instruction")

    # ---- judgments: exact (case named) + issue (topic → several cases) ----
    jrows = q("SELECT c.title, s.filename FROM chunks c JOIN sources s"
              " ON s.id=c.source_id WHERE c.doc_type='judgment' AND c.role='parent'"
              " AND c.tax_family != 'legacy' AND c.title LIKE '% v. %'").fetchall()
    random.shuffle(jrows)
    for r in jrows[:8]:
        pname = r["title"].split(" v. ")[0].strip()
        if len(pname) < 6:
            continue
        add("judgment_exact",
            f"What did the court hold in {r['title'].split(' (')[0]}?",
            [f"src:{pname[:30]}"])
    topics = [("e-way bill expired detention", "e-way"),
              ("cancellation of registration restored", "cancell"),
              ("refund of unutilised input tax credit", "refund"),
              ("personal hearing natural justice violation", "hearing"),
              ("provisional attachment of bank account", "attach"),
              ("arrest during GST investigation", "arrest"),
              ("blocking of electronic credit ledger", "credit ledger"),
              ("show cause notice vague or without reasons", "show cause"),
              ("transitional credit TRAN-1", "TRAN"),
              ("anti-profiteering", "profiteer")]
    for topic, kw in topics:
        # 2026-07-11 rebuild: expected lists must be WIDE (retriever picks
        # from the full corpus — a 5-name list from a snapshot produced
        # false misses like VKC Footsteps 'missing' on refund). Match the
        # keyword in the HEADNOTE (parent) only, take up to 40 party names.
        cases = q("SELECT c.title FROM chunks c WHERE c.doc_type='judgment'"
                  " AND c.role='parent' AND c.text LIKE ? LIMIT 40",
                  (f"%{kw}%",)).fetchall()
        exp = []
        for c in cases:
            p = c["title"].split(" v. ")[0].strip()
            if len(p) >= 8 and p[:26] not in str(exp):
                exp.append(f"src:{p[:26]}")
        if len(exp) >= 8:
            # expect_kw: issue-based criterion (harness 2026-07-11) — ANY
            # retrieved judgment whose text carries the topic keyword counts;
            # the name list stays as a secondary criterion.
            add("judgment_issue", f"judgments on {topic}", exp[:40])
            out[-1]["expect_kw"] = [kw]
            add("judgment_issue", f"case law where {topic} was considered", exp[:40])
            out[-1]["expect_kw"] = [kw]

    # ---- multi-hop: amendments ↔ notifications (from the real graph) ----
    am = q("""SELECT n.label, n.act, a.instrument, a.amend_type, a.effective_from,
                     c.instrument_no
              FROM amendments a JOIN nodes n ON n.id=a.node_id
              LEFT JOIN chunks c ON c.id=a.instrument_chunk_id
              WHERE a.instrument_chunk_id IS NOT NULL AND a.effective_from != ''
              ORDER BY RANDOM() LIMIT 40""").fetchall()
    seen_mh = set()
    for r in am:
        if len(seen_mh) >= 15:
            break
        key = (r["label"], r["instrument_no"])
        if key in seen_mh or not r["instrument_no"]:
            continue
        seen_mh.add(key)
        act = "CGST Rules" if "rules" in r["act"] else "CGST Act"
        add("multi_hop",
            f"Which notification {r['amend_type']} {r['label']} of the {act} "
            f"and what does that notification say?",
            [f"src:{r['instrument_no']}", r["label"]])

    # ---- curated sets (verify labels against DB) ----
    for query, exp in PARAPHRASED:
        ok = all(_exists_provision(conn, e) for e in exp if not e.startswith("src:"))
        if not ok:
            print(f"[skip] unverifiable: {query[:50]}")
            continue
        add("paraphrased", query, exp)
    for query, exp, as_of in TIMELINE:
        if all(_exists_provision(conn, e) for e in exp):
            add("timeline", query, exp, as_of)

    from collections import Counter
    print(Counter(e["category"] for e in out), "total:", len(out))
    dest = REPO / "eval/golden_v2.json"
    json.dump({"_about": "Balanced V3 benchmark (2026-07-11). Multi-authority "
               "expected (OR). judgment_exact vs judgment_issue split. "
               "golden.json/holdout.json remain FROZEN regression sets.",
               "queries": out}, open(dest, "w"), indent=1)
    print("wrote", dest)


if __name__ == "__main__":
    main()
