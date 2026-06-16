"""Ingest the GST regulation PDF into SQLite as a section tree.

Pipeline:
  pdfplumber page-by-page extraction
  → regex split on Section/Rule/Chapter/Schedule headings
  → build Chapter → Section/Rule tree
  → store nodes in gst_sections (SQLite)
  → (optional) LLM generates a summary per node
  → build hybrid indexes: FTS5 (lexical) + sqlite-vec (local bge-small embeddings)
"""
from __future__ import annotations

import hashlib
import re
import time
from datetime import date, timedelta
from pathlib import Path

import pdfplumber

from ..config import settings
from ..db import GST_START
from .store import (
    citation_exists, get_all_sections, get_source, record_source, reset_sections,
    section_count, supersede_source, update_summary, upsert_sections,
)

HEADING_RE = re.compile(
    # Optional leading "* " / bullet marks the headings in Taxmann-style bare-law
    # exports ("* Section 1. Short title...") — without this acts don't segment.
    # NOTE (Phase 3 / Change 1): the old bare-number branch ("9. Levy...") was
    # removed — it mis-captured footnotes ("1. Inserted vide Notification...") and
    # table rows ("2. For every 100 km...") as fake provisions, the #1 retrieval
    # noise source. Statute uses real "Section/Rule N" headings; numbered tables and
    # amendment footnotes now stay inside their parent provision's body.
    r"(?m)^\s*[*•]?\s*((?:Section|Rule)\s+\d+[A-Z]?\s*[.\-—]?"
    r"|(?:Chapter|Schedule)\s+(?:[IVXLCDM]+|\d+)\b[^\n]{0,80})",
    re.IGNORECASE,
)

# Phase 3 / Change 3: the summary is the chunk's RETRIEVAL surface — it must carry
# the operational vocabulary that audit paragraphs actually use (which statute text
# omits), so paraphrased queries match. Empirically, baseline misses were ITC
# mismatch (GSTR-2B vs 3B), 180-day reversal, "opportunity of hearing" — all real
# scenarios whose words never appear in the bare provision.
SUMMARY_SYSTEM = (
    "/no_think You are a GST law expert writing a retrieval index entry for ONE provision "
    "of the GST Acts & Rules. Respond immediately with the summary only — no reasoning, no "
    "<thought> blocks. Write 3-5 sentences, plain prose, to match a tax auditor's "
    "plain-language query to this provision. Cover: (1) what it governs and its common name; "
    "(2) the real-world audit scenarios in officers' everyday terms — ITC mismatch between "
    "GSTR-2B and GSTR-3B, supplier not filing GSTR-1, reversal for non-payment within 180 "
    "days, reverse charge (RCM) on GTA/legal services, e-way bill value mismatch, voluntary "
    "payment via DRC-03, opportunity of personal hearing, cancellation for non-filing — only "
    "when they genuinely fit this provision; (3) key conditions, thresholds, percentages, "
    "time limits and FORM numbers, stated EXACTLY as in the text. "
    "STRICT RULE: do NOT mention, cite, or guess ANY section or rule number that is not "
    "literally present in the provided text. Never invent cross-references. If unsure, omit "
    "it. Be precise and use GST terminology."
)

# Judgments aren't statute — summarize the ruling, not "thresholds/limits".
SUMMARY_SYSTEM_JUDGMENT = (
    "/no_think You are a GST law expert summarizing court judgments. Respond immediately with "
    "the summary only — no reasoning, no <thought> blocks. For each case excerpt, write a 3-4 "
    "sentence summary: the issue in dispute, the court's holding/ratio, and which GST "
    "sections/rules it turned on. Cite only section/rule numbers literally present in the "
    "excerpt. Be precise; use the case's own terms."
)

# Batched summarization tuned to a 15 RPM / unlimited-TPM endpoint (e.g. Gemma on
# Google AI Studio): pack many chunks per request so request count — not tokens —
# stays well under the daily cap.
_SUMMARY_BATCH = 8           # chunks per request — smaller = more reliable JSON
_SUMMARY_MIN_INTERVAL = 4.0  # Gemma 4 31B on Google AI Studio: 15 RPM → 1 req / 4s
_SUMMARY_EXCERPT = 1800      # chars per chunk inside a batch (bounds request size)


