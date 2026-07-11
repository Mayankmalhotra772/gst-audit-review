"""Child-level enrichment for statute sub-provisions (2026-07-11).

WHY: children inherit their parent's summary/keywords, but a sub-provision's
own vocabulary is what paraphrased queries hit — S.75(4) is about 'opportunity
of personal hearing', words the parent-level enrichment of Section 75 barely
carries. This pass gives every statute CHILD its own keywords/questions/
aliases (parent summary kept for context), then those children are re-embedded
surgically (same Qdrant point ids → upsert overwrites).

Usage (on the box):
  python3 scripts/enrich_children.py run            # ~4k LLM calls, resumable
  python3 scripts/enrich_children.py export         # → data/embed_texts_children.jsonl
  # GPU: python3 scripts/gpu_embed.py data/embed_texts_children.jsonl data/embed_vectors_children.jsonl
  python3 scripts/enrich_children.py import         # upsert into gst_chunks_v3
  python3 scripts/run_eval_v3.py --golden ../eval/golden_v2.json
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gstrag3.config import settings            # noqa: E402
from gstrag3.db import get_conn, now           # noqa: E402
from gstrag3.enrich import _client, _parse_json, validate  # noqa: E402

TAG = "#child_v1"

SCHEMA = {"type": "object", "properties": {
    "keywords": {"type": "array", "items": {"type": "string"}, "maxItems": 8},
    "questions": {"type": "array", "items": {"type": "string"}, "maxItems": 2},
    "aliases": {"type": "array", "items": {"type": "string"}, "maxItems": 4}},
    "required": ["keywords", "questions", "aliases"]}

_SYS = ("You index ONE sub-provision (a sub-section, clause, proviso or "
        "explanation) of Indian GST law for retrieval. Return JSON. "
        "keywords: up to 8 search terms in tax officers' operational "
        "vocabulary describing THIS sub-provision specifically (e.g. "
        "'personal hearing', 'adjournment', '180 days reversal'). "
        "questions: the 2 most likely plain-language officer questions THIS "
        "sub-provision answers. aliases: up to 4 colloquial names, if any. "
        "STRICT: never mention a section/rule/notification number not "
        "literally present in the TEXT or PATH. Output JSON directly.")


def _one(client, row):
    src = f"PATH: {row['path']}\nLABEL: {row['title']}\nTEXT:\n{row['text'][:2500]}"
    try:
        r = client.chat.completions.create(
            model=settings.llm_model, temperature=0.2, max_tokens=500,
            extra_body={"guided_json": SCHEMA,
                        "chat_template_kwargs": {"enable_thinking": False}},
            messages=[{"role": "system", "content": _SYS},
                      {"role": "user", "content": src}])
        gen = _parse_json(r.choices[0].message.content)
        gen["summary"] = ""            # satisfy validate()'s field access
        gen["resolved_refs"] = ""
        if not validate(gen, src, row["id"]):
            return row["id"], None
        return row["id"], gen
    except Exception as exc:
        print(f"[child] {row['id']}: {exc}")
        return row["id"], None


def run():
    client = _client()
    stats = {"done": 0, "rejected": 0}
    while True:
        with get_conn() as conn:
            rows = [dict(r) for r in conn.execute(
                "SELECT id, title, path, text FROM chunks"
                " WHERE role='child' AND excluded=0"
                " AND doc_type IN ('act','rule','schedule')"
                " AND (enriched_at IS NULL OR enriched_at LIKE '%#inherit%')"
                " ORDER BY id LIMIT 200")]
        if not rows:
            break
        with ThreadPoolExecutor(settings.enrich_concurrency) as ex:
            futs = [ex.submit(_one, client, r) for r in rows]
            results = [f.result() for f in as_completed(futs)]
        with get_conn() as conn:
            for cid, gen in results:
                if gen is None:
                    conn.execute("UPDATE chunks SET enriched_at=? WHERE id=?",
                                 (now() + TAG + "#rejected", cid))
                    stats["rejected"] += 1
                    continue
                # child gets its OWN keywords/questions/aliases; inherited
                # parent summary stays (context for the CE/embed).
                conn.execute(
                    "UPDATE chunks SET keywords=?, questions=?, aliases=?,"
                    " enriched_at=? WHERE id=?",
                    (", ".join(map(str, gen.get("keywords") or []))[:300],
                     "\n".join(map(str, gen.get("questions") or []))[:400],
                     ", ".join(map(str, gen.get("aliases") or []))[:200],
                     now() + TAG, cid))
                stats["done"] += 1
        print(f"[child] {stats}", flush=True)
    print(stats)


def export():
    from gstrag3.db import fts_delete_rows, fts_add_rows
    from gstrag3.embed import RECIPE_VERSION, doc_embed_text
    out = settings.data_path / "embed_texts_children.jsonl"
    n = 0
    with get_conn() as conn, open(out, "w", encoding="utf-8") as f:
        rows = conn.execute(
            "SELECT * FROM chunks WHERE role='child' AND enriched_at LIKE ?"
            " AND enriched_at NOT LIKE '%#rejected%'", (f"%{TAG}%",)).fetchall()
        for r in rows:
            # refresh FTS row (keywords/questions/aliases changed)
            fts_delete_rows(conn, [r])
        fts_add_rows(conn, [r["id"] for r in rows])
        for r in rows:
            meta = {k: r[k] for k in ("act", "tax_family", "instrument_type",
                                      "year", "role") if r[k]}
            f.write(json.dumps({"id": r["id"], "chunk_id": r["id"],
                                "doc_type": r["doc_type"], "meta": meta,
                                "text": doc_embed_text(dict(r)),
                                "recipe": RECIPE_VERSION + "_childq"}) + "\n")
            n += 1
    print(f"[child] exported {n} refreshed children → {out} (FTS refreshed)")


def do_import():
    from gstrag3.embed import import_vectors
    import_vectors(settings.data_path / "embed_vectors_children.jsonl")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    {"run": run, "export": export, "import": do_import}[cmd]()
