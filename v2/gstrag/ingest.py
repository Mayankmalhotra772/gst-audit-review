"""V2 ingest orchestrator.

Corpora → parser routing:
  dataset/*.pdf      → statute parser (bare-law book) or guidance-PDF parser
  circulars/*.html   → Taxmann guidance-HTML parser  (NEW corpus in V2)
  circulars/*.pdf    → guidance-PDF parser
  cases/*.html       → Taxmann judgment parser

Shared downstream: store chunks (page spans) → citation edges → incremental
FTS → resolve graph → refresh in-degree. Embedding stays DECOUPLED (offline
bge-m3 via embed.py export/import). Enrichment is a separate idempotent stage
(enrich.py) so ingest never blocks on the LLM.

Incremental: sha256 registry per file; unchanged files skip; changed files get
a new generation and the old one's in-force rows are closed (as-of correct).
"""
from __future__ import annotations

import hashlib
import re
from datetime import date, timedelta
from pathlib import Path

from .citations import refresh_in_degree, resolve_targets, store_edges_for_chunks
from .config import GST_START, settings
from .db import fts_add_rows, get_conn, init_db, now
from .parsers.common import Chunk, node_slug
from .parsers.guidance_pdf import parse_guidance_pdf
from .parsers.statute import parse_statute_pdf
from .parsers.taxmann_html import parse_guidance_html, parse_judgment_file


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _day_before(iso_date: str | None) -> str | None:
    if not iso_date:
        return None
    try:
        return (date.fromisoformat(iso_date) - timedelta(days=1)).isoformat()
    except Exception:
        return iso_date


def _get_source(conn, filename: str):
    return conn.execute(
        "SELECT * FROM sources WHERE filename=? ORDER BY generation DESC LIMIT 1",
        (filename,)).fetchone()


def _supersede(conn, filename: str, effective_to: str | None) -> None:
    if not effective_to:
        return
    conn.execute(
        "UPDATE chunks SET effective_to=? WHERE effective_to IS NULL AND source_id IN"
        " (SELECT id FROM sources WHERE filename=?)", (effective_to, filename))


# 2026-07-10 metadata schema: chunk.meta keys persisted to columns.
_META_KEYS = ("act", "provision_type", "provision_num", "edition",
              "instrument_type", "instrument_no", "notif_subtype",
              "issued_date", "year", "court_level", "court_place", "tax_family")


def _meta_values(c: Chunk) -> tuple:
    vals = []
    for k in _META_KEYS:
        v = c.meta.get(k, 0 if k == "year" else "")
        vals.append(v if v is not None else (0 if k == "year" else ""))
    return tuple(vals)


def _store(conn, *, path: Path, corpus: str, doc_type: str, label: str,
           eff_from: str | None, generation: int, pages: int,
           chunks: list[Chunk], sha: str, notification_ref: str = "",
           scope: str = "global") -> list[int]:
    cur = conn.execute(
        "INSERT OR REPLACE INTO sources"
        " (filename, path, corpus, sha256, doc_type, label, effective_from,"
        "  generation, pages, chunks, ingested_at)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (path.name, str(path), corpus, sha, doc_type, label, eff_from,
         generation, pages, len(chunks), now()))
    source_id = cur.lastrowid

    src_ns = node_slug(path.stem, 40)
    ids: list[int] = []
    for c in chunks:
        nid = f"{src_ns}__g{generation}__{c.node_id[:60]}__{c.seq}"
        parent = (f"{src_ns}__g{generation}__{c.parent_node_id[:60]}__0"
                  if c.parent_node_id else None)
        # parent seq is unknown in general; resolve by prefix instead:
        if c.parent_node_id:
            parent = None  # set below via prefix map
        cur = conn.execute(
            "INSERT OR REPLACE INTO chunks"
            " (node_id, version, source_id, parent_node_id, seq, level, title,"
            "  text, char_start, char_end, page_start, page_end, doc_type, scope,"
            "  effective_from, effective_to, notification_ref,"
            "  act, provision_type, provision_num, edition, instrument_type,"
            "  instrument_no, notif_subtype, issued_date, year, court_level,"
            "  court_place, tax_family)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (nid, generation, source_id, parent, c.seq, c.level, c.title,
             c.text, c.char_start, c.char_end, c.page_start, c.page_end,
             doc_type, scope, eff_from, None, notification_ref,
             *_meta_values(c)))
        ids.append(cur.lastrowid)
        c.meta["db_node_id"] = nid

    # Second pass: resolve parent links by original node_id → namespaced id.
    by_orig = {c.node_id: c.meta["db_node_id"] for c in chunks}
    for c in chunks:
        if c.parent_node_id and c.parent_node_id in by_orig:
            conn.execute("UPDATE chunks SET parent_node_id=? WHERE node_id=?",
                         (by_orig[c.parent_node_id], c.meta["db_node_id"]))

    fts_add_rows(conn, ids)
    return ids


