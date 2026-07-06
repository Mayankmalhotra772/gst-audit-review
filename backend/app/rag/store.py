"""SQLite-backed GST section store + hybrid index helpers.

Sections live in gst_sections; the lexical (FTS5) and vector (sqlite-vec)
indexes are kept in the same DB and rebuilt from here (DESIGN.md §4)."""
from __future__ import annotations

from ..db import get_conn


def upsert_sections(sections: list[dict]) -> None:
    """Insert or replace sections. Each dict must have:
    node_id, title, parent_node_id, level, page_num, text, source.
    Optional: summary, doc_type, version, effective_from, effective_to, notification_ref."""
    for s in sections:
        s.setdefault("summary", "")
        s.setdefault("doc_type", "act")
        s.setdefault("scope", "global")
        s.setdefault("version", 1)
        s.setdefault("effective_from", None)
        s.setdefault("effective_to", None)
        s.setdefault("notification_ref", "")
    with get_conn() as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO gst_sections"
            " (node_id, title, parent_node_id, level, page_num, text, source, summary,"
            "  doc_type, scope, version, effective_from, effective_to, notification_ref)"
            " VALUES (:node_id, :title, :parent_node_id, :level, :page_num, :text, :source,"
            "  :summary, :doc_type, :scope, :version, :effective_from, :effective_to, :notification_ref)",
            sections,
        )


def update_summary(node_id: str, summary: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE gst_sections SET summary=? WHERE node_id=?",
            (summary, node_id),
        )


def get_all_sections() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM gst_sections ORDER BY id").fetchall()
        return [dict(r) for r in rows]


def get_sections_by_ids(ids: list[int]) -> dict[int, dict]:
    """Fetch sections by primary-key id. Returns {id: section_dict} for the
    hybrid retriever to join fused (id, score) results back to full rows."""
    if not ids:
        return {}
    placeholders = ",".join("?" for _ in ids)
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM gst_sections WHERE id IN ({placeholders})", ids
        ).fetchall()
    return {r["id"]: dict(r) for r in rows}


def get_sections_by_node_ids(node_ids: list[str]) -> dict[str, dict]:
    """Fetch section rows keyed by node_id (T4 v2 Stage-2c: resolve citation
    edge targets/sources to full rows). Returns {node_id: section_dict}."""
    if not node_ids:
        return {}
    placeholders = ",".join("?" for _ in node_ids)
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM gst_sections WHERE node_id IN ({placeholders})", list(node_ids)
        ).fetchall()
    out: dict[str, dict] = {}
    for r in rows:
        d = dict(r)
        out.setdefault(d["node_id"], d)
    return out


def citation_exists(citation: str, exclude_source: str) -> bool:
    """True if a judgment with this Taxmann neutral citation is already in the global
    corpus under a DIFFERENT filename — used to skip duplicate judgments at ingest.
    Matches the stored identity key (notification_ref) or the citation in the body."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM gst_sections"
            " WHERE doc_type='judgment' AND scope='global' AND source != ?"
            "   AND (notification_ref = ? OR text LIKE ?) LIMIT 1",
            (exclude_source, citation, f"%{citation}%"),
        ).fetchone()
    return row is not None


def section_count() -> int:
    try:
        with get_conn() as conn:
            return conn.execute("SELECT COUNT(*) FROM gst_sections").fetchone()[0]
    except Exception:
        return 0


def reset_sections() -> None:
    """Clear sections, the source registry, and both hybrid indexes."""
    with get_conn() as conn:
        conn.execute("DELETE FROM gst_sections")
        conn.execute("DELETE FROM law_sources")
        # External-content FTS: 'rebuild' resyncs it to the (now empty) table.
        try:
            conn.execute("INSERT INTO gst_fts(gst_fts) VALUES('rebuild')")
        except Exception as exc:
            print(f"[store] fts reset skipped: {exc}")
        try:
            conn.execute("DELETE FROM gst_vec")
        except Exception as exc:
            print(f"[store] vec reset skipped: {exc}")


# --- P3: incremental ingest source registry (DESIGN.md §6) ---

def get_source(filename: str) -> dict | None:
    """Latest registry record for a source file (highest generation), or None."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM law_sources WHERE filename=? ORDER BY generation DESC LIMIT 1",
            (filename,),
        ).fetchone()
    return dict(row) if row else None


