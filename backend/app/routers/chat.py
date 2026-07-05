"""GST Chatbot API (2026-07-05) — independent of the AI Remarks module.

POST /api/chat/stream returns Server-Sent Events:
    {"type":"meta", "chat_id":N, "rag":bool}
    {"type":"delta","text":"..."}          (repeated)
    {"type":"refs","references":[...],"rag":bool,"note":str|null}
    {"type":"done"}                        / {"type":"error","detail":...}

RAG gate: the question is embedded once and checked against Qdrant's top
similarity — above CHAT_RAG_MIN_SIM the reply is grounded in retrieve()
context and cites ONLY retrieved labels; below it the model answers from
general knowledge and the UI shows a no-match note instead of citations.
Reuses: v2 retriever, remarks._clean_ref, the configured vLLM generator.
"""
from __future__ import annotations

import json
import os
import re

from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel

from ..providers.registry import get_generator
from ..services import chat_store
from ..services.remarks import (Hit, _clean_ref, _is_citation_label,
                                _prose_refs, _ref_keys, retrieve)

router = APIRouter(prefix="/api/chat", tags=["chat"])

_RAG_MIN_SIM = float(os.environ.get("CHAT_RAG_MIN_SIM", "0.42"))
_HISTORY_TURNS = 12
_NO_MATCH_NOTE = (
    "No relevant match was found in the GST knowledge base. This response has "
    "been generated using the model's general knowledge and therefore does "
    "not include GST document citations.")

_SYSTEM_GENERAL = (
    "You are a helpful, professional AI assistant for a GST (Goods and "
    "Services Tax, India) portal. Answer clearly and concisely in Markdown. "
    "You may answer general questions on any topic. For this question no "
    "GST knowledge-base context was retrieved, so do NOT cite specific GST "
    "sections, rules, notifications or circulars from memory — if the user "
    "needs exact provisions, say the knowledge base found no match and "
    "recommend verifying against the bare Act.")

_SYSTEM_RAG = (
    "You are a GST (Goods and Services Tax, India) expert assistant. "
    "STRUCTURE: start with a direct 1-2 sentence answer/definition to the "
    "user's question, THEN give details and examples in clear Markdown. "
    "GROUNDING: every specific document citation (section/rule/circular/"
    "notification/judgment number) must come from the GST LAW CONTEXT below. "
    "You SHOULD supplement the context with well-established GST principles "
    "from your own knowledge to make the answer complete (e.g. the standard "
    "illustrative list of items under a provision), but NEVER invent or "
    "guess a document number that is not in the context — when relying on "
    "general knowledge, refer to 'the CGST Act' generically instead of "
    "fabricating a citation. Cite provisions at the most specific level "
    "(e.g. Section 17(5)(a), not just Section 17). If the context is "
    "insufficient for part of the answer, still answer helpfully and note "
    "what the user should verify.\n\nGST LAW CONTEXT:\n{context}")


class StreamBody(BaseModel):
    message: str
    chat_id: int | None = None
    thinking: bool = False
    regenerate: bool = False


class RenameBody(BaseModel):
    title: str


# ------------------------------------------------------------ RAG gate

def _top_similarity(query: str) -> float | None:
    """Raw dense similarity of the best statute hit (v2 Qdrant). None = unknown."""
    try:
        import sys
        from pathlib import Path
        v2 = str(Path(__file__).resolve().parents[3] / "v2")
        if v2 not in sys.path:
            sys.path.insert(0, v2)
        from gstrag.embed import embed_query
        from gstrag.index.qdrant_index import QdrantIndex
        res = QdrantIndex().search(embed_query(query), 3, judgments=False)
        return max((s for _cid, s in res), default=None)
    except Exception as exc:
        print(f"[chat] similarity gate unavailable ({exc})")
        return None


def _gate_and_retrieve(query: str) -> tuple[bool, list[Hit]]:
    try:
        hits = retrieve(query, top_k=5)
    except Exception as exc:
        print(f"[chat] retrieve failed: {exc}")
        return False, []
    if not hits:
        return False, []
    sim = _top_similarity(query)
    if sim is not None and sim < _RAG_MIN_SIM:
        return False, []
    return True, hits


def _context_block(hits: list[Hit]) -> str:
    parts = []
    for i, h in enumerate(hits, 1):
        text = h.text if len(h.text) <= 6000 else h.text[:6000] + " …"
        parts.append(f"[{i}] ({_clean_ref(h.reference)}) {text}")
    return "\n\n".join(parts)


def _reference_labels(hits: list[Hit]) -> list[str]:
    seen, out = set(), []
    for h in hits:
        lab = _clean_ref(h.reference)
        if lab and lab.lower() not in seen and _is_citation_label(lab):
            seen.add(lab.lower())
            out.append(lab)
    return out


