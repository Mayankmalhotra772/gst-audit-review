"""Ingest the GST regulation PDF into SQLite as a section tree.

Pipeline:
  pdfplumber page-by-page extraction
  → regex split on Section/Rule/Chapter/Schedule headings
  → build Chapter → Section/Rule tree
  → store nodes in gst_sections (SQLite)
  → (optional) Groq llama-3.1-8b-instant generates summary per node

No vectors. No embeddings. No ChromaDB.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

import pdfplumber

from ..config import settings
from .store import reset_sections, section_count, update_summary, upsert_sections

HEADING_RE = re.compile(
    r"(?m)^\s*((?:Section|Rule)\s+\d+[A-Z]?\s*[.\-—]?"
    r"|(?:Chapter|Schedule)\s+(?:[IVXLCDM]+|\d+)\b[^\n]{0,80}"
    r"|\b(\d+[A-Z]?)\.\s+[A-Z][^\n]{10,80}(?=\n))",  # bare "9. Levy and collection..."
    re.IGNORECASE,
)

# Matches sub-provision markers like (1), (2), (a), (b), (i), (ii) at line start.
SUB_RE = re.compile(r"(?m)^\s*(\(\d+\)|\([a-z]\)|\([ivxlcdm]+\))\s+\S")

SUMMARY_SYSTEM = (
    "You are a GST law expert. Given a section of the GST Acts & Rules, "
    "write a 4-5 sentence summary covering: what it governs, key conditions, "
    "thresholds/limits mentioned, important legal terms, cross-references to "
    "other sections/rules, and practical implications for taxpayers. "
    "Include specific numbers, percentages, and time limits if present. "
    "Be precise and use GST terminology."
)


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


def _split_sub_provisions(section: dict) -> list[dict]:
    """Split a long section into sub-provision chunks if it has (1)/(2)/(a)/(b) markers.
    Returns list of sub-nodes (or just the original if no split needed).
    """
    text = section["text"]
    # Only split sections longer than 800 chars with sub-provision markers.
    if len(text) < 800 or not SUB_RE.search(text):
        return [section]

    matches = list(SUB_RE.finditer(text))
    if len(matches) < 2:
        return [section]

    chunks = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        chunk_text = text[start:end].strip()
        if len(chunk_text) < 60:
            continue
        marker = m.group(1).strip("()")
        sub_nid = f"{section['node_id']}_{marker}"[:60]
        sub_title = f"{section['title']} {m.group(1)}"
        chunks.append({
            **section,
            "node_id": sub_nid,
            "title": sub_title,
            "parent_node_id": section["node_id"],
            "level": "sub_provision",
            "text": chunk_text,
            "summary": "",
        })

    # Keep parent node with intro text (before first sub-provision).
    intro = text[:matches[0].start()].strip()
    if len(intro) > 60:
        parent = {**section, "text": intro, "summary": ""}
        return [parent] + chunks
    return chunks if chunks else [section]


def _groq_client():
    from openai import OpenAI
    # Cerebras gpt-oss-120b — 2,400 RPD, 120B model, fast dedicated silicon.
    return OpenAI(
        api_key=settings.cerebras_api_key,
        base_url="https://api.cerebras.ai/v1",
        max_retries=5,
        timeout=60.0,
    )


def _generate_summaries(sections: list[dict]) -> None:
    """Generate Groq summaries for sections that don't have one yet.
    Updates SQLite in-place. Rate-limited to ~20 req/min (3s sleep).
    """
    if not settings.groq_api_key:
        print("[ingest] GROQ_API_KEY not set — skipping summaries.")
        return

    client = _groq_client()
    pending = [s for s in sections if not s.get("summary")]
    total = len(pending)
    print(f"[ingest] Generating summaries for {total} sections via Cerebras (~{total*13//60} min)...")

    for i, section in enumerate(pending, 1):
        # Truncate section text to keep tokens low.
        text_excerpt = section["text"][:3000].strip()
        try:
            resp = client.chat.completions.create(
                model="gpt-oss-120b",
                messages=[
                    {"role": "system", "content": SUMMARY_SYSTEM},
                    {"role": "user", "content": f"Section: {section['title']}\n\n{text_excerpt}"},
                ],
                temperature=0.1,
                max_tokens=400,
            )
            summary = (resp.choices[0].message.content or "").strip()
        except Exception as exc:
            print(f"[ingest] summary failed for {section['node_id']}: {exc}")
            summary = ""

        if summary:
            update_summary(section["node_id"], summary)
            section["summary"] = summary

        if i % 10 == 0:
            print(f"[ingest]   {i}/{total} done...")

        # Cerebras 5 RPM — 15s sleep with buffer for queue congestion.
        time.sleep(15)

    print(f"[ingest] Summaries complete.")


def ingest_pdfs(
    pdf_paths: list[str | Path] | None = None,
    reset: bool = True,
    summarize: bool = True,
) -> dict:
    if pdf_paths is None:
        pdf_paths = [settings.gst_pdf_path]
    pdf_paths = [Path(p) for p in pdf_paths]

    if reset:
        reset_sections()

    total_sections = 0

    for pdf_path in pdf_paths:
        if not pdf_path.exists():
            raise FileNotFoundError(f"GST PDF not found: {pdf_path}")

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
        source = pdf_path.name

        matches = list(HEADING_RE.finditer(full_text))
        if not matches:
            upsert_sections([{
                "node_id": _node_id(source), "title": source,
                "parent_node_id": None, "level": "document",
                "page_num": 1, "text": full_text[:8000],
                "source": source, "summary": "",
            }])
            total_sections += 1
            continue

        sections: list[dict] = []
        current_chapter: str | None = None

        for i, m in enumerate(matches):
            title = re.sub(r"[\s.\-—]+$", "", m.group(1).strip()).strip()
            start = m.start()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(full_text)
            body = full_text[start:end].strip()

            if len(body) < 60:
                continue

            level = _level(title)
            nid = _node_id(title)
            page = _page_at(start, page_map)

            if level == "chapter":
                current_chapter = nid

            sections.append({
                "node_id": nid, "title": title,
                "parent_node_id": current_chapter if level != "chapter" else None,
                "level": level, "page_num": page,
                "text": body, "source": source, "summary": "",
            })

        # Split long sections into sub-provision chunks.
        expanded: list[dict] = []
        for sec in sections:
            expanded.extend(_split_sub_provisions(sec))

        upsert_sections(expanded)
        total_sections += len(expanded)

        if summarize:
            _generate_summaries(expanded)

    count = section_count()
    return {"sources": [Path(p).name for p in pdf_paths], "sections": total_sections, "total": count}
