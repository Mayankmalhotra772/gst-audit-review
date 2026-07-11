"""S1b — legal hierarchy parser (plan.md S1.3-S1.4).

Input: page records from extract.py (clean body, footnotes, markers).
Output: Node tree per act + footnote entries anchored to nodes.

Act segmentation + heading regex carried from V2 (debugged 2026-07-10):
N[-prefix substituted headings, ■ bullets, 'read as:' historical filter,
same-line-page-range TOC rejection.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# ---------------- act segmentation (V2-proven) ----------------

ACT_DIVIDERS: list[tuple[str, re.Pattern]] = [
    ("cgst_act", re.compile(r"THE\s+CENTRAL\s+GOODS\s+AND\s+SERVICES\s+TAX\s+ACT,?\s*2017")),
    ("cgst_rules", re.compile(r"THE\s+CENTRAL\s+GOODS\s+AND\s+SERVICES\s+TAX\s+RULES,?\s*2017")),
    ("igst_act", re.compile(r"THE\s+INTEGRATED\s+GOODS\s+AND\s+SERVICES\s+TAX\s+ACT,?\s*2017")),
    ("igst_rules", re.compile(r"THE\s+INTEGRATED\s+GOODS\s+AND\s+SERVICES\s+TAX\s+RULES,?\s*2017")),
    ("utgst_act", re.compile(r"THE\s+UNION\s+TERRITORY\s+GOODS\s+AND\s+SERVICES\s+TAX\s+ACT,?\s*2017")),
    ("compensation_act", re.compile(
        r"THE\s+GOODS\s+AND\s+SERVICES\s+TAX\s+\(COMPENSATION\s+TO\s+STATES\)\s*ACT,?\s*2017")),
    ("constitution_amendment", re.compile(
        r"THE\s+CONSTITUTION\s+\(ONE\s+HUNDRED\s+AND\s+FIRST\s+AMENDMENT\)")),
]
_PAGE_RANGE_RE = re.compile(r"\d+\s*[–—-]\s*\d+")

# prefix: extract.py strips superscript digits, so substituted headings
# surface as '[Section 38.' (bare bracket) — allow digits?bracket? both.
HEADING_RE = re.compile(
    r"(?m)^\s*[*•■□▪◆●♦]?\s*(?:\d{1,3})?\[?\s*"
    r"((?:Section|SECTION|Rule|RULE)\s+\d+[A-Z]?(?:\s*[.\-—:]|\s+[A-Z])"
    r"|(?:Chapter|CHAPTER|Schedule|SCHEDULE)\s+(?:[IVXLCDM]+|\d+)\b(?!,)(?!\s+[a-z])[^\n]{0,80})")
_READ_AS_RE = re.compile(r'read\s+as\s*:?\s*[-–—]?\s*["“\[]?\s*$', re.I)
_HEAD_TAIL_RE = re.compile(r"(?i)^(section|rule)\s+\d+[A-Z]?\s*[.\-—:]?\s*(.{0,100}?)\s*[.\-—:]?\s*$")

# ---------------- sub-structure (plan.md S1.3) ----------------

_SUB_RES: list[tuple[str, re.Pattern]] = [
    ("subsection", re.compile(r"(?m)^\s*(?:\d{1,3})?\[?\((\d+[A-Z]?)\)\s")),
    ("clause", re.compile(r"(?m)^\s*(?:\d{1,3})?\[?\(([a-z]{1,3})\)\s")),
    ("proviso", re.compile(r"(?m)^\s*(?:\d{1,3})?\[?\s*(Provided)\s+(?:that|further|also)\b")),
    ("explanation", re.compile(r"(?m)^\s*(?:\d{1,3})?\[?\s*(Explanation)\s*(\d*|[—.\-])")),
    ("illustration", re.compile(r"(?m)^\s*(Illustration)\b")),
]
_ROMAN = set("ivxlc")


@dataclass
class Node:
    node_id: str
    kind: str            # act|chapter|section|rule|schedule|subsection|clause|proviso|explanation|illustration
    act: str
    num: str = ""
    label: str = ""
    heading: str = ""
    seq: int = 0
    char_start: int = 0
    char_end: int = 0
    page_start: int = 0
    page_end: int = 0
    text: str = ""       # own text span (for leaves; sections carry full body)
    children: list["Node"] = field(default_factory=list)
    parent: "Node | None" = None
    footnotes: list[dict] = field(default_factory=list)  # anchored {marker,text,offset}


def join_pages(pages: list[dict]) -> tuple[str, list[tuple[int, int]], list[dict], dict]:
    """→ (full_body, page_offsets[(char,page)], markers_global, footnote_map).
    footnote_map: (page, marker) → text; page-spanning marker-less entries are
    appended to the previous page's last entry."""
    parts: list[str] = []
    offsets: list[tuple[int, int]] = []
    markers: list[dict] = []
    fmap: dict[tuple[int, str], str] = {}
    last_key: tuple[int, str] | None = None
    cursor = 0
    for rec in pages:
        offsets.append((cursor, rec["page"]))
        for m in rec["markers"]:
            markers.append({"marker": m["marker"], "page": rec["page"],
                            "offset": cursor + m["offset"]})
        for e in rec["footnotes"]:
            if e["marker"]:
                key = (rec["page"], e["marker"])
                fmap[key] = e["text"]
                last_key = key
            elif last_key:
                fmap[last_key] += " " + e["text"]
        parts.append(rec["body"])
        cursor += len(rec["body"]) + 1
    return "\n".join(parts), offsets, markers, fmap