def _used_refs(answer: str, hits: list[Hit]) -> list[str]:
    """References the ANSWER actually relies on (2026-07-05 eval fix): raw
    retrieved labels included semantically-near noise (Notification 1/2017 on
    a blocked-credit question). Keep (a) statutory refs the prose names, at
    prose precision ('Section 17(5)', not 'Section 17'), grounded in retrieved
    labels; (b) guidance/judgments whose number the prose cites; fallback (c)
    the top retrieved statute label."""
    labels = _reference_labels(hits)
    ans = (answer or "").lower()
    out: list[str] = []
    seen: set[str] = set()

    def add(lab: str) -> None:
        if lab and lab.lower() not in seen:
            seen.add(lab.lower())
            out.append(lab)

    allowed: set[str] = set()
    for lb in labels:
        allowed |= _ref_keys(lb)
    for pr in _prose_refs(answer):                 # statute, prose precision
        if _ref_keys(pr) <= allowed:
            add(pr)
    for lb in labels:                              # guidance / judgments cited
        low = lb.lower()
        if low in seen:
            continue
        m = re.search(r"(\d+[\d/.\-]*\d)", lb)
        core = (m.group(1).lower() if m else "")
        is_guid = any(k in low for k in ("circular", "notification", "instruction"))
        is_case = "taxmann.com" in low
        if (is_guid and core and core in ans) or (
                is_case and re.sub(r"\s*\([^)]*\)\s*$", "", lb).strip().lower() in ans):
            add(lb)
    if not out:                                    # prose named nothing usable
        for lb in labels:
            if re.match(r"(?i)^(section|rule|schedule)\s", lb):
                add(lb)
                if len(out) >= 2:
                    break
        if not out and labels:
            add(labels[0])
    return out[:8]


# ------------------------------------------------------------ endpoints

@router.get("/list")
def chats(q: str = ""):
    return {"chats": chat_store.list_chats(q)}


@router.post("/new")
def new_chat():
    return chat_store.create_chat()


@router.patch("/{chat_id}")
def rename(chat_id: int, body: RenameBody):
    chat_store.rename_chat(chat_id, body.title)
    return {"ok": True}


@router.delete("/{chat_id}")
def remove(chat_id: int):
    chat_store.delete_chat(chat_id)
    return {"ok": True}


@router.get("/{chat_id}/messages")
def messages(chat_id: int):
    return {"messages": chat_store.get_messages(chat_id)}


@router.get("/{chat_id}/export")
def export(chat_id: int):
    fname, md = chat_store.export_markdown(chat_id)
    return PlainTextResponse(md, media_type="text/markdown", headers={
        "Content-Disposition": f'attachment; filename="{fname}"'})


def _sse(obj: dict) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


@router.post("/stream")
def stream(body: StreamBody):
    msg = (body.message or "").strip()
    if not msg:
        raise HTTPException(422, "empty message")
    gen = get_generator()
    if not gen.configured:
        raise HTTPException(503, "generator not configured")

    chat_id = body.chat_id
    if chat_id is None:
        title = re.sub(r"\s+", " ", msg)[:48]
        chat_id = chat_store.create_chat(title)["id"]
    if body.regenerate:
        chat_store.delete_last_assistant(chat_id)
    else:
        chat_store.add_message(chat_id, "user", msg, thinking=body.thinking)

    history = chat_store.get_messages(chat_id)[-(_HISTORY_TURNS + 1):]
    rag, hits = _gate_and_retrieve(msg)
    system = (_SYSTEM_RAG.format(context=_context_block(hits)) if rag
              else _SYSTEM_GENERAL)

    oai_msgs = [{"role": "system", "content": system}]
    for m in history:
        if m["role"] in ("user", "assistant") and m["content"]:
            oai_msgs.append({"role": m["role"], "content": m["content"]})

    def event_gen():
        yield _sse({"type": "meta", "chat_id": chat_id, "rag": rag})
        acc: list[str] = []
        try:
            resp = gen._get_client().chat.completions.create(
                model=gen.model,
                messages=oai_msgs,
                temperature=0.4,
                max_tokens=8192 if body.thinking else 3072,
                stream=True,
                extra_body={"chat_template_kwargs":
                            {"enable_thinking": bool(body.thinking)}},
            )
            for chunk in resp:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                # Reasoning stays server-side: forward ONLY answer content.
                text = getattr(delta, "content", None)
                if text:
                    acc.append(text)
                    yield _sse({"type": "delta", "text": text})
            final_refs = _used_refs("".join(acc), hits) if rag else []
            yield _sse({"type": "refs", "references": final_refs, "rag": rag,
                        "note": None if rag else _NO_MATCH_NOTE})
            yield _sse({"type": "done"})
        except GeneratorExit:            # client pressed Stop / disconnected
            raise
        except Exception as exc:
            yield _sse({"type": "error", "detail": str(exc)})
        finally:
            answer = "".join(acc).strip()
            if answer:
                chat_store.add_message(
                    chat_id, "assistant", answer,
                    refs=_used_refs(answer, hits) if rag else [],
                    rag_used=rag, thinking=body.thinking)

    return StreamingResponse(event_gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})