def record_source(filename: str, sha256: str, doc_type: str, effective_from: str | None,
                  generation: int, sections: int) -> None:
    from ..db import now
    with get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO law_sources"
            " (filename, sha256, doc_type, effective_from, generation, sections, ingested_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (filename, sha256, doc_type, effective_from, generation, sections, now()),
        )


def supersede_source(filename: str, effective_to: str) -> int:
    """Close the in-force sections of a file's previous generation (set
    effective_to) so an updated generation takes over from its effective date."""
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE gst_sections SET effective_to=?"
            " WHERE source=? AND effective_to IS NULL",
            (effective_to, filename),
        )
        return cur.rowcount


def rebuild_fts() -> None:
    """Repopulate the FTS5 index from gst_sections (full rebuild — batch ingest)."""
    with get_conn() as conn:
        conn.execute("INSERT INTO gst_fts(gst_fts) VALUES('rebuild')")


def delete_scope(scope: str) -> int:
    """Remove all chunks for a scope (e.g. a case's context) from sections,
    the vector index, and the lexical index (DESIGN.md §7 lifecycle)."""
    with get_conn() as conn:
        ids = [r[0] for r in conn.execute(
            "SELECT id FROM gst_sections WHERE scope=?", (scope,)
        ).fetchall()]
        if not ids:
            return 0
        placeholders = ",".join("?" for _ in ids)
        conn.execute(f"DELETE FROM gst_vec WHERE rowid IN ({placeholders})", ids)
        # Child (body-window) vectors of the removed sections + their map rows.
        conn.execute(
            f"DELETE FROM gst_vec WHERE rowid IN"
            f" (SELECT vec_rowid FROM gst_vec_map WHERE section_id IN ({placeholders}))", ids)
        conn.execute(f"DELETE FROM gst_vec_map WHERE section_id IN ({placeholders})", ids)
        conn.execute(f"DELETE FROM gst_sections WHERE id IN ({placeholders})", ids)
        # Defensive: drop primary vector rows orphaned from sections (keeps vec
        # aligned). Child vectors (rowid >= CHILD_VEC_BASE) are kept — they map
        # via gst_vec_map, not by rowid == section id.
        conn.execute(
            "DELETE FROM gst_vec WHERE rowid < ? AND rowid NOT IN (SELECT id FROM gst_sections)",
            (CHILD_VEC_BASE,))
        conn.execute("INSERT INTO gst_fts(gst_fts) VALUES('rebuild')")
    return len(ids)


def count_scope(scope: str) -> int:
    with get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM gst_sections WHERE scope=?", (scope,)).fetchone()[0]


def sections_for_embedding(only_missing: bool = True) -> list[dict]:
    """Rows the vector index needs: id + the text we embed. With only_missing
    (default), returns only sections not yet in gst_vec — enables incremental
    ingest to embed just new/changed chunks (DESIGN.md §6)."""
    where = "WHERE id NOT IN (SELECT rowid FROM gst_vec)" if only_missing else ""
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT id, title, summary, text FROM gst_sections {where} ORDER BY id"
        ).fetchall()
    return [dict(r) for r in rows]


def upsert_embeddings(items: list[tuple[int, list[float]]]) -> None:
    """Write (section_id, vector) pairs into the sqlite-vec index."""
    if not items:
        return
    import sqlite_vec
    with get_conn() as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO gst_vec(rowid, embedding) VALUES (?, ?)",
            [(cid, sqlite_vec.serialize_float32(vec)) for cid, vec in items],
        )


# Child (body-window) vectors live at rowids offset from section ids so they
# never collide with primary vectors (rowid = section id).
CHILD_VEC_BASE = 10_000_000