def _looks_like_bare_law(path: Path) -> bool:
    n = path.name.lower()
    return "bare-law" in n or "bare_law" in n or n.startswith("gst-acts")


_STATUTE_SPLIT_RE = re.compile(r"(?im)^\s*[*•]?\s*(?:section|rule)\s+\d+")


def ingest_statute_dir(reset: bool = False) -> dict:
    """dataset/: the bare-law book → statute parser; everything else →
    guidance-PDF parser. Content check (≥15 Section/Rule headings) rescues a
    misnamed statute file."""
    init_db()
    folder = Path(settings.statute_dir)
    stats = {"processed": 0, "skipped": 0, "chunks": 0, "errors": 0}
    for path in sorted(folder.glob("*.pdf")):
        try:
            stats_one = _ingest_pdf(path, corpus="statute_pdf", reset=reset)
            stats["processed" if stats_one["ingested"] else "skipped"] += 1
            stats["chunks"] += stats_one["chunks"]
        except Exception as exc:
            print(f"[ingest] {path.name}: {exc}")
            stats["errors"] += 1
    _post_ingest()
    return stats


def _ingest_pdf(path: Path, corpus: str, reset: bool = False) -> dict:
    sha = _sha256(path)
    with get_conn() as conn:
        existing = None if reset else _get_source(conn, path.name)
        if existing and existing["sha256"] == sha:
            return {"ingested": False, "chunks": 0}
        generation = (existing["generation"] + 1) if existing else 1

        # Route: statute book vs guidance memo (name first, content rescue).
        full_probe = None
        if _looks_like_bare_law(path):
            statute = True
        else:
            chunks_g, meta_g, full_probe, pages_g = parse_guidance_pdf(path)
            statute = len(_STATUTE_SPLIT_RE.findall(full_probe)) >= 15

        if statute:
            chunks, _full, pages = parse_statute_pdf(path)
            rul = sum(1 for c in chunks if c.level == "rule")
            sec = sum(1 for c in chunks if c.level == "section")
            # The bare-law book mixes Acts and Rules; store per-chunk doc_type.
            if existing:
                _supersede(conn, path.name, _day_before(GST_START))
            cur = conn.execute(
                "INSERT OR REPLACE INTO sources (filename, path, corpus, sha256,"
                " doc_type, label, effective_from, generation, pages, chunks,"
                " ingested_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (path.name, str(path), corpus, sha,
                 "rule" if rul > sec else "act", path.stem, GST_START,
                 generation, pages, len(chunks), now()))
            source_id = cur.lastrowid
            src_ns = node_slug(path.stem, 40)
            ids = []
            chapter_map: dict[str, str] = {}
            # 2026-07-10: non-current editions kept for the amendment timeline
            # but retrieval-excluded (excluded=1).
            cur_ed = settings.current_statute_edition
            for c in chunks:
                dt = {"rule": "rule", "schedule": "schedule",
                      "chapter": "act", "section": "act",
                      "document": "act"}[c.level]
                ed = c.meta.get("edition", "")
                stale = 1 if (ed and cur_ed and ed != cur_ed
                              and ed != cur_ed[:4]) else 0
                nid = f"{src_ns}__g{generation}__{c.node_id[:60]}__{c.seq}"
                parent = chapter_map.get(c.parent_node_id or "", None)
                cur2 = conn.execute(
                    "INSERT OR REPLACE INTO chunks (node_id, version, source_id,"
                    " parent_node_id, seq, level, title, text, char_start,"
                    " char_end, page_start, page_end, doc_type, scope,"
                    " effective_from, effective_to, notification_ref, excluded,"
                    " act, provision_type, provision_num, edition, instrument_type,"
                    " instrument_no, notif_subtype, issued_date, year, court_level,"
                    " court_place, tax_family)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (nid, generation, source_id, parent, c.seq, c.level, c.title,
                     c.text, c.char_start, c.char_end, c.page_start, c.page_end,
                     dt, "global", GST_START, None, "", stale,
                     *_meta_values(c)))
                ids.append(cur2.lastrowid)
                if c.level == "chapter":
                    chapter_map[c.node_id] = nid
            fts_add_rows(conn, ids)
            return {"ingested": True, "chunks": len(ids)}

        # Guidance PDF.
        if full_probe is None:
            chunks_g, meta_g, _full, pages_g = parse_guidance_pdf(path)
        eff = meta_g["effective_from"] or GST_START
        if existing:
            _supersede(conn, path.name, _day_before(eff))
        for c in chunks_g:
            c.node_id = c.node_id  # namespaced in _store
        ids = _store(conn, path=path, corpus=corpus, doc_type=meta_g["doc_type"],
                     label=meta_g["label"], eff_from=eff, generation=generation,
                     pages=pages_g, chunks=chunks_g, sha=sha)
        rows = [{"node_id": c.meta["db_node_id"], "doc_type": meta_g["doc_type"],
                 "text": c.text} for c in chunks_g]
        store_edges_for_chunks(conn, rows)
        return {"ingested": True, "chunks": len(ids)}


