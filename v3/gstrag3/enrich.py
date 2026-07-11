"""S6 — LLM enrichment against the H100 endpoint (plan.md S6).
Idempotent + resumable (WHERE enriched_at IS NULL). Anti-invention enforced
in code. Run:  python -m gstrag3.enrich [--limit N] [--pilot]
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from .citations import extract_refs
from .config import settings
from .db import get_conn, now

SCHEMA = {"type": "object", "properties": {
    "summary": {"type": "string", "maxLength": 1200},
    "keywords": {"type": "array", "items": {"type": "string"}, "maxItems": 12},
    "questions": {"type": "array", "items": {"type": "string"}, "maxItems": 2},
    "resolved_refs": {"type": "string", "maxLength": 600},
    "aliases": {"type": "array", "items": {"type": "string"}, "maxItems": 6}},
    "required": ["summary", "keywords", "questions", "resolved_refs", "aliases"]}

_SYS = ("You index ONE unit of Indian GST material for retrieval. Return JSON. "
        "summary: 3-5 sentences in tax officers' operational vocabulary, exact "
        "thresholds/percentages/FORM numbers as written. keywords: up to 12 "
        "search terms. questions: 2 likely officer questions. resolved_refs: "
        "1-2 sentences stating exactly which provision/document this is (use "
        "PATH) and resolving internal references ('the said sub-section', "
        "'this Act') to explicit citations. aliases: colloquial names. "
        "STRICT: never mention a section/rule/notification/case number not "
        "literally present in the TEXT or PATH. "
        "CRITICAL: Keep your internal thinking process extremely short (under 50 words). Output the JSON directly as fast as possible.")


def _client():
    import openai
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    return openai.OpenAI(base_url=settings.llm_base_url,
                         api_key=settings.llm_api_key,
                         default_headers=headers)


def _norm_key(key: str) -> str:
    """Normalize a citation key to its dangerous core: the NUMBER.
    Formatting variance (leading zeros, notification suffixes, act-prefix
    guesses on state GST acts) caused ~12% false rejects; a hallucinated
    number is the real risk, and that still fails this check.
      CGST:S:17 → S:17 · NTF:09/2023-CT → NTF:9/2023 · CIR:057/... → CIR:57/..."""
    parts = key.split(":")
    if len(parts) == 3 and parts[1] in ("S", "R"):
        return f"{parts[1]}:{parts[2].lstrip('0') or '0'}"
    if parts[0] in ("NTF", "CIR", "INS"):
        num = parts[1].split("-")[0]
        num = "/".join(p.lstrip("0") or "0" for p in num.split("/"))
        return f"{parts[0]}:{num}"
    return key


def validate(gen: dict, source: str, chunk_id: int | None = None) -> bool:
    blob = " ".join([str(gen.get("summary") or ""),
                     " ".join(map(str, gen.get("keywords") or [])),
                     " ".join(map(str, gen.get("questions") or [])),
                     str(gen.get("resolved_refs") or ""),
                     " ".join(map(str, gen.get("aliases") or []))])
    gk = {_norm_key(k) for _t, k, _s in extract_refs(blob)}
    if not gk:
        return True
    sk = {_norm_key(k) for _t, k, _s in extract_refs(source)}
    bad = gk - sk
    if bad:
        print(f"[enrich] {chunk_id}: REJECT invented refs: {sorted(bad)[:6]}")
    return not bad


def _parse_json(content: str | None) -> dict:
    """Fence-tolerant: model may wrap JSON in ```json fences / leading text."""
    if not content:
        raise ValueError("empty content (thinking consumed the token budget?)")
    s = content.strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[1] if "\n" in s else s
        s = s.rsplit("```", 1)[0]
    a, b = s.find("{"), s.rfind("}")
    if a < 0 or b <= a:
        raise ValueError("no JSON object in content")
    return json.loads(s[a:b + 1])


def _one(client, row) -> tuple[int, dict | None]:
    src = f"PATH: {row['path']}\nLABEL: {row['title']}\nTEXT:\n{row['text'][:3500]}"
    try:
        r = client.chat.completions.create(
            model=settings.llm_model, temperature=0.2, max_tokens=1200,
            extra_body={"guided_json": SCHEMA,
                        # thinking OFF for enrichment: structured extraction
                        # needs no reasoning; thinking loops ate the budget
                        # (content=None failures) and broke guided_json.
                        "chat_template_kwargs": {"enable_thinking": False}},
            messages=[{"role": "system", "content": _SYS},
                      {"role": "user", "content": src}])
        gen = _parse_json(r.choices[0].message.content)
        if not validate(gen, src, row["id"]):
            return row["id"], None            # rejected → stays un-enriched
        return row["id"], gen
    except Exception as exc:
        print(f"[enrich] {row['id']}: {exc}")
        try:
            if 'r' in locals() and r.choices:
                print(f"[enrich] {row['id']} raw response: {r.choices[0].message}")
        except Exception:
            pass
        return row["id"], None


def run(limit: int | None = None) -> dict:
    client = _client()
    stats = {"done": 0, "rejected": 0}
    while True:
        with get_conn() as conn:
            rows = [dict(r) for r in conn.execute(
                "SELECT id, title, path, text FROM chunks"
                " WHERE enriched_at IS NULL AND excluded=0 AND role='parent'"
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
                                 (now() + "#rejected", cid))
                    stats["rejected"] += 1
                    continue
                conn.execute(
                    "UPDATE chunks SET summary=?, keywords=?, questions=?,"
                    " resolved_refs=?, aliases=?, enriched_at=? WHERE id=?",
                    (str(gen.get("summary") or "")[:1500],
                     ", ".join(map(str, gen.get("keywords") or []))[:400],
                     "\n".join(map(str, gen.get("questions") or []))[:400],
                     str(gen.get("resolved_refs") or "")[:800],
                     ", ".join(map(str, gen.get("aliases") or []))[:300],
                     now(), cid))
                # propagate parent enrichment to children (plan S6: children
                # inherit; child resolved_refs comes from path prefix already)
                conn.execute(
                    "UPDATE chunks SET summary=(SELECT summary FROM chunks p"
                    " WHERE p.id=?), keywords=(SELECT keywords FROM chunks p"
                    " WHERE p.id=?), enriched_at=? "
                    " WHERE parent_chunk_id=? AND enriched_at IS NULL",
                    (cid, cid, now() + "#inherit", cid))
                stats["done"] += 1
        print(f"[enrich] {stats}", flush=True)
        if limit and stats["done"] >= limit:
            break
    return stats


if __name__ == "__main__":
    lim = None
    if "--pilot" in sys.argv:
        lim = 100
    elif "--limit" in sys.argv:
        lim = int(sys.argv[sys.argv.index("--limit") + 1])
    print(run(lim))