def reset_child_vectors() -> None:
    """Drop all child (multi-vector) rows and the map — primary vectors stay."""
    with get_conn() as conn:
        conn.execute("DELETE FROM gst_vec WHERE rowid >= ?", (CHILD_VEC_BASE,))
        conn.execute("DELETE FROM gst_vec_map")


def upsert_child_embeddings(items: list[tuple[int, int, list[float]]]) -> None:
    """Write (vec_rowid, section_id, vector) child vectors + their parent map."""
    if not items:
        return
    import sqlite_vec
    with get_conn() as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO gst_vec(rowid, embedding) VALUES (?, ?)",
            [(vid, sqlite_vec.serialize_float32(vec)) for vid, _sid, vec in items],
        )
        conn.executemany(
            "INSERT OR REPLACE INTO gst_vec_map(vec_rowid, section_id) VALUES (?, ?)",
            [(vid, sid) for vid, sid, _vec in items],
        )


def get_by_reference(reference: str, limit: int = 3, as_of: str | None = None) -> list[dict]:
    """Find sections matching a reference label.

    Tries progressively looser matches:
    1. Exact title match: "Rule 138(9)"
    2. Base title match (strip sub-section): "Rule 138"
    3. Full-text body search: text contains "Rule 88D" (amended sub-rules)

    When as_of (ISO date) is given, only the version in force on that date is
    returned, so the lookup shows the law as it stood in the audit period
    (DESIGN.md §5). ISO dates compare correctly as strings.
    """
    import re as _re
    ref = reference.strip()
    # Chat chips carry an Act suffix for readability ("Section 16, CGST Act,
    # 2017") — strip it for lookup, titles store the bare provision.
    # "Article 279A, Constitution of India" → "Article 279A" (2026-07-05:
    # unstripped suffix made every Article popup return no passage).
    ref = _re.sub(r"(?i),\s*(cgst|igst|sgst|utgst|constitution).*$", "", ref).strip()

    # Judgment neutral citation ("[2025] 181 taxmann.com 389 (Karnataka)") →
    # resolve to the case by notification_ref (the trailing court is display-only),
    # preferring the headnote chunk. Avoids the BM25 number-match fallback that
    # mis-resolved a citation to Chapter V / Rule 69.
    if "taxmann.com" in ref.lower():
        cite = _re.sub(r"\s*\([^)]*\)\s*$", "", ref).strip()  # drop "(Karnataka)"
        with get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM gst_sections WHERE doc_type='judgment' AND notification_ref = ?"
                " ORDER BY (node_id LIKE '%hn') DESC, length(text) DESC LIMIT ?",
                (cite, limit)).fetchall()
            if not rows:
                rows = conn.execute(
                    "SELECT * FROM gst_sections WHERE doc_type='judgment'"
                    " AND notification_ref LIKE ? ORDER BY length(text) DESC LIMIT ?",
                    (f"%{cite}%", limit)).fetchall()
        if rows:
            return [dict(r) for r in rows]
        # Judgments live in the V2 corpus; the legacy table has none — this
        # early return blanked every case-law popup (2026-07-05 fix).
        try:
            import sqlite3 as _sq
            from pathlib import Path as _P
            v2_db = _P(__file__).resolve().parents[3] / "v2" / "data" / "app_v2.db"
            if v2_db.exists():
                c2 = _sq.connect(v2_db)
                c2.row_factory = _sq.Row
                # Tolerant match: stored citation formatting varies ("[2021]
                # 130 taxmann.com 193" vs "130 taxmann. com 193"), so match on
                # the volume/page number pair across ref, title AND text.
                nums = _re.search(r"(\d+)\s*taxmann\.?\s*com\s*(\d+)", cite, _re.I)
                pat = (f"%{nums.group(1)}%taxmann%{nums.group(2)}%"
                       if nums else f"%{cite}%")
                r2 = c2.execute(
                    "SELECT c.title, c.text, c.notification_ref, c.page_start,"
                    " c.node_id, s.filename AS src_file, s.label AS src_label"
                    " FROM chunks c LEFT JOIN sources s ON s.id = c.source_id"
                    " WHERE c.doc_type='judgment' AND c.excluded=0"
                    " AND (c.notification_ref LIKE ? OR c.title LIKE ?"
                    "      OR c.text LIKE ?)"
                    " ORDER BY (c.notification_ref LIKE ?) DESC,"
                    " (c.node_id LIKE '%hn') DESC,"
                    " length(c.text) DESC LIMIT ?",
                    (pat, pat, pat, pat, limit)).fetchall()
                c2.close()
                if r2:
                    return [{"text": (r["text"][:12000] + " … [truncated]"
                                      if len(r["text"]) > 12000 else r["text"]),
                             "reference": r["notification_ref"] or r["title"],
                             "source": r["src_label"] or r["src_file"] or "GST corpus (V2)",
                             "page": r["page_start"] or 0} for r in r2]
        except Exception as exc:
            print(f"[store] v2 judgment lookup failed: {exc}")
        return []

    # Derive base reference: strip sub-section suffix like (9), (2)(b), "of section X", etc.
    # "Rule 138(9)"      → "Rule 138"
    # "Section 16(2)(b)" → "Section 16"
    # "section 16 of CGST Act" → "Section 16"
    base = _re.sub(r"\([^)]*\).*$", "", ref).strip()      # strip "(9)" and anything after
    base = _re.sub(r"\s+of\s+.*", "", base, flags=_re.I)  # strip "of CGST Act" etc.

    # Effective-date filter shared by every match strategy.
    if as_of:
        date_sql = (" AND (effective_from IS NULL OR effective_from <= ?)"
                    " AND (effective_to IS NULL OR effective_to >= ?)")
        date_params = (as_of, as_of)
    else:
        date_sql, date_params = "", ()

    def _title_match(conn, term: str, lim: int):
        """Case-insensitive title match with word boundary after the term number.
        'Section 16' matches 'Section 16.' and 'Section 16 ...' but NOT 'Section 160'.
        """
        rows = conn.execute(
            "SELECT * FROM gst_sections"
            " WHERE (LOWER(title) = LOWER(?)"
            " OR LOWER(title) LIKE LOWER(?)"
            " OR LOWER(title) LIKE LOWER(?))"
            " AND (page_num IS NULL OR page_num > 15)" + date_sql +
            # Demote bare heading STUBS (e.g. the 74-char 'Rule 86A' row): a chunk
            # with almost no body must never win over a substantive one.
            " ORDER BY (length(text) < 150) ASC, length(title) ASC LIMIT ?",
            (term, f"{term} %", f"{term}.%", *date_params, lim),
        ).fetchall()
        return rows


    with get_conn() as conn:
        # 1. Exact title match with word boundary.
        rows = _title_match(conn, ref, limit)

        # 2. Base match (e.g. "Rule 138" from "Rule 138(9)").
        if not rows and base and base != ref:
            rows = _title_match(conn, base, limit)

        # 2b. AUTHORITY fallback — when the provision's own chunk is missing or a
        # bare heading stub (Rule 86A: operative text lives in the CBIC Guidelines
        # / Instructions, not the bare-law row), surface the substantive document
        # that operationalises it. Matches the provision token anywhere in the
        # title ("Guidelines … under Rule 86A") and prefers real body content.
        if not rows or all(len(r["text"] or "") < 150 for r in rows):
            term = base or ref
            cand = conn.execute(
                "SELECT * FROM gst_sections WHERE LOWER(title) LIKE LOWER(?)"
                " AND length(text) >= 200" + date_sql +
                " ORDER BY length(text) DESC LIMIT ?",
                (f"%{term}%", *date_params, limit + 4),
            ).fetchall()
            tok = _re.compile(rf"\b{_re.escape(term)}\b", _re.I)
            sub = [r for r in cand if tok.search(r["title"] or "")]
            if sub:
                rows = (sub + list(rows))[:limit]   # authority first, stub trails

        # 3. Full-text body search (amended sub-rules like Rule 88D inside Rule 88).
        # STATUTE LOOKUPS NEVER MATCH JUDGMENTS BY BODY TEXT (2026-07-05): a
        # case quoting some other statute's provision number must not become
        # the popup card for a CGST provision.
        if not rows:
            _stat_look = bool(_re.match(r"(?i)^(section|rule|schedule|article)\s+\d", ref))
            rows = conn.execute(
                "SELECT * FROM gst_sections WHERE text LIKE ?"
                + (" AND doc_type != 'judgment'" if _stat_look else "")
                + date_sql + " LIMIT ?",
                (f"%{ref}%", *date_params, limit),
            ).fetchall()

    # DEDUPE REFERENCE CARDS (UI fix, 2026-07-04): the same provision exists in
    # several source PDFs (bare-law book + standalone Act copies like
    # 'download (1).pdf'), producing identical cards in the reference modal.
    # Collapse by normalized provision title + text head, keeping the most
    # authoritative source (bare-law book first).
    def _src_rank(source: str) -> int:
        s = (source or "").lower()
        if s.startswith("gst-acts") or "bare-law" in s or "bare_law" in s:
            return 0
        return 1 if not s.startswith("download") else 2

    _stat_re = _re.compile(r"(?i)^(section|rule|schedule)\s+(\d+[a-z]?)\b")
    best: dict[tuple, dict] = {}
    order: list[tuple] = []
    for r in rows:
        rd = dict(r)
        m = _stat_re.match((rd["title"] or "").strip())
        if m:  # statutory card → ONE canonical card per provision name
            key = (m.group(1).lower(), m.group(2).lower())
        else:  # guidance/judgment cards → collapse only verbatim duplicates
            key = (" ".join((rd["title"] or "").lower().split()),
                   " ".join((rd["text"] or "")[:300].lower().split()))
        if key not in best:
            best[key] = rd
            order.append(key)
        elif _src_rank(rd["source"]) < _src_rank(best[key]["source"]):
            best[key] = rd
        elif m and rd["source"] == best[key]["source"] and (rd["text"] or "") \
                and rd["text"] not in (best[key]["text"] or ""):
            # CONTINUATION MERGE (2026-07-05): later sub-rules live in
            # "(cont. n)" chunks — dedupe was dropping them, so "Rule 36(4)"
            # popups showed only sub-rules (1)-(2). Append same-source
            # continuation text so every sub-provision anchor can resolve.
            if len(best[key]["text"] or "") < 20000:
                best[key]["text"] = (best[key]["text"] or "") + "\n" + rd["text"]
    def _page(r) -> int:
        try:
            return int(r["page_num"] or 0)
        except Exception:
            return 0

    # Fallback to V2 database (app_v2.db) when the legacy table has nothing —
    # OR only heading stubs (Rule 86A) — OR the requested SUB-provision's text
    # is absent from every kept card (legacy Rule 36 chunk ends at (2), so a
    # Rule 36(4) popup must switch to the full V2 provision, 2026-07-05).
    _sub_m = _re.search(r"\((\d+[a-z]?)\)", ref)

    def _sub_present() -> bool:
        if not _sub_m or not order:
            return True
        pat = _re.compile(rf"(?:^|\n)\s*(?:\d+\s*\[)?\s*\({_sub_m.group(1)}\)")
        return any(pat.search(best[k]["text"] or "") for k in order)

    if not rows or all(len(r["text"] or "") < 200 for r in rows) or not _sub_present():
        try:
            import sqlite3
            from pathlib import Path
            v2_db = Path(__file__).resolve().parents[3] / "v2" / "data" / "app_v2.db"
            if v2_db.exists():
                conn2 = sqlite3.connect(v2_db)
                conn2.row_factory = sqlite3.Row
                term = base or ref
                # SCHEMA FIX (2026-07-05): v2 chunks has title/notification_ref,
                # NOT reference/source — the old query raised OperationalError,
                # silently caught, so every v2-only popup showed "No stored
                # passage found". Exact title match ranks first.
                v2_rows = conn2.execute(
                    "SELECT c.title, c.text, c.notification_ref, c.page_start,"
                    " c.doc_type, s.filename AS src_file, s.label AS src_label"
                    " FROM chunks c"
                    " LEFT JOIN sources s ON s.id = c.source_id"
                    " WHERE c.excluded=0 AND (LOWER(c.title) = LOWER(?)"
                    " OR LOWER(c.title) LIKE LOWER(?)"
                    " OR LOWER(c.notification_ref) LIKE LOWER(?)"
                    " OR c.text LIKE ?)"
                    " ORDER BY (LOWER(c.title) = LOWER(?)) DESC,"
                    " c.id ASC LIMIT ?",
                    (term, f"%{term}%", f"%{term}%", f"%{term}%", term, limit + 4)
                ).fetchall()
                conn2.close()
                # STITCH SPLIT PROVISIONS (2026-07-05): V2 stores Rule 36 as
                # 3 chunks; dedupe elsewhere collapsed them to the FIRST, so
                # sub-rule (4) vanished. Merge same-title rows in document
                # order (c.id) into one passage.
                if v2_rows:
                    _stitched: dict[str, dict] = {}
                    _vorder: list[str] = []
                    for r in v2_rows:
                        k = " ".join((r["title"] or "").lower().split())
                        if k not in _stitched:
                            _stitched[k] = dict(r)
                            _vorder.append(k)
                        else:
                            kept = _stitched[k]
                            if (r["text"] and r["text"] not in kept["text"]
                                    and len(kept["text"]) < 20000):
                                kept["text"] = kept["text"] + "\n" + r["text"]
                    v2_rows = [_stitched[k] for k in _vorder][:limit]
                if v2_rows:
                    # STRICT FILTER FOR V2 TOO (2026-07-05): this branch returns
                    # early, so the legacy companion filter never ran — giant
                    # amendment notifications (Ntf 10/2017, 177K chars) matched
                    # via text LIKE because they CONTAIN the inserted rule's
                    # text. When the provision's own titled row matched, drop
                    # text-only hits; also cap card size for the popup.
                    _tokv2 = _re.compile(rf"\b{_re.escape(term)}\b", _re.I)
                    _titled = [r for r in v2_rows if _tokv2.search(r["title"] or "")]
                    if _titled:
                        v2_rows = _titled
                    elif _re.match(r"(?i)^(section|rule|schedule|article)\s+\d", term):
                        # NONEXISTENT-PROVISION GUARD (2026-07-05): a statute
                        # lookup with NO titled card anywhere must never fall
                        # back to loose text matches on judgments ('Section
                        # 9B' popup showed the NMDC royalty AAR labeled 'Exact
                        # match'). Keep only statute-lane docs whose text
                        # contains the exact token (real embedded provisions
                        # like Rule 88D); otherwise report not found.
                        v2_rows = [r for r in v2_rows
                                   if (r.get("doc_type") if isinstance(r, dict)
                                       else r["doc_type"]) != "judgment"
                                   and _tokv2.search(r["text"] or "")]
                        if not v2_rows:
                            return []
                    def _cap(t: str) -> str:
                        return t if len(t) <= 12000 else t[:12000] + " … [truncated]"

                    def _disp(r) -> str:
                        # CONSOLIDATED PAGES (2026-07-06): taxmann stores a
                        # base notification WITH all its amendments in one
                        # page labeled by the base number — flag that so the
                        # header doesn't undersell the card's timeline.
                        rf = r["title"] or r["notification_ref"] or ""
                        if _re.match(r"(?i)\s*notification", rf) and len(
                                _re.findall(r"(?i)NOTIFICATION NO\.", r["text"] or "")) >= 2:
                            rf += " (as amended)"
                        return rf
                    return [{"text": _cap(r["text"]),
                             "reference": _disp(r),
                             "source": r["src_label"] or r["src_file"] or "GST corpus (V2)",
                             "page": r["page_start"] or 0}
                            for r in v2_rows]
        except Exception as exc:
            print(f"[store] v2 reference lookup failed: {exc}")

    return [{"text": best[k]["text"], "reference": best[k]["title"],
             "source": best[k]["source"], "page": _page(best[k])} for k in order]