def ingest_guidance_html_dir(limit: int | None = None) -> dict:
    """circulars/: 1,806 Taxmann guidance HTML + a few PDFs (NEW in V2)."""
    init_db()
    folder = Path(settings.guidance_html_dir)
    stats = {"ingested": 0, "skipped": 0, "errors": 0, "chunks": 0}
    files = sorted(folder.iterdir())
    for path in files:
        if limit and stats["ingested"] >= limit:
            break
        try:
            if path.suffix.lower() == ".pdf":
                one = _ingest_pdf(path, corpus="guidance_pdf")
                stats["ingested" if one["ingested"] else "skipped"] += 1
                stats["chunks"] += one["chunks"]
                continue
            if path.suffix.lower() != ".html":
                continue
            sha = _sha256(path)
            with get_conn() as conn:
                existing = _get_source(conn, path.name)
                if existing and existing["sha256"] == sha:
                    stats["skipped"] += 1
                    continue
                generation = (existing["generation"] + 1) if existing else 1
                chunks, meta, _full = parse_guidance_html(path)
                eff = meta["effective_from"] or GST_START
                if existing:
                    _supersede(conn, path.name, _day_before(eff))
                ids = _store(conn, path=path, corpus="guidance_html",
                             doc_type=meta["doc_type"], label=meta["label"],
                             eff_from=eff, generation=generation, pages=0,
                             chunks=chunks, sha=sha,
                             notification_ref=meta.get("number") or "")
                rows = [{"node_id": c.meta["db_node_id"],
                         "doc_type": meta["doc_type"], "text": c.text}
                        for c in chunks]
                store_edges_for_chunks(conn, rows)
                stats["ingested"] += 1
                stats["chunks"] += len(ids)
        except Exception as exc:
            stats["errors"] += 1
            if stats["errors"] <= 5:
                print(f"[ingest:ghtml] {path.name}: {exc}")
        if stats["ingested"] and stats["ingested"] % 300 == 0:
            print(f"[ingest:ghtml] {stats}")
    _post_ingest()
    return stats


