"""V3 ingest orchestrator (plan.md S1-S5).

statute:   pages.jsonl → hierarchy → nodes + amendments + versions +
           parent/child chunks (+FTS)
guidance:  circulars/*.html|pdf + dataset/*.pdf → flat doc chunks (+metadata)
judgments: cases/*.html → headnote+order chunks, parent-linked (+metadata)
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from . import citations
from .amendments import parse_footnote, materialize_versions
from .config import GST_START, settings
from .db import fts_add_rows, get_conn, init_db, now
from .extract import extract_pages, load_extract
from .flat.guidance_pdf import parse_guidance_pdf
from .flat.taxmann_html import parse_guidance_html, parse_judgment_file
from .hierarchy import Node, parse_book, walk


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 16), b""):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------ statute

_META_COLS = ("act, provision_type, provision_num, edition, instrument_type,"
              " instrument_no, notif_subtype, issued_date, year, court_level,"
              " court_place, tax_family")

_CHUNK_SQL = (
    "INSERT INTO chunks (node_id, version_id, parent_chunk_id, role, title,"
    " path, text, doc_type, scope, " + _META_COLS + ", effective_from,"
    " effective_to, page_start, page_end, notification_ref, excluded, source_id)"
    " VALUES (" + ",".join("?" * 28) + ")")


def _chunk_row(*, node_pk=None, version_id=None, parent_chunk_id=None, role,
               title, path="", text, doc_type, scope="global", meta=None,
               eff_from=None, eff_to=None, ps=0, pe=0, ntf_ref="", excluded=0,
               source_id=None) -> tuple:
    m = meta or {}
    return (node_pk, version_id, parent_chunk_id, role, title, path, text,
            doc_type, scope,
            m.get("act", ""), m.get("provision_type", ""),
            m.get("provision_num", ""), m.get("edition", ""),
            m.get("instrument_type", ""), m.get("instrument_no", ""),
            m.get("notif_subtype", ""), m.get("issued_date", ""),
            int(m.get("year", 0) or 0), m.get("court_level", ""),
            m.get("court_place", ""), m.get("tax_family", ""),
            eff_from, eff_to, ps, pe, ntf_ref, excluded, source_id)


_ACT_DISPLAY = {
    "cgst_act": "CGST Act", "cgst_rules": "CGST Rules", "igst_act": "IGST Act",
    "igst_rules": "IGST Rules", "utgst_act": "UTGST Act",
    "compensation_act": "GST (Compensation to States) Act",
    "constitution_amendment": "Constitution (101st Amendment) Act",
}


def _title(n: Node) -> str:
    act = _ACT_DISPLAY.get(n.act, n.act)
    base = f"{n.label}, {act}"
    return f"{base} — {n.heading}" if n.heading else base


def _path(n: Node) -> str:
    parts = [_ACT_DISPLAY.get(n.act, n.act)]
    chain = []
    p = n
    while p is not None:
        chain.append(p)
        p = p.parent
    for x in reversed(chain):
        if x.kind == "chapter":
            parts.append(x.label)
        elif x.kind in ("section", "rule", "schedule"):
            parts.append(f"{x.label}" + (f" ({x.heading})" if x.heading else ""))
        else:
            parts.append(x.label)
    return " > ".join(parts)


def ingest_statute_book(pdf_path: Path, pages_jsonl: Path | None = None,
                        edition: str | None = None) -> dict:
    """Full statute pipeline for the bare-law book (S1→S5)."""
    init_db()
    edition = edition or settings.current_statute_edition
    pages_jsonl = pages_jsonl or (settings.data_path / "barelaw_pages.jsonl")
    if not pages_jsonl.exists():
        print("[ingest] extracting pages (slow, resumable)…")
        extract_pages(pdf_path, pages_jsonl)
    pages = load_extract(pages_jsonl)
    tops, _full, unanchored = parse_book(pages)

    stats = {"nodes": 0, "amendments": 0, "versions": 0, "chunks": 0,
             "unanchored_fn": len(unanchored)}
    stale = edition != settings.current_statute_edition
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT OR REPLACE INTO sources (filename, path, corpus, sha256,"
            " doc_type, label, edition, generation, pages, ingested_at)"
            " VALUES (?,?,?,?,?,?,?,1,?,?)",
            (pdf_path.name, str(pdf_path), "statute_pdf", _sha(pdf_path),
             "act", pdf_path.stem, edition, len(pages), now()))
        source_id = cur.lastrowid

        chunk_ids: list[int] = []
        for n in walk(tops):
            if n.kind == "chapter":
                cur = conn.execute(
                    "INSERT OR REPLACE INTO nodes (node_id, parent_id, kind, act,"
                    " num, label, heading, seq, source_id, char_start, char_end,"
                    " page_start, page_end) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (n.node_id, None, n.kind, n.act, n.num, n.label, n.heading,
                     n.seq, source_id, n.char_start, n.char_end,
                     n.page_start, n.page_end))
                n_pk = cur.lastrowid
                n._pk = n_pk
                stats["nodes"] += 1
                continue
            if n.kind not in ("section", "rule", "schedule"):
                continue      # sub-units stored as chunks; nodes kept lean
            parent_pk = getattr(n.parent, "_pk", None) if n.parent else None
            cur = conn.execute(
                "INSERT OR REPLACE INTO nodes (node_id, parent_id, kind, act,"
                " num, label, heading, seq, source_id, char_start, char_end,"
                " page_start, page_end) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (n.node_id, parent_pk, n.kind, n.act, n.num, n.label,
                 n.heading, n.seq, source_id, n.char_start, n.char_end,
                 n.page_start, n.page_end))
            node_pk = cur.lastrowid
            stats["nodes"] += 1

            # --- S3: amendments + versions ---
            events = []
            for f in n.footnotes:
                ev = parse_footnote(f["text"])
                ev.target_label = f.get("target_label", "")
                ev.footnote_marker = f["marker"]
                events.append(ev)
            versions = materialize_versions(n.text, events, GST_START)
            v_ids: dict[int, int] = {}
            for v in versions:
                cur = conn.execute(
                    "INSERT OR REPLACE INTO versions (node_id, version,"
                    " effective_from, effective_to, text, reconstruction,"
                    " title_note) VALUES (?,?,?,?,?,?,?)",
                    (node_pk, v["version"], v["effective_from"],
                     v["effective_to"], v["text"], v["reconstruction"],
                     v["title_note"]))
                v_ids[v["version"]] = cur.lastrowid
                stats["versions"] += 1
            for ev in events:
                conn.execute(
                    "INSERT INTO amendments (node_id, target_label, amend_type,"
                    " instrument, instrument_date, effective_from, prev_text,"
                    " description, footnote_marker) VALUES (?,?,?,?,?,?,?,?,?)",
                    (node_pk, ev.target_label, ev.amend_type, ev.instrument,
                     ev.instrument_date, ev.effective_from, ev.prev_text,
                     ev.description, ev.footnote_marker))
                stats["amendments"] += 1

            # --- S4: chunks (current version live; older versions excluded) ---
            meta = {"act": n.act, "provision_type": n.kind,
                    "provision_num": n.num, "edition": edition}
            dt = {"section": "act", "rule": "rule", "schedule": "schedule"}[n.kind]
            cur_v = versions[-1]
            for v in versions:
                is_cur = v["version"] == cur_v["version"]
                excl = 1 if (stale or not is_cur) else 0
                title = _title(n) + (("  " + v["title_note"]) if v["title_note"] and not is_cur else "")
                cur = conn.execute(_CHUNK_SQL, _chunk_row(
                    node_pk=node_pk, version_id=v_ids[v["version"]],
                    role="parent", title=title, path=_path(n), text=v["text"],
                    doc_type=dt, meta=meta, eff_from=v["effective_from"],
                    eff_to=v["effective_to"], ps=n.page_start, pe=n.page_end,
                    excluded=excl, source_id=source_id))
                parent_cid = cur.lastrowid
                chunk_ids.append(parent_cid)
                stats["chunks"] += 1
                if not is_cur or excl:
                    continue                       # children only for live version
                if len(v["text"]) < settings.parent_only_chars:
                    continue
                for ch in n.children:
                    if len(ch.text) < 40:
                        continue
                    child_title = f"{ch.label}, {_ACT_DISPLAY.get(n.act, n.act)}"
                    head = f"{ch.label} — {n.heading}. " if n.heading else f"{ch.label}. "
                    cur = conn.execute(_CHUNK_SQL, _chunk_row(
                        node_pk=node_pk, version_id=v_ids[v["version"]],
                        parent_chunk_id=parent_cid, role="child",
                        title=child_title, path=_path(n) + f" > {ch.label}",
                        text=head + ch.text, doc_type=dt, meta=meta,
                        eff_from=v["effective_from"], eff_to=v["effective_to"],
                        ps=n.page_start, pe=n.page_end, source_id=source_id))
                    chunk_ids.append(cur.lastrowid)
                    stats["chunks"] += 1
        fts_add_rows(conn, chunk_ids)
    print(f"[ingest:statute] {stats}")
    return stats


# ------------------------------------------------------------------ guidance

def ingest_guidance(limit: int | None = None) -> dict:
    init_db()
    stats = {"ingested": 0, "chunks": 0, "errors": 0, "skipped": 0}
    folders = [Path(settings.guidance_html_dir), Path(settings.statute_dir)]
    with get_conn() as conn:
        seen = {r[0] for r in conn.execute("SELECT filename FROM sources")}
    for folder in folders:
        for path in sorted(folder.iterdir()):
            if limit and stats["ingested"] >= limit:
                break
            if path.name in seen or path.name.startswith("GST-Acts-and-Rules"):
                stats["skipped"] += 1
                continue
            try:
                if path.suffix.lower() == ".html":
                    chunks, meta, _ = parse_guidance_html(path)
                    pages = 0
                elif path.suffix.lower() == ".pdf":
                    if path.name.startswith("download ("):
                        continue          # 2022 statute editions: separate flow
                    chunks, meta, _full, pages = parse_guidance_pdf(path)
                else:
                    continue
            except Exception as exc:
                stats["errors"] += 1
                if stats["errors"] < 5:
                    print(f"[ingest:guid] {path.name}: {exc}")
                continue
            with get_conn() as conn:
                cur = conn.execute(
                    "INSERT OR REPLACE INTO sources (filename, path, corpus,"
                    " sha256, doc_type, label, generation, pages, ingested_at)"
                    " VALUES (?,?,?,?,?,?,1,?,?)",
                    (path.name, str(path),
                     "guidance_html" if path.suffix.lower() == ".html" else "guidance_pdf",
                     _sha(path), meta["doc_type"], meta["label"], pages, now()))
                sid = cur.lastrowid
                ids: list[int] = []
                head_cid = None
                for i, c in enumerate(chunks):
                    cur = conn.execute(_CHUNK_SQL, _chunk_row(
                        role="parent" if i == 0 else "child",
                        parent_chunk_id=head_cid,
                        title=c.title, text=c.text, doc_type=meta["doc_type"],
                        meta=c.meta, eff_from=meta.get("effective_from"),
                        ps=c.page_start, pe=c.page_end,
                        ntf_ref=meta.get("number") or "", source_id=sid))
                    if i == 0:
                        head_cid = cur.lastrowid
                    ids.append(cur.lastrowid)
                fts_add_rows(conn, ids)
                rows = [{"node_id": str(head_cid), "doc_type": meta["doc_type"],
                         "text": c.text} for c in chunks[:1]]
                citations.store_edges_for_chunks(conn, rows)
            stats["ingested"] += 1
            stats["chunks"] += len(chunks)
    _post()
    print(f"[ingest:guidance] {stats}")
    return stats


# ------------------------------------------------------------------ judgments

def ingest_judgments(limit: int | None = None, newest_first: bool = True) -> dict:
    init_db()
    folder = Path(settings.cases_dir)
    files = sorted(folder.glob("*.html"), key=lambda p: p.stem, reverse=newest_first)
    stats = {"ingested": 0, "chunks": 0, "non_gst": 0, "dup": 0, "errors": 0,
             "legacy": 0, "skipped": 0}
    with get_conn() as conn:
        seen = {r[0] for r in conn.execute("SELECT filename FROM sources")}
        cites = {r[0] for r in conn.execute(
            "SELECT DISTINCT notification_ref FROM chunks WHERE doc_type='judgment'")}
    for path in files:
        if limit and stats["ingested"] >= limit:
            break
        if path.name in seen:
            stats["skipped"] += 1
            continue
        try:
            chunks, jmeta, full_text = parse_judgment_file(path, allow_non_gst=True)
        except ValueError:
            stats["non_gst"] += 1
            continue
        except Exception as exc:
            stats["errors"] += 1
            if stats["errors"] < 5:
                print(f"[ingest:cases] {path.name}: {exc}")
            continue
        bare = jmeta["neutral_citation"].split(" (")[0]
        if bare and bare in cites:
            stats["dup"] += 1
            continue
        cites.add(bare)
        if jmeta.get("tax_family") == "legacy":
            stats["legacy"] += 1
        with get_conn() as conn:
            cur = conn.execute(
                "INSERT OR REPLACE INTO sources (filename, path, corpus, sha256,"
                " doc_type, label, generation, ingested_at)"
                " VALUES (?,?,?,?,?,?,1,?)",
                (path.name, str(path), "judgment_html", _sha(path), "judgment",
                 jmeta["neutral_citation"], now()))
            sid = cur.lastrowid
            ids: list[int] = []
            head_cid = None
            for i, c in enumerate(chunks):
                cur = conn.execute(_CHUNK_SQL, _chunk_row(
                    role="parent" if i == 0 else "child",
                    parent_chunk_id=head_cid, title=c.title, text=c.text,
                    doc_type="judgment", meta=c.meta,
                    eff_from=jmeta.get("decision_date"), ntf_ref=bare,
                    source_id=sid))
                if i == 0:
                    head_cid = cur.lastrowid
                ids.append(cur.lastrowid)
            fts_add_rows(conn, ids)
            conn.execute(
                "INSERT OR REPLACE INTO judgment_meta (node_id, neutral_citation,"
                " court, court_level, bench_state, decision_date, outcome)"
                " VALUES (?,?,?,?,?,?,?)",
                (str(head_cid), jmeta["neutral_citation"], jmeta["court"],
                 jmeta["court_level"], jmeta["bench_state"],
                 jmeta["decision_date"], jmeta["outcome"]))
            citations.store_edges_for_chunks(
                conn, [{"node_id": str(head_cid), "doc_type": "judgment",
                        "text": full_text}], self_citation=bare or None)
        stats["ingested"] += 1
        stats["chunks"] += len(chunks)
        if stats["ingested"] % 500 == 0:
            print(f"[ingest:cases] {stats}", flush=True)
    _post()
    print(f"[ingest:cases] {stats}")
    return stats


_NTF_IN_INSTR = re.compile(r"(?i)Notification\s+No\.?\s*([\d/OlI]+)\s*[-–]?\s*"
                           r"(C\.?T\.?|Central Tax(?:\s*\(Rate\))?|CT\s*\(R\))?")


def link_amendments_to_notifications() -> int:
    """Normalized amendment→notification link (user design 2026-07-10):
    the timeline event stores only the reference; the notification's content
    lives ONCE in its own chunks. Resolves amendments.instrument to the
    notification's head chunk id via the guidance pin map."""
    from .citations import _ocr_num, build_guidance_map
    n = 0
    with get_conn() as conn:
        gmap = build_guidance_map(conn)
        rows = conn.execute(
            "SELECT id, instrument FROM amendments"
            " WHERE instrument LIKE '%otification%'"
            " AND instrument_chunk_id IS NULL").fetchall()
        for aid, instr in rows:
            m = _NTF_IN_INSTR.search(instr or "")
            if not m:
                continue
            num = _ocr_num(m.group(1)).strip("/.-")
            sub = (m.group(2) or "").lower().replace(".", "").replace(" ", "")
            code = {"ct": "CT", "centraltax": "CT",
                    "centraltax(rate)": "CTR", "ct(r)": "CTR"}.get(sub, "CT")
            cid = gmap.get(f"NTF:{num}-{code}") or gmap.get(f"NTF:{num}")
            if cid:
                conn.execute("UPDATE amendments SET instrument_chunk_id=?"
                             " WHERE id=?", (cid, aid))
                n += 1
    print(f"[link] {n} amendment→notification links resolved")
    return n


def _post() -> None:
    with get_conn() as conn:
        r = citations.resolve_targets(conn)
        citations.refresh_in_degree(conn)
    link_amendments_to_notifications()
    try:
        from . import retriever
        retriever.invalidate_caches()
    except Exception:
        pass