def _page_at(offsets: list[tuple[int, int]], pos: int) -> int:
    page = offsets[0][1] if offsets else 1
    for off, pg in offsets:
        if off <= pos:
            page = pg
        else:
            break
    return page


def find_act_segments(full: str) -> list[tuple[int, str]]:
    found: dict[str, int] = {}
    for act, pat in ACT_DIVIDERS:
        for m in pat.finditer(full):
            eol = full.find("\n", m.end())
            rest = full[m.end():eol if eol >= 0 else m.end() + 60]
            if _PAGE_RANGE_RE.search(rest):
                continue
            if act not in found:
                found[act] = m.start()
    return sorted((off, act) for act, off in found.items())


def _kind_of(title: str) -> str:
    t = title.strip().lower()
    for k in ("chapter", "schedule", "rule"):
        if t.startswith(k):
            return k
    return "section"


def _num_of(title: str, kind: str) -> str:
    if kind == "schedule":
        m = re.match(r"(?i)schedule\s+([IVXLCDM]+|\d+)", title.strip())
    elif kind == "chapter":
        m = re.match(r"(?i)chapter\s+([IVXLCDM]+|\d+)", title.strip())
    else:
        m = re.match(r"(?i)(?:section|rule)\s+(\d+[A-Z]?)", title.strip())
    return m.group(1).upper() if m else ""


def _parse_substructure(sec: Node, body: str, base: int) -> None:
    """Split a section/rule body into subsection/clause/proviso/explanation
    children with exact offsets. body EXCLUDES the heading line."""
    events: list[tuple[int, str, str]] = []   # (pos, kind, num)
    for kind, rx in _SUB_RES:
        for m in rx.finditer(body):
            num = m.group(1) if kind in ("subsection", "clause") else ""
            events.append((m.start(), kind, num))
    events.sort()
    if not events:
        return
    # roman-vs-clause disambiguation: '(i)' after a clause run is a subclause;
    # we keep it as clause-level (flat) — nesting subclauses adds little for
    # retrieval and much complexity. Provisos/explanations attach flat too;
    # ORDER preserves legal reading.
    out: list[Node] = []
    for i, (pos, kind, num) in enumerate(events):
        end = events[i + 1][0] if i + 1 < len(events) else len(body)
        if end - pos < 3:
            continue
        seq = len(out)
        if kind == "subsection":
            label = f"{sec.label}({num})"
            nid = f"{sec.node_id}/ss-{num.lower()}"
        elif kind == "clause":
            label = f"{sec.label}({num})"
            nid = f"{sec.node_id}/cl-{num}"
        else:
            label = f"{sec.label} {kind.title()}"
            nid = f"{sec.node_id}/{kind[:4]}-{seq}"
        out.append(Node(
            node_id=nid, kind=kind, act=sec.act, num=num, label=label,
            seq=seq, char_start=base + pos, char_end=base + end,
            text=body[pos:end].strip(), parent=sec))
    # preamble before the first event (chapeau, e.g. 'In this Act, unless...')
    if events and events[0][0] > 20:
        pre = Node(node_id=f"{sec.node_id}/ss-0", kind="subsection", act=sec.act,
                   num="0", label=f"{sec.label} (opening)", seq=-1,
                   char_start=base, char_end=base + events[0][0],
                   text=body[:events[0][0]].strip(), parent=sec)
        out.insert(0, pre)
    for i, n in enumerate(out):
        n.seq = i
    sec.children = out