def _clean(text: str) -> str:
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _node_id(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", title.lower().strip())[:60].strip("_")


def _level(title: str) -> str:
    t = title.strip().lower()
    if t.startswith("chapter"):   return "chapter"
    if t.startswith("schedule"):  return "schedule"
    if t.startswith("rule"):      return "rule"
    return "section"


def _page_at(offset: int, page_map: list[tuple[int, int]]) -> int:
    page = 1
    for char_off, pg in page_map:
        if char_off <= offset:
            page = pg
        else:
            break
    return page


# Phase 3 / Change 2: whole-section anchoring. Each Section/Rule stays ONE chunk
# (all sub-sections, provisos, explanations, footnotes) → one clean citation and
# no "(cont. N)" fragments competing in the pool. Long-section vector recall is
# restored separately by multi-vector embedding (Change 3), not by splitting.
_SECTION_MAX = 100_000   # effectively never split a statutory provision
_WINDOW = 1800           # (unused once _SECTION_MAX is this high; kept for safety)


def _chunk_section(section: dict) -> list[dict]:
    """Keep each section as ONE chunk so section-level queries hit the whole
    provision (not a stray "(a)" fragment). Only very long sections are split
    into size-bounded windows that SHARE the clean section title, preserving
    retrievability without producing misleading fragment titles.
    """
    text = section["text"]
    if len(text) <= _SECTION_MAX:
        return [section]

    # Split on paragraph/sentence boundaries, packing ~_WINDOW chars per window.
    import re as _re
    pieces = _re.split(r"(?<=[.;])\s+|\n", text)
    windows: list[str] = []
    buf = ""
    for p in pieces:
        if buf and len(buf) + len(p) > _WINDOW:
            windows.append(buf.strip())
            buf = p
        else:
            buf = f"{buf} {p}" if buf else p
    if buf.strip():
        windows.append(buf.strip())

    if len(windows) <= 1:
        return [section]
    out = []
    for i, w in enumerate(windows):
        out.append({
            **section,
            "node_id": section["node_id"] if i == 0 else f"{section['node_id']}_p{i}"[:60],
            "title": section["title"] if i == 0 else f"{section['title']} (cont. {i})",
            "text": w,
            "summary": "",
        })
    return out


def _summarize_batch(summarizer, system: str, batch: list[dict]) -> dict[str, str]:
    """One request for up to _SUMMARY_BATCH chunks → {node_id: summary}.
    Asks for a JSON array and maps it back by 1-based index. Returns {} on any
    parse/transport failure so the caller can fall back to per-chunk calls."""
    import json

    items = "\n\n".join(
        f"[{i}] {s['title']}\n{s['text'][:_SUMMARY_EXCERPT].strip()}"
        for i, s in enumerate(batch, 1)
    )
    user = (
        "Summarize each numbered item below. Return ONLY a JSON array, one object "
        'per item, no prose:\n[{"id": 1, "summary": "..."}, ...]\n\n' + items
    )
    try:
        raw = summarizer.complete(system, user, temperature=0.1,
                                  max_tokens=300 * len(batch))
        start, end = raw.find("["), raw.rfind("]")
        arr = json.loads(raw[start:end + 1])
        out: dict[str, str] = {}
        for obj in arr:
            idx = int(obj["id"]) - 1
            summ = (obj.get("summary") or "").strip()
            if 0 <= idx < len(batch) and summ:
                out[batch[idx]["node_id"]] = summ
        return out
    except Exception as exc:
        print(f"[ingest] batch summary parse failed ({exc}) — falling back per-chunk")
        return {}


def _generate_summaries(sections: list[dict]) -> None:
    """Summarize chunks lacking a summary, batched to respect a 15 RPM / unlimited-
    TPM endpoint. Judgments get a ruling-specific prompt; everything else the
    statute prompt. Updates SQLite in-place. A failed batch falls back to paced
    per-chunk calls so a single bad JSON response doesn't lose 12 summaries."""
    from ..providers.registry import get_summarizer

    summarizer = get_summarizer()
    if not summarizer.configured:
        print("[ingest] summarizer not configured — skipping summaries.")
        return

    pending = [s for s in sections if not s.get("summary")]
    if not pending:
        return

    # Prompt depends on doc_type, so summarize the two families separately.
    groups = [
        (SUMMARY_SYSTEM_JUDGMENT, [s for s in pending if s.get("doc_type") == "judgment"]),
        (SUMMARY_SYSTEM, [s for s in pending if s.get("doc_type") != "judgment"]),
    ]
    total = len(pending)
    n_batches = sum((len(g) + _SUMMARY_BATCH - 1) // _SUMMARY_BATCH for _, g in groups if g)
    print(f"[ingest] Summarizing {total} chunks in {n_batches} batched requests "
          f"(~{n_batches * _SUMMARY_MIN_INTERVAL / 60:.0f} min)...")

    last = [0.0]  # mutable so the inner closure can update it

    def _pace():
        wait = _SUMMARY_MIN_INTERVAL - (time.time() - last[0])
        if wait > 0:
            time.sleep(wait)
        last[0] = time.time()

    done = 0
    for system, group in groups:
        for i in range(0, len(group), _SUMMARY_BATCH):
            batch = group[i:i + _SUMMARY_BATCH]
            _pace()
            res = _summarize_batch(summarizer, system, batch)
            if not res:
                for s in batch:  # paced per-chunk fallback
                    _pace()
                    try:
                        res[s["node_id"]] = summarizer.complete(
                            system, f"{s['title']}\n\n{s['text'][:3000]}",
                            temperature=0.1, max_tokens=400,
                        ).strip()
                    except Exception as exc:
                        print(f"[ingest] summary failed for {s['node_id']}: {exc}")
            for s in batch:
                if res.get(s["node_id"]):
                    update_summary(s["node_id"], res[s["node_id"]])
                    s["summary"] = res[s["node_id"]]
            done += len(batch)
            print(f"[ingest]   {min(done, total)}/{total} summarized")

    print("[ingest] Summaries complete.")


def _chunk_unstructured(full_text: str, source: str, page_map: list[tuple[int, int]],
                        size: int = 900, title_base: str | None = None) -> list[dict]:
    """Chunk a heading-less document (instruction/circular/letter memo/judgment)
    into size-bounded nodes instead of truncating to one node. Splits on paragraph
    breaks, packing up to ~size chars per chunk so the whole doc stays searchable.

    title_base sets the human reference shown for every chunk (e.g. a judgment's
    case name). Defaults to the filename with a "(part N)" suffix.
    """
    blocks = re.split(r"\n\s*\n", full_text)
    chunks: list[dict] = []
    buf, buf_start = "", 0
    cursor = 0

    def _flush(text: str, start: int):
        text = text.strip()
        if len(text) < 60:
            return
        idx = len(chunks) + 1
        chunks.append({
            "node_id": f"{_node_id(source)}_chunk_{idx}"[:60],
            "title": title_base or f"{source} (part {idx})",
            "parent_node_id": None, "level": "document",
            "page_num": _page_at(start, page_map),
            "text": text, "source": source, "summary": "",
        })

    for block in blocks:
        if buf and len(buf) + len(block) > size:
            _flush(buf, buf_start)
            buf, buf_start = block, cursor
        else:
            if not buf:
                buf_start = cursor
            buf = f"{buf}\n\n{block}" if buf else block
        cursor += len(block) + 2
    _flush(buf, buf_start)
    return chunks


_XREF_RE = re.compile(r"\s*Related (?:sections?|provisions?)\b.*$", re.IGNORECASE | re.DOTALL)


def _strip_xref(summary: str | None) -> str:
    """Drop the trailing 'Related sections/provisions include …' sentence so the
    embedded summary doesn't leak other sections' numbers into this vector."""
    return _XREF_RE.sub("", summary or "").strip()


def _build_indexes() -> None:
    """Populate the hybrid indexes from gst_sections: rebuild FTS5 and embed all
    sections into sqlite-vec (local bge-small on Mac GPU/CPU — no API quota)."""
    from ..providers.registry import get_embedder
    from .store import (
        CHILD_VEC_BASE, rebuild_fts, reset_child_vectors, sections_for_embedding,
        upsert_child_embeddings, upsert_embeddings,
    )

    rebuild_fts()
    print("[ingest] FTS5 rebuilt.")

    from ..config import settings
    if settings.vector_index == "qdrant":
        print("[ingest] vector_index is 'qdrant' — skipping local sqlite-vec embedding.")
        return

    rows = sections_for_embedding()
    if not rows:
        return
    embedder = get_embedder()
    print(f"[ingest] Embedding {len(rows)} sections (local, {embedder.model_name})...")

    BATCH = 64
    for i in range(0, len(rows), BATCH):
        batch = rows[i:i + BATCH]
        # Primary vector: title (boosts statutory-reference recall) + summary
        # (operational vocab for paraphrased recall) + body head. Strip the
        # trailing "Related sections/provisions include …" sentence — those
        # cross-refs pollute the vector (a query for "Section 49" matches every
        # section that merely lists 49 as related), diluting precision.
        texts = [
            f"{r['title']}. {r['title']}. {_strip_xref(r['summary'])} {r['text'][:1500]}".strip()
            for r in batch
        ]
        vecs = embedder.embed(texts)
        upsert_embeddings([(r["id"], v) for r, v in zip(batch, vecs)])
        if (i // BATCH) % 5 == 0:
            print(f"[ingest]   embedded {min(i + BATCH, len(rows))}/{len(rows)}")
    print("[ingest] Primary vectors built.")

    # Multi-vector: body-window child vectors so long sections are retrievable on
    # text past the primary's body head (~1500 chars) and on specific operative
    # phrasing. Each window resolves back to its parent section at search time.
    reset_child_vectors()
    children: list[tuple[int, int, str]] = []  # (vec_rowid, section_id, text)
    vid = CHILD_VEC_BASE
    for r in rows:
        for win in _body_windows(r["text"]):
            children.append((vid, r["id"], f"{r['title']}. {win}"))
            vid += 1
    if children:
        print(f"[ingest] Embedding {len(children)} body-window child vectors...")
        for i in range(0, len(children), BATCH):
            batch = children[i:i + BATCH]
            cvecs = embedder.embed([t for _, _, t in batch])
            upsert_child_embeddings([(vr, sid, v) for (vr, sid, _), v in zip(batch, cvecs)])
            if (i // BATCH) % 5 == 0:
                print(f"[ingest]   child-embedded {min(i + BATCH, len(children))}/{len(children)}")
    print("[ingest] Vector index built.")


_WIN_SIZE = 1200
_WIN_OVERLAP = 200
_WIN_START = 1500  # primary already covers text[:1500]; window the remainder
_WIN_MAX = 6


def _body_windows(text: str) -> list[str]:
    """Overlapping windows over the body past the primary's head, so long
    whole-section chunks stay retrievable on their tail content. Short sections
    (fully covered by the primary) yield no children."""
    body = (text or "").strip()
    if len(body) <= _WIN_START:
        return []
    out: list[str] = []
    pos = _WIN_START - _WIN_OVERLAP
    while pos < len(body) and len(out) < _WIN_MAX:
        out.append(body[pos:pos + _WIN_SIZE])
        pos += _WIN_SIZE - _WIN_OVERLAP
    return out


def gather_dataset_pdfs() -> list[Path]:
    """All PDFs under the dataset folder, recursing into sub-folders (acts/, rules/,
    judgments/ ...); falls back to the single GST_PDF. De-duplicated by filename so
    the source registry's filename key stays unique."""
    folder = settings.dataset_path
    if folder.is_dir():
        seen: set[str] = set()
        pdfs: list[Path] = []
        for p in sorted(folder.rglob("*.pdf")):
            if p.name not in seen:
                seen.add(p.name)
                pdfs.append(p)
        if pdfs:
            return pdfs
    return [settings.gst_pdf_path]


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


# Case-law / judgment signals (Taxmann exports). 2+ hits ⇒ judgment, so a statute
# that merely says "respondent" once isn't misread as case law.
_JUDGMENT_RE = (
    r"\bv(?:s|ersus)?\.?\b", r"\bappellant\b", r"\brespondent\b", r"\bpetitioner\b",
    r"high court", r"supreme court", r"appellate authority", r"advance ruling",
    r"\bitat\b", r"\baaa?r\b", r"writ petition", r"civil appeal", r"\bin re\b",
    r"\[20\d{2}\]\s*\d+\s*taxmann",
)


def _looks_like_judgment(name: str, body: str) -> bool:
    """A court ruling — distinct from an instruction/circular that merely *cites*
    cases. Mentions of "High Court"/"petitioner" in prose are NOT enough; we
    require a structural signal: the Taxmann neutral citation in the header, or a
    "<Party> v. <Party>" cause-title near the top."""
    if any(k in name for k in ("taxmann", "judgment", "judgement", "caselaw",
                               "case-law", "case_law", "-vs-", "_vs_")):
        return True
    head = body[:1500]
    # Taxmann neutral citation in the masthead: "[2026] 187 taxmann.com 197".
    if re.search(r"\[20\d{2}\]\s*\d+\s*taxmann", body[:600], re.I):
        return True
    # Cause-title block "<Appellant>\n v. \n<Respondent>" + a named forum.
    has_parties = re.search(
        r"(?im)^\s*[A-Z][^\n]{2,70}\n+\s*v(?:s|ersus)?\.?\s*\n+\s*[A-Z]", head)
    has_forum = re.search(
        r"high court of|supreme court of india|authority for advance ruling", body, re.I)
    return bool(has_parties and has_forum)


def _classify_source(filename: str, full_text: str) -> tuple[str, str]:
    """Content-aware (doc_type, effective_from) (DESIGN.md §6).

    doc_type drives retrieval authority (act/rule = canonical; judgment = binding
    interpretation; circular/instruction/guideline = guidance) and the parse
    strategy (judgments are chunked, not heading-segmented). We read the parsed
    text — not just the filename — so any acts/rules/judgment file is classified
    correctly regardless of its name. effective_from feeds the as-of filter; canonical
    standing law is in force since GST_START. Falls back to GST_START when no date."""
    name = filename.lower()
    head = " ".join(full_text[:800].split()).lower()   # document title block
    body = full_text[:8000]

    if _looks_like_judgment(name, body):
        return "judgment", _judgment_date(full_text, filename) or GST_START

    # Guidance named in the filename wins over content heuristics: guidance
    # quotes the title of the Rules/Act it interprets, which fools the head
    # test below (Guidelines_on_Rule_86A.pdf was classified 'rule').
    if "circular" in name:
        return "circular", _parse_date_from_name(filename) or GST_START
    if "guideline" in name:
        return "guideline", _parse_date_from_name(filename) or GST_START
    if "notification" in name or re.search(r"notification\s+no\.?\s*\d", head):
        return "notification", _parse_date_from_name(filename) or GST_START

    # Rules vs Act — decided by the title block first (an Act cites rules and vice
    # versa, so body keywords are unreliable), then by line-start heading density.
    sec = len(re.findall(r"(?im)^\s*[*•]?\s*section\s+\d+", full_text))
    rul = len(re.findall(r"(?im)^\s*[*•]?\s*rule\s+\d+", full_text))

    if re.search(r"goods and services tax rules", head) or re.search(r"\brules,?\s*20\d{2}", head):
        return "rule", GST_START
    if (re.search(r"goods and services tax act", head)
            or name.startswith("gst-acts") or "bare-law" in name or "bare_law" in name
            or sec + rul >= 15):
        return ("rule" if rul > sec else "act"), GST_START

    if "circular" in name:
        doc_type = "circular"
    elif "guideline" in name:
        doc_type = "guideline"
    else:
        doc_type = "instruction"
    return doc_type, _parse_date_from_name(filename) or GST_START


def _judgment_title(full_text: str, filename: str) -> str:
    """Human reference for a judgment — case parties + court, NOT the Taxmann
    neutral citation ("[2026] 187 taxmann.com 197"). The relevant holding is the
    retrieved chunk text; this is just the label shown alongside it."""
    head = full_text[:2000]

    # Parties: "<Appellant>\n v. \n<Respondent>" block near the top.
    parties = ""
    m = re.search(
        r"(?im)^\s*([A-Z][^\n]{2,70}?)\s*\n+\s*v(?:s|ersus)?\.?\s*\n+\s*([A-Z][^\n]{2,70}?)\s*$",
        head)
    if m:
        a = m.group(1).strip(" .*†")
        b = re.sub(r"[\*†\d]+$", "", m.group(2)).strip(" .*")
        if a and b:
            parties = f"{a} v. {b}"

    # Court / forum.
    court = ""
    cm = re.search(
        r"(SUPREME COURT OF INDIA|SUPREME COURT|HIGH COURT OF [A-Z][A-Za-z& ]+?(?=\n)"
        r"|[A-Z][A-Za-z ]+? HIGH COURT"
        r"|APPELLATE AUTHORITY FOR ADVANCE RULING[, A-Za-z]*"
        r"|AUTHORITY FOR ADVANCE RULING[, A-Za-z]*)",
        head)
    if cm:
        court = " ".join(cm.group(1).split()).title()
        court = court.replace(" Of ", " of ").replace("India", "India")

    if parties and court:
        return f"{parties} ({court})"
    if parties:
        return parties
    if court:
        return f"GST Judgment ({court})"
    # Fallback: strip the Taxmann citation/timestamp noise from the filename.
    stem = re.sub(r"\.pdf$", "", filename, flags=re.I)
    stem = re.sub(r"\d+[_ ]taxmann[_ ]com[_ ]\d+", "", stem, flags=re.I)
    stem = re.sub(r"\[?\d{4}\]?", "", stem)
    stem = re.sub(r"_vs_+", " v. ", stem, flags=re.I)
    stem = re.sub(r"[_]+", " ", stem)
    return " ".join(stem.split()) or filename


_MONTHS = {m: i for i, m in enumerate(
    ("january february march april may june july august september october "
     "november december").split(), start=1)}


def _judgment_citation(full_text: str) -> str | None:
    """Taxmann neutral citation from the masthead, e.g. "[2026] 187 taxmann.com 197".
    Unique per case and OCR-stable → a reliable judgment-identity key for de-dup."""
    m = re.search(r"\[(20\d{2})\]\s*(\d+)\s*taxmann\.?\s*com\s*(\d+)", full_text[:1500], re.I)
    if m:
        return f"[{m.group(1)}] {m.group(2)} taxmann.com {m.group(3)}"
    return None


def _judgment_date(full_text: str, filename: str) -> str | None:
    """The decision date of a judgment (effective_from). Read only the head so
    body order-dates (cancellation/appeal dates) can't win over the ruling date."""
    head = full_text[:1500]

    # 1. Citation header bracket: "...197 (Gauhati)[01-06-2026]".
    m = re.search(r"\[(\d{2})-(\d{2})-(20\d{2})\]", head)
    if m:
        d, mo, y = m.groups()
        if 1 <= int(mo) <= 12 and 1 <= int(d) <= 31:
            return f"{y}-{mo}-{d}"

    # 2. Month-name line near the judge/bench: "JUNE 1, 2026".
    m = re.search(r"\b([A-Za-z]+)\s+(\d{1,2}),?\s+(20\d{2})\b", head)
    if m and m.group(1).lower() in _MONTHS:
        mo = _MONTHS[m.group(1).lower()]
        return f"{m.group(3)}-{mo:02d}-{int(m.group(2)):02d}"

    # 3. Filename DD_MM_YYYY token: "...__01_06_2026__...".
    m = re.search(r"(?<!\d)(\d{2})[_-](\d{2})[_-](20\d{2})(?!\d)", filename)
    if m:
        d, mo, y = m.groups()
        if 1 <= int(mo) <= 12 and 1 <= int(d) <= 31:
            return f"{y}-{mo}-{d}"
    return None


def _doc_label(full_text: str, source: str) -> str:
    """Human reference for a heading-less doc (instruction/circular/SOP). Prefers a
    document number ("Instruction No. 2/1/2020-GST") then the Subject line, else
    falls back to the filename."""
    head = full_text[:1500]
    m = re.search(
        r"(Instruction|Circular|Guidelines?|Order)\s+No\.?\s*[:\-]?\s*"
        r"([0-9][0-9A-Za-z/.\-]*(?:\s*-\s*GST)?)", head, re.I)
    if m:
        return f"{m.group(1).title()} No. {m.group(2).strip()}"
    m = re.search(r"(?im)^\s*Subject\s*[:\-]\s*(.{6,90})", head)
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip(" .-–—")
    # Filename fallback, prettified: "Guidelines_on_Rule_86A.pdf" →
    # "Guidelines on Rule 86A" (references must read like citations).
    stem = re.sub(r"\.pdf$", "", source, flags=re.I)
    return re.sub(r"[_\-]+", " ", stem).strip()


def _parse_date_from_name(filename: str) -> str | None:
    """Pull an effective date from common filename patterns; None if none found.

    Conservative — a wrong date corrupts as-of filtering, so ambiguous tokens
    (e.g. an instruction number "01-19") are rejected rather than guessed."""
    # 1. Explicit "dated DDMMYYYY".
    m = re.search(r"dated[-_]?(\d{2})(\d{2})(20\d{2})", filename, re.I)
    if m:
        d, mo, y = m.groups()
        if 1 <= int(mo) <= 12 and 1 <= int(d) <= 31:
            return f"{y}-{mo}-{d}"
    # 2. 4-digit financial year "2020-21" → 1 Apr of the start year.
    m = re.search(r"\b(20\d{2})[-_](\d{2})\b", filename)
    if m and int(m.group(2)) == (int(m.group(1)) + 1) % 100:
        return f"{m.group(1)}-04-01"
    # 3. 2-digit financial year "19-20" — only consecutive pairs in the GST era,
    #    which excludes "01-19" (instruction number) etc.
    m = re.search(r"\b(\d{2})[-_](\d{2})\b", filename)
    if m and int(m.group(2)) == int(m.group(1)) + 1 and 17 <= int(m.group(1)) <= 26:
        return f"20{m.group(1)}-04-01"
    # 4. A bare GST-era year token → 1 Jan of that year.
    for y in re.findall(r"\b(20\d{2})\b", filename):
        if 2017 <= int(y) <= 2026:
            return f"{y}-01-01"
    return None


def _parse_one(pdf_path: Path, generation: int) -> tuple[list[dict], str, str, str]:
    """Parse a PDF into section dicts with globally-unique node_ids (scoped by
    source + generation + position). Returns (chunks, full_text, doc_type,
    effective_from). Classification happens here because it drives the parse
    strategy: judgments have no statutory headings (they merely *cite* Section/Rule
    in prose), so heading-segmenting them would shred a case into fake provisions —
    they are chunked as one document under the case name instead."""
    source = pdf_path.name
    page_map: list[tuple[int, int]] = []
    parts: list[str] = []
    cursor = 0
    with pdfplumber.open(str(pdf_path)) as pdf:
        for i, page in enumerate(pdf.pages):
            page_map.append((cursor, i + 1))
            text = page.extract_text() or ""
            parts.append(text)
            cursor += len(text) + 2

    full_text = _clean("\n\n".join(parts))
    doc_type, eff_from = _classify_source(source, full_text)

    if doc_type == "judgment":
        # Case name is the reference; the relevant holding is the chunk text. No
        # heading segmentation — embedded "Rule 22"/"Section 29" are citations.
        title = _judgment_title(full_text, source)
        expanded = _chunk_unstructured(full_text, source, page_map, title_base=title)
        if not expanded and full_text.strip():
            expanded = [{
                "node_id": _node_id(source), "title": title,
                "parent_node_id": None, "level": "document",
                "page_num": 1, "text": full_text[:8000],
                "source": source, "summary": "",
            }]
        return _scope_node_ids(expanded, source, generation), full_text, doc_type, eff_from

    # Reference label for heading-less docs (instruction/circular/SOP): prefer the
    # "Instruction No. X" / "Subject:" line over the raw filename.
    label = _doc_label(full_text, source)
    # Guidance quotes the provisions it interprets — heading-segmenting it shreds
    # the memo into fake statute rows (Guidelines_on_Rule_86A.pdf became
    # 'Rule 86'/'rule 864' chunks). Guidance is always chunked as one labeled doc.
    if doc_type in ("circular", "instruction", "guideline"):
        matches = []
    else:
        matches = list(HEADING_RE.finditer(full_text))

    if not matches:
        # Heading-less memo/circular/letter: chunk it instead of truncating.
        chunks = _chunk_unstructured(full_text, source, page_map, title_base=label)
        if not chunks and full_text.strip():
            chunks = [{
                "node_id": _node_id(source), "title": label,
                "parent_node_id": None, "level": "document",
                "page_num": 1, "text": full_text[:8000],
                "source": source, "summary": "",
            }]
        expanded = chunks
    else:
        sections: list[dict] = []
        current_chapter: str | None = None
        for i, m in enumerate(matches):
            title = re.sub(r"[\s.\-—]+$", "", m.group(1).strip()).strip()
            # Strip a page number bled in from the bare-law layout, e.g.
            # "26. Removal of difficulties 388" → "26. Removal of difficulties".
            # Skip "Section/Rule/Chapter/Schedule N" so we never eat the number.
            if not re.match(r"(?i)^(section|rule|chapter|schedule)\b", title):
                title = re.sub(r"\s+\d{1,4}$", "", title).strip()
            start = m.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(full_text)
            body = full_text[start:end].strip()
            if len(body) < 60:
                continue
            level = _level(title)
            page = _page_at(start, page_map)
            if level == "chapter":
                current_chapter = _node_id(title)
            sections.append({
                "node_id": _node_id(title), "title": title,
                "parent_node_id": current_chapter if level != "chapter" else None,
                "level": level, "page_num": page,
                "text": body, "source": source, "summary": "",
            })
        expanded = []
        for sec in sections:
            expanded.extend(_chunk_section(sec))

        # Guard against false headings (e.g. an address list "1. Chairman ...")
        # in a memo: if the captured sections cover little of the document, treat
        # it as unstructured and chunk the whole text instead of losing content.
        captured = sum(len(s["text"]) for s in expanded)
        if not expanded or captured < 0.4 * max(len(full_text), 1):
            expanded = _chunk_unstructured(full_text, source, page_map, title_base=label) or expanded

    return _scope_node_ids(expanded, source, generation), full_text, doc_type, eff_from


def _scope_node_ids(expanded: list[dict], source: str, generation: int) -> list[dict]:
    """Make node_ids globally unique. Distinct provisions can share a heading across
    files, within one file (bare-law carries CGST+IGST+UTGST), and across
    generations (re-ingested amendments) — so scope by source, generation and
    position. First-occurrence map keeps parent (chapter) links resolvable."""
    src = _node_id(source)[:40]
    parent_map: dict[str, str] = {}
    new_ids: list[str] = []
    for i, s in enumerate(expanded):
        old = s["node_id"]
        new = f"{src}__g{generation}__{old[:46]}__{i}"
        parent_map.setdefault(old, new)
        new_ids.append(new)
    for s, new in zip(expanded, new_ids):
        old_parent = s.get("parent_node_id")
        s["node_id"] = new
        if old_parent and old_parent in parent_map:
            s["parent_node_id"] = parent_map[old_parent]
    return expanded


def ingest_pdfs(
    pdf_paths: list[str | Path] | None = None,
    reset: bool = False,
    summarize: bool = True,
) -> dict:
    """Incremental ingest (DESIGN.md §6): unchanged files are skipped (hash match);
    changed files create a new generation (old in-force versions are closed off);
    new files are added. Pass reset=True to wipe and rebuild from scratch."""
    if pdf_paths is None:
        pdf_paths = gather_dataset_pdfs()
    pdf_paths = [Path(p) for p in pdf_paths]

    if reset:
        reset_sections()

    processed: list[str] = []
    skipped: list[str] = []
    new_sections = 0

    for pdf_path in pdf_paths:
        if not pdf_path.exists():
            raise FileNotFoundError(f"GST PDF not found: {pdf_path}")
        source = pdf_path.name
        sha = _file_sha256(pdf_path)
        existing = None if reset else get_source(source)

        if existing and existing["sha256"] == sha:
            skipped.append(source)
            continue

        generation = (existing["generation"] + 1) if existing else 1
        secs, full_text, doc_type, eff_from = _parse_one(pdf_path, generation)

        # Judgment de-dup by Taxmann neutral citation (unique per case, OCR-robust):
        # skip a same-citation case already in the corpus under another filename.
        citation = _judgment_citation(full_text) if doc_type == "judgment" else None
        if citation and not existing and citation_exists(citation, source):
            print(f"[ingest] {source}: duplicate judgment {citation} — skipping")
            skipped.append(source)
            continue

        # Changed file → close the previous generation's in-force rows the day
        # before the new one takes effect, so as-of queries stay correct.
        if existing:
            close = _day_before(eff_from)
            n = supersede_source(source, close)
            print(f"[ingest] {source}: superseded {n} rows (gen {existing['generation']} → {generation})")

        for s in secs:
            s["doc_type"] = doc_type
            s["version"] = generation
            s["effective_from"] = eff_from
            s["effective_to"] = None
            if citation:
                s["notification_ref"] = citation  # judgment identity key for de-dup
        upsert_sections(secs)
        record_source(source, sha, doc_type, eff_from, generation, len(secs))
        new_sections += len(secs)
        processed.append(source)

        # T2: citation-edge extraction (guidance/judgment chunks only; statute
        # is the target of edges, never the source). Additive — a failure here
        # must never break ingest, and retrieval reads none of these tables.
        try:
            from ..db import get_conn
            from .citations import store_edges_for_chunks
            with get_conn() as conn:
                n_edges = store_edges_for_chunks(conn, secs, self_citation=citation)
            if n_edges:
                print(f"[ingest] {source}: {n_edges} citation edges")
        except Exception as exc:
            print(f"[ingest] {source}: citation extraction skipped ({exc})")

        if summarize:
            _generate_summaries(secs)

    # Rebuild FTS and embed only the new/changed chunks (incremental).
    if processed or reset:
        _build_indexes()
        # T2: re-resolve edge targets — new chunks may satisfy previously
        # unresolved keys (idempotent, pure SQL).
        try:
            from ..db import get_conn
            from .citations import resolve_targets
            with get_conn() as conn:
                stats = resolve_targets(conn)
            print(f"[ingest] citation graph: {stats['edges_total']} edges, "
                  f"{stats['edges_unresolved']} unresolved")
        except Exception as exc:
            print(f"[ingest] citation resolution skipped ({exc})")

    return {
        "processed": processed,
        "skipped": skipped,
        "new_sections": new_sections,
        "total": section_count(),
    }


def _day_before(iso_date: str) -> str:
    try:
        return (date.fromisoformat(iso_date) - timedelta(days=1)).isoformat()
    except Exception:
        return iso_date


def backfill_summaries() -> dict:
    """Fill summaries for already-ingested chunks that lack one — no re-chunking.
    Summaries feed both the FTS index and the embedding text, so after filling we
    rebuild FTS and re-embed everything to fold the new summaries into retrieval."""
    from ..db import get_conn

    rows = get_all_sections()
    pending = [r for r in rows if not (r.get("summary") or "").strip()]
    print(f"[backfill] {len(pending)}/{len(rows)} chunks need summaries.")
    if pending:
        _generate_summaries(pending)

    # Summaries changed → refresh both indexes (clear vec so all rows re-embed).
    with get_conn() as conn:
        conn.execute("DELETE FROM gst_vec")
    _build_indexes()

    filled = sum(1 for r in get_all_sections() if (r.get("summary") or "").strip())
    return {"requested": len(pending), "summarized_total": filled, "total": len(rows)}


def resummarize_judgments() -> dict:
    """Re-summarize each judgment as a WHOLE case (not per-chunk), then apply that
    one summary to every chunk of the case. Fixes thin continuation-chunk summaries
    ("holding not stated in this excerpt"). Isolated to doc_type='judgment' — no
    other rows touched. Re-embeds only the judgment chunks afterwards."""
    from collections import OrderedDict

    from ..db import get_conn
    from ..providers.registry import get_summarizer

    summarizer = get_summarizer()
    if not summarizer.configured:
        print("[resummary] summarizer not configured — aborting.")
        return {"judgments": 0, "chunks_updated": 0}

    with get_conn() as conn:
        rows = [dict(r) for r in conn.execute(
            "SELECT id, source, title, text FROM gst_sections"
            " WHERE doc_type='judgment' ORDER BY source, id").fetchall()]

    groups: "OrderedDict[str, list]" = OrderedDict()
    for r in rows:
        groups.setdefault(r["source"], []).append(r)

    updated = 0
    for source, chunks in groups.items():
        whole = "\n\n".join(c["text"] for c in chunks)[:12000]
        try:
            summ = summarizer.complete(
                SUMMARY_SYSTEM_JUDGMENT, f"{chunks[0]['title']}\n\n{whole}",
                temperature=0.1, max_tokens=400,
            ).strip()
        except Exception as exc:
            print(f"[resummary] failed for {source}: {exc}")
            summ = ""
        if summ:
            with get_conn() as conn:
                for c in chunks:
                    conn.execute("UPDATE gst_sections SET summary=? WHERE id=?", (summ, c["id"]))
                    updated += 1
            print(f"[resummary] {source[:50]}: {len(chunks)} chunks updated")

    # Summaries feed embeddings → re-embed just the judgment rows.
    ids = [c["id"] for chs in groups.values() for c in chs]
    if ids:
        with get_conn() as conn:
            ph = ",".join("?" for _ in ids)
            conn.execute(f"DELETE FROM gst_vec WHERE rowid IN ({ph})", ids)
        _build_indexes()  # rebuilds FTS + embeds the cleared (judgment) rows
    return {"judgments": len(groups), "chunks_updated": updated}


def ingest_judgment_htmls(folder: str | Path, limit: int = 1000,
                          newest_first: bool = True) -> dict:
    """T3: ingest Taxmann judgment HTMLs from `folder` (idea.txt §3).

    - GST-only filter (masthead law-family prefix); non-GST files are
      registered so re-runs hash-skip them.
    - Headnote + ~2,400c order chunks via rag.judgments_html; ZERO LLM calls
      (the Taxmann headnote IS the summary).
    - judgment_meta populated in the same pass; citation edges extracted from
      the FULL judgment text, attached to the headnote node (§3 canonical src).
    - Taxmann neutral-citation de-dup against the existing corpus.
    - VECTORS ARE NOT BUILT HERE: the corpus embeds offline (Kaggle/company
      GPU — .env note), so this prints the pending-vector count and the
      export/import scripts handle embedding. FTS is rebuilt immediately, so
      the lexical leg works right away.
    `limit` counts INGESTED GST cases, not files examined.
    """
    from ..db import GST_START, get_conn
    from .citations import refresh_in_degree, resolve_targets, store_edges_for_chunks
    from .judgments_html import case_chunks
    from .store import rebuild_fts as _rebuild_fts, sections_for_embedding

    files = sorted(Path(folder).glob("*.html"),
                   key=lambda p: p.stem, reverse=newest_first)
    n = {"ingested": 0, "chunks": 0, "non_gst": 0, "dup": 0,
         "unchanged": 0, "errors": 0}

    for path in files:
        if n["ingested"] >= limit:
            break
        source = path.name
        sha = _file_sha256(path)
        existing = get_source(source)
        if existing and existing["sha256"] == sha:
            n["unchanged"] += 1
            continue
        generation = (existing["generation"] + 1) if existing else 1

        try:
            rows, jmeta, full_text = case_chunks(path, generation)
        except ValueError:
            # non-GST / masthead-less: register so re-runs skip by hash.
            record_source(source, sha, "non_gst", None, generation, 0)
            n["non_gst"] += 1
            continue
        except Exception as exc:
            print(f"[ingest:html] {source}: parse failed ({exc})")
            n["errors"] += 1
            continue

        bare_citation = jmeta["neutral_citation"].split(" (")[0]
        if bare_citation and not existing and citation_exists(bare_citation, source):
            record_source(source, sha, "duplicate", None, generation, 0)
            n["dup"] += 1
            continue

        eff = jmeta["decision_date"] or GST_START
        if existing:
            supersede_source(source, _day_before(eff))
        for s in rows:
            s["doc_type"] = "judgment"
            s["version"] = generation
            s["effective_from"] = eff
            s["effective_to"] = None
            s["notification_ref"] = bare_citation
        upsert_sections(rows)
        record_source(source, sha, "judgment", eff, generation, len(rows))

        with get_conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO judgment_meta"
                " (node_id, neutral_citation, court, court_level, bench_state,"
                "  decision_date, outcome)"
                " VALUES (:node_id, :neutral_citation, :court, :court_level,"
                "  :bench_state, :decision_date, :outcome)", jmeta)
            # §3: edges from FULL text, headnote node = canonical src.
            store_edges_for_chunks(
                conn,
                [{"node_id": jmeta["node_id"], "doc_type": "judgment",
                  "text": full_text}],
                self_citation=bare_citation or None)

        n["ingested"] += 1
        n["chunks"] += len(rows)
        if n["ingested"] % 100 == 0:
            print(f"[ingest:html] {n['ingested']}/{limit} cases "
                  f"({n['chunks']} chunks, {n['non_gst']} non-GST skipped)")

    if n["ingested"]:
        _rebuild_fts()
        with get_conn() as conn:
            stats = resolve_targets(conn)
            refresh_in_degree(conn)
        n["edges_total"] = stats["edges_total"]
        n["edges_unresolved"] = stats["edges_unresolved"]
    try:
        n["pending_vectors"] = len(sections_for_embedding(only_missing=True))
    except Exception:
        n["pending_vectors"] = -1   # vec0 unavailable (vector-less env)
    print(f"[ingest:html] done: {n}")
    return n


def ingest_context_pdf(pdf_path: str | Path, scope: str) -> dict:
    """Ingest one PDF as per-case context, isolated to `scope` (e.g. "doc:42").
    Chunks compete in retrieval only for that case, never the global corpus
    (DESIGN.md §7). effective_from=None → always in force (no date gating)."""
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"Context PDF not found: {pdf_path}")
    secs, _full, _dt, _eff = _parse_one(pdf_path, generation=1)
    for s in secs:
        # Namespace node_ids by scope so a context file that also exists in the
        # global corpus can't collide on UNIQUE(node_id, version) and overwrite
        # global rows. Parent links (rare for memos) are namespaced to match.
        s["node_id"] = f"{scope}::{s['node_id']}"[:160]
        if s.get("parent_node_id"):
            s["parent_node_id"] = f"{scope}::{s['parent_node_id']}"[:160]
        s["doc_type"] = "case_context"
        s["scope"] = scope
        s["version"] = 1
        s["effective_from"] = None
        s["effective_to"] = None
    upsert_sections(secs)
    _build_indexes()  # rebuild FTS + embed only the new (missing) chunks
    return {"source": pdf_path.name, "scope": scope, "chunks": len(secs)}