def ingest_judgments_dir(limit: int | None = None, newest_first: bool = True) -> dict:
    """cases/: 17,662 Taxmann judgment HTML. GST-only; neutral-citation dedup;
    zero LLM calls; vectors decoupled (offline)."""
    init_db()
    folder = Path(settings.cases_dir)
    files = sorted(folder.glob("*.html"), key=lambda p: p.stem, reverse=newest_first)
    stats = {"ingested": 0, "chunks": 0, "non_gst": 0, "dup": 0,
             "unchanged": 0, "errors": 0}
    for path in files:
        if limit and stats["ingested"] >= limit:
            break
        sha = _sha256(path)
        with get_conn() as conn:
            existing = _get_source(conn, path.name)
            if existing and existing["sha256"] == sha:
                stats["unchanged"] += 1
                continue
            generation = (existing["generation"] + 1) if existing else 1
            try:
                # 2026-07-10: legacy (pre-GST) families are INGESTED with
                # tax_family='legacy' and default-excluded at retrieval;
                # ValueError now only means no Taxmann masthead at all.
                chunks, jmeta, full_text = parse_judgment_file(
                    path, allow_non_gst=True)
            except ValueError:
                conn.execute(
                    "INSERT OR REPLACE INTO sources (filename, path, corpus,"
                    " sha256, doc_type, generation, ingested_at)"
                    " VALUES (?,?,?,?,?,?,?)",
                    (path.name, str(path), "judgment_html", sha, "non_gst",
                     generation, now()))
                stats["non_gst"] += 1
                continue
            except Exception as exc:
                stats["errors"] += 1
                if stats["errors"] <= 5:
                    print(f"[ingest:cases] {path.name}: {exc}")
                continue
            if jmeta.get("tax_family") == "legacy":
                stats["legacy"] = stats.get("legacy", 0) + 1

            bare_cite = jmeta["neutral_citation"].split(" (")[0]
            if bare_cite and not existing:
                dup = conn.execute(
                    "SELECT 1 FROM chunks WHERE doc_type='judgment'"
                    " AND notification_ref=? AND source_id NOT IN"
                    " (SELECT id FROM sources WHERE filename=?) LIMIT 1",
                    (bare_cite, path.name)).fetchone()
                if dup:
                    conn.execute(
                        "INSERT OR REPLACE INTO sources (filename, path, corpus,"
                        " sha256, doc_type, generation, ingested_at)"
                        " VALUES (?,?,?,?,?,?,?)",
                        (path.name, str(path), "judgment_html", sha, "duplicate",
                         generation, now()))
                    stats["dup"] += 1
                    continue

            eff = jmeta["decision_date"] or GST_START
            if existing:
                _supersede(conn, path.name, _day_before(eff))
            ids = _store(conn, path=path, corpus="judgment_html",
                         doc_type="judgment", label=jmeta["neutral_citation"],
                         eff_from=eff, generation=generation, pages=0,
                         chunks=chunks, sha=sha, notification_ref=bare_cite)
            hn_db_node = chunks[0].meta["db_node_id"]
            conn.execute(
                "INSERT OR REPLACE INTO judgment_meta (node_id, neutral_citation,"
                " court, court_level, bench_state, decision_date, outcome)"
                " VALUES (?,?,?,?,?,?,?)",
                (hn_db_node, jmeta["neutral_citation"], jmeta["court"],
                 jmeta["court_level"], jmeta["bench_state"],
                 jmeta["decision_date"], jmeta["outcome"]))
            # Edges from FULL text, headnote node = canonical source.
            store_edges_for_chunks(
                conn, [{"node_id": hn_db_node, "doc_type": "judgment",
                        "text": full_text}],
                self_citation=bare_cite or None)
            stats["ingested"] += 1
            stats["chunks"] += len(ids)
        if stats["ingested"] and stats["ingested"] % 250 == 0:
            print(f"[ingest:cases] {stats}")
    _post_ingest()
    print(f"[ingest:cases] done: {stats}")
    return stats


def _post_ingest() -> None:
    with get_conn() as conn:
        r = resolve_targets(conn)
        refresh_in_degree(conn)
    print(f"[ingest] graph: {r['edges_total']} edges, "
          f"{r['edges_unresolved']} unresolved, {r['keys_mapped']} keys")
    # Invalidate retriever pin maps (V1 lesson #2: stale caches after ingest).
    try:
        from . import retriever
        retriever.invalidate_caches()
    except Exception:
        pass


def ingest_all(judgment_limit: int | None = None) -> dict:
    a = ingest_statute_dir()
    b = ingest_guidance_html_dir()
    c = ingest_judgments_dir(limit=judgment_limit)
    return {"statute": a, "guidance": b, "judgments": c}
