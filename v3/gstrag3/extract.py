"""S1a — page extraction with footnote-zone separation (plan.md S1.2).

Body font = 9.0pt, footnotes = 8.0pt, superscript markers ≈ 5-7pt (probed on
the 2025 bare-law book). Per page → clean body text (footnotes REMOVED),
footnote entries [{marker, text}], marker positions in the body.

Runnable as a chunked background job:
    python -m gstrag3.extract <pdf> <out.jsonl> [start_page] [end_page]
Appends one JSON line per page; resumable (skips pages already in out file).
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

_FOOTER_RE = re.compile(r"^\s*\d{0,4}\s*GST\s*&\s*Indirect Taxes Committee\s*$", re.I)
_RUNHEAD_RE = re.compile(
    r"^\s*(Ch(apter)?[-\s].{0,60}(Sec|Rule)s?\s*[\d\sA-Z&,-]{1,20}"
    r"|The (Central|Integrated|Union Territory|Goods and Services Tax \(Compensation).{0,80}(Act|Rules),?\s*2017.{0,20}"
    r"|CGST (Act|Rules)\s*\d*)\s*$", re.I)
_FN_ENTRY_RE = re.compile(r"^\s*(\d{1,3})\s*[. ]\s*(?=[A-Z“\"(\[])")


def _group_lines(chars: list[dict]) -> list[list[dict]]:
    rows: dict[int, list[dict]] = defaultdict(list)
    for c in chars:
        rows[round(c["top"] / 3.5)].append(c)
    return [sorted(rows[y], key=lambda c: c["x0"]) for y in sorted(rows)]


def _line_text(ln: list[dict]) -> str:
    out, prev = [], None
    for c in ln:
        if prev is not None and c["x0"] - prev > 1.2:
            out.append(" ")
        out.append(c["text"])
        prev = c["x1"]
    return "".join(out)


def split_page(page) -> dict:
    """→ {body, footnotes:[{marker,text}], markers:[{marker,offset}]}

    Superscript markers usually land on their OWN y-line (raised baseline):
    a tiny pure-digit line is a BODY marker when the next non-tiny line is
    body-sized, else it is the marker of the following footnote entry."""
    chars = [c for c in page.chars if c.get("text", "").strip() or c.get("text") == " "]
    if not chars:
        return {"body": "", "footnotes": [], "markers": []}
    body_size = statistics.mode(round(c["size"]) for c in chars)
    fn_cut = body_size - 0.5

    lines = _group_lines(chars)
    kinds: list[str] = []                        # body|fn|tiny
    for ln in lines:
        sz = statistics.mode(round(c["size"]) for c in ln)
        txt = _line_text(ln).strip()
        if sz >= body_size:
            kinds.append("body")
        elif txt.isdigit() and len(txt) <= 3:
            kinds.append("tiny")
        else:
            kinds.append("fn")

    def _next_solid(i: int) -> str:
        for j in range(i + 1, len(lines)):
            if kinds[j] != "tiny":
                return kinds[j]
        return "fn"

    body_parts: list[str] = []
    markers: list[dict] = []
    fn_lines: list[str] = []
    pending_fn_marker = ""
    offset = 0
    for i, ln in enumerate(lines):
        kind = kinds[i]
        if kind == "tiny":
            digits = _line_text(ln).strip()
            if _next_solid(i) == "body":
                markers.append({"marker": digits, "offset": offset})
            else:
                pending_fn_marker = digits
            continue
        if kind == "body":
            # inline tiny digits within a body line: strip + record
            run, run_at = "", None
            clean, prev = [], None
            for c in ln:
                if c["size"] < fn_cut and c["text"].isdigit():
                    run += c["text"]
                    if run_at is None:
                        run_at = len("".join(clean))
                    continue
                if run:
                    markers.append({"marker": run, "offset": offset + run_at})
                    run, run_at = "", None
                if prev is not None and c["x0"] - prev > 1.2:
                    clean.append(" ")
                clean.append(c["text"])
                prev = c["x1"]
            if run:
                markers.append({"marker": run, "offset": offset + (run_at or 0)})
            line = "".join(clean).rstrip()
            # Strip footers + running headers — but NEVER all-caps lines:
            # act body dividers ('THE CENTRAL ... ACT, 2017') are CAPS, real
            # running headers are Title Case.
            if _FOOTER_RE.match(line) or (
                    _RUNHEAD_RE.match(line) and line != line.upper()):
                continue
            body_parts.append(line)
            offset += len(line) + 1
        else:                                    # footnote text line
            txt = _line_text(ln).strip()
            if not txt or _FOOTER_RE.match(txt):
                continue
            if pending_fn_marker:
                fn_lines.append(f"{pending_fn_marker} {txt}")
                pending_fn_marker = ""
            else:
                fn_lines.append(txt)

    entries: list[dict] = []
    for txt in fn_lines:
        m = _FN_ENTRY_RE.match(txt)
        if m:
            entries.append({"marker": m.group(1), "text": txt[m.end():].strip()})
        elif entries:
            entries[-1]["text"] += " " + txt
        else:                                    # page-spanning continuation
            entries.append({"marker": "", "text": txt})
    return {"body": "\n".join(body_parts), "footnotes": entries, "markers": markers}


def extract_pages(pdf_path: Path, out_path: Path, start: int = 0,
                  end: int | None = None) -> int:
    import pdfplumber
    done: set[int] = set()
    if out_path.exists():
        for line in open(out_path, encoding="utf-8"):
            try:
                done.add(json.loads(line)["page"])
            except Exception:
                pass
    n = 0
    with pdfplumber.open(str(pdf_path)) as pdf, \
            open(out_path, "a", encoding="utf-8") as f:
        last = min(end or len(pdf.pages), len(pdf.pages))
        for i in range(start, last):
            if (i + 1) in done:
                continue
            rec = split_page(pdf.pages[i])
            rec["page"] = i + 1
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
            if n % 25 == 0:
                f.flush()
                print(f"[extract] {i + 1}/{last}", flush=True)
    return n


def load_extract(out_path: Path) -> list[dict]:
    recs = {json.loads(l)["page"]: json.loads(l)
            for l in open(out_path, encoding="utf-8")}
    return [recs[p] for p in sorted(recs)]


if __name__ == "__main__":
    pdf, out = Path(sys.argv[1]), Path(sys.argv[2])
    s = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    e = int(sys.argv[4]) if len(sys.argv) > 4 else None
    print("wrote", extract_pages(pdf, out, s, e), "pages")