def parse_book(pages: list[dict]) -> tuple[list[Node], str, list[dict]]:
    """→ (top_nodes, full_body, unanchored_footnotes).
    Anchors each footnote entry to the DEEPEST node containing its marker."""
    full, offsets, markers, fmap = join_pages(pages)
    segs = find_act_segments(full)
    tops: list[Node] = []
    sections: list[Node] = []

    for si, (a, act) in enumerate(segs):
        b = segs[si + 1][0] if si + 1 < len(segs) else len(full)
        matches = [m for m in HEADING_RE.finditer(full, a, b)
                   if not _READ_AS_RE.search(full[max(0, m.start() - 60):m.start()])]
        chapter: Node | None = None
        seen_keys: set[tuple[str, str]] = set()
        for i, m in enumerate(matches):
            title = re.sub(r"[\s.\-—]+$", "", m.group(1).strip()).strip()
            kind = _kind_of(title)
            num = _num_of(title, kind)
            start = m.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else b
            body = full[start:end].strip()
            if len(body) < 60:
                continue
            key = (kind, num)
            if kind in ("section", "rule") and key in seen_keys:
                continue          # duplicate = footnote page-flow artifact (keep first)
            seen_keys.add(key)
            ps, pe = _page_at(offsets, start), _page_at(offsets, end - 1)
            if pe <= 15:
                continue          # front-matter TOC region
            hm = _HEAD_TAIL_RE.match(body.split("\n", 1)[0])
            heading = (hm.group(2).strip() if hm else "")[:120]
            if kind == "chapter":
                node = Node(node_id=f"{act}/ch-{num.lower()}", kind="chapter",
                            act=act, num=num, label=title[:100],
                            char_start=start, char_end=end,
                            page_start=ps, page_end=pe)
                chapter = node
                tops.append(node)
                continue
            prefix = {"section": "s", "rule": "r", "schedule": "sch"}[kind]
            node = Node(
                node_id=f"{act}/{prefix}-{num.lower()}", kind=kind, act=act,
                num=num, label=f"{'Section' if kind == 'section' else kind.title()} {num}",
                heading=heading, char_start=start, char_end=end,
                page_start=ps, page_end=pe, text=body,
                parent=chapter)
            if chapter:
                chapter.children.append(node)
            else:
                tops.append(node)
            if kind in ("section", "rule"):
                head_len = len(body.split("\n", 1)[0]) + 1
                _parse_substructure(node, body[head_len:], start + head_len)
                sections.append(node)

    # ---- anchor footnotes to deepest node containing the marker offset ----
    spans: list[tuple[int, int, Node]] = []
    for s in sections:
        spans.append((s.char_start, s.char_end, s))
        for c in s.children:
            spans.append((c.char_start, c.char_end, c))
    spans.sort(key=lambda t: (t[0], -(t[1])))
    unanchored: list[dict] = []
    for mk in markers:
        pos = mk["offset"]
        best: Node | None = None
        for a2, b2, n in spans:
            if a2 <= pos < b2:
                if best is None or (b2 - a2) < (best.char_end - best.char_start):
                    best = n
        text = fmap.get((mk["page"], mk["marker"]), "")
        if not text:                              # marker on page N, note on N+1
            text = fmap.get((mk["page"] + 1, mk["marker"]), "")
        entry = {"marker": mk["marker"], "text": text, "offset": pos,
                 "page": mk["page"]}
        if best is None or not text:
            unanchored.append(entry)
        else:
            target = best if best.kind in ("section", "rule", "schedule") else best
            # store on the SECTION-level ancestor, remember the deep target label
            sec_anc = best
            while sec_anc.parent is not None and sec_anc.kind not in ("section", "rule", "schedule"):
                sec_anc = sec_anc.parent
            entry["target_label"] = best.label if best is not sec_anc else ""
            sec_anc.footnotes.append(entry)
    return tops, full, unanchored


def walk(nodes: list[Node]):
    for n in nodes:
        yield n
        yield from walk(n.children)
