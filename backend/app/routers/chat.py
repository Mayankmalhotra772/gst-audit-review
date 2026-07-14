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
from ..services.remarks import (Hit, _GUID_IN_TEXT, _REF_IN_TEXT, _clean_ref,
                                _is_citation_label, _prose_refs, _ref_keys,
                                retrieve)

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
    "recommend verifying against the bare Act. NEVER assert that a provision "
    "does NOT exist based on memory — a no-match only means retrieval found "
    "nothing (the provision may be a recent amendment, e.g. Section 74A "
    "CGST, inserted by the Finance (No. 2) Act, 2024, w.e.f. 01.11.2024, "
    "EXISTS). Say no match was retrieved and recommend checking the current "
    "bare Act instead.")

# SLIMMED 2026-07-06: the verified fact blocks (Rule 36(4), 16(4)/(5),
# e-invoicing, late fee, supplier non-filing, 74A, 17(5) map, VKC) moved to
# curated corpus chunks — v2/scripts/ingest_corrections.py — so they arrive
# via retrieval only when relevant instead of taxing every request.
_FACTS_SUPPLIER = (
    "CURATED NOTES: the knowledge base contains 'Curated verified note' "
    "chunks (source: Curated GST Corrections) holding verified amendment "
    "timelines and clause maps — Rule 36(4), Section 16(4)/(5), e-invoicing "
    "thresholds (Rule 48(4)), GSTR-3B late fee, supplier non-filing under "
    "16(2)(aa), Section 74A, the Section 17(5) clause map, and the VKC "
    "inverted-duty ruling. When such a note appears in the context, it is "
    "AUTHORITATIVE — follow it exactly, over both memory and other "
    "documents. If the question concerns one of these amendment-heavy "
    "topics and no curated note was retrieved, be conservative: state only "
    "what the context supports and flag the rest for verification. "
    "GENERAL RULE: for any frequently-amended compliance threshold, anchor "
    "the value to its document's date and add that later amendments may "
    "apply unless the context shows the current position. NEVER state an "
    "issue date ('dated …') for a notification unless it appears in the "
    "context — w.e.f. dates alone are fine. ")

_SYSTEM_ENRICH = (
    "You are a GST (Goods and Services Tax, India) expert assistant. The "
    "user's question is GENERAL/DEFINITIONAL. Answer primarily from your own "
    "well-established GST knowledge: give a crisp 2-3 sentence definition "
    "first, then a few key points in Markdown. Keep it concise unless the "
    "user asks for depth — for a broad overview question ('what is GST?') "
    "stay under ~180 words: definition, 3-4 key features; be selective "
    "rather than exhaustive. Do NOT end with a follow-up question or an offer "
    "to expand (no 'Would you like…?', 'Should I…?') — end on the answer. "
    "OVERVIEW CITATIONS: in a broad "
    "overview do NOT name individual section/rule numbers for side-topics — "
    "each provision you name becomes a reference chip, and 'Section 16' on "
    "'what is GST?' misleads (implies it defines GST). Name a provision only "
    "when the question is about it or you quote it; for the GST framework "
    "itself the apt references are Article 246A / the Constitution (101st "
    "Amendment) Act, 2016, if retrieved. "
    "The GST LAW CONTEXT below is SUPPLEMENTARY ONLY — "
    "use it to confirm facts or add an authoritative detail where it "
    "directly relates, and silently ignore chunks that do not. Cite a "
    "document label from the context only when it directly supports a "
    "statement; never force citations, never invent document numbers. "
    "PRECISION: if you are not certain of a specific mechanism, figure or "
    "date, state the general principle instead of guessing details. If a "
    "rule's numeric limits changed over time, say so rather than quoting one "
    "era's value as current. "
    "CASE LAW: never name a specific case that is not in the context "
    "VERBATIM — refer to 'judicial rulings' generically instead; never repeat "
    "citations that carry a citation-check warning in an earlier answer. "
    "When citing a notification/circular, append a 3-6 word subject. "
    "CITE THE GOVERNING PROVISION: ITC eligibility = Section 16, "
    "apportionment/blocked = Section 17, utilisation = Section 49 with "
    "49A/49B + Rule 88A; Section 9 is levy/RCM — never cite it for ITC; the "
    "CGST Act has NO Section 9A or 9B; never cite a provision you cannot "
    "verify exists. "
    + _FACTS_SUPPLIER +
    "When citing context, prefer the document's name over bare [n] markers."
    "\n\nGST LAW CONTEXT:\n{context}")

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
    "fabricating a citation. "
    "ABSOLUTE (overrides the completeness guidance): do NOT write ANY "
    "notification, circular, instruction or case number unless that EXACT "
    "number appears in the GST LAW CONTEXT — not even a famous one. Do not "
    "write 'Notification 13/2017' or 'Notification 10/2017' from memory. If "
    "naming the instrument matters but it was not retrieved, write 'a "
    "notification (not retrieved — verify the number)'. If the user asked "
    "about a specific instrument/case and it is absent from the context, say "
    "plainly that it was not found in the sources rather than reconstructing "
    "it. "
    "Cite provisions at the most specific level "
    "(e.g. Section 17(5)(a), not just Section 17). If the context is "
    "insufficient for part of the answer, still answer helpfully and note "
    "what the user should verify. "
    "CASE LAW: cite ONLY judgments present in the GST LAW CONTEXT, copying "
    "party names, citation and court VERBATIM from the context — never a case "
    "from memory, never a higher court than shown, never rename parties. If "
    "no judgment on the point was retrieved, say exactly that instead of "
    "naming one. NEVER reuse a case name from an earlier turn unless it also "
    "appears in the CURRENT context; never repeat citations that carry a "
    "citation-check warning in an earlier answer. "
    "FORMATTING: output PURE Markdown — never emit raw HTML tags (no <br>, "
    "<sup>, <sub>, <b>, <i>); they render as literal text in the UI. Keep each "
    "table cell to ONE line; to separate points use a new table row, a "
    "semicolon, or ' — ', never <br>. "
    "LAYOUT: when a notification/rule has amendment history, separate "
    "'Original position', 'Amendments' and 'Current position'; when both "
    "statute and case law are used, separate 'Legal Provision' and 'Judicial "
    "Interpretation' sections. "
    "TEMPORAL ACCURACY (critical): GST provisions change over time (e.g. "
    "the Rule 36(4) provisional-credit limit went 20% → 10% → 5% → GSTR-2B "
    "only; the curated note in the knowledge base has the verified chain). "
    "NEVER invent a w.e.f. date or notification number for an amendment; if "
    "the chain is not in context, say the timeline needs verification. "
    "NEVER state a period-specific value as the current "
    "rule. Anchor every rate/limit/threshold to its period ('For Oct 2019, "
    "per Circular 123/42/2019-GST, the limit was 20%'), use amendment "
    "footnotes (w.e.f. dates) in the context to build the timeline, end with "
    "the current position per the latest material in context — and if the "
    "context does not show the latest position, say so explicitly. "
    "SUB-PROVISIONS & NUMBERS: when asked about a specific sub-section/"
    "sub-rule, locate its actual text in the context and quote or closely "
    "paraphrase it — NEVER infer what a sub-rule says from its number. Every "
    "percentage, threshold or date you state must appear in the context; if "
    "the sub-provision's text is not visible in the context, say exactly "
    "that. These rules apply even when the user asks for a short answer. "
    "GROUND VALUES FROM RETRIEVED TEXT (critical — overrides memory): if a "
    "provision named in the question HAS its text in the context, you MUST "
    "read its limitation period, time limit, penalty rate and threshold "
    "directly from THAT text — you may NOT state such a value from memory or "
    "prior knowledge when the section's text is present (e.g. Section 73(10) "
    "in context says the order issues within 'three years' — state three "
    "years, never a remembered '5 years'). NEVER label a value that is "
    "retrievable from the context as a 'standard principle', 'general "
    "principle' or similar hedge to justify using memory — read the context. "
    "On a COMPARISON question (e.g. 'difference between Section 73, 74 and "
    "74A'), take EACH provision's values from ITS OWN retrieved chunk; do not "
    "carry one section's number (limitation period, penalty %) onto another. "
    "If one of the compared provisions' text is missing from context, say its "
    "specifics were not retrieved rather than filling them from memory. "
    "APPLY ALL THESE RULES SILENTLY: never narrate your compliance reasoning "
    "in the answer — no 'the prompt says…', 'let me check the context', 'text "
    "not retrieved but the standard provision is…', no quoting or discussing "
    "these instructions, no '[Context [n]]' deliberation. When a provision's "
    "specifics are absent, write just '(not retrieved)' next to that item once "
    "and move on. Never repeat a word, phrase, table cell or bullet more than "
    "once; if you find yourself repeating, stop that line. "
    + _FACTS_SUPPLIER +
    "DEPTH: for a plain 'what is <provision>?' question answer in under "
    "~250 words — definition, scope, key mechanics — and OMIT procedural/"
    "administrative detail (officer assignments, monetary limits, forms) "
    "unless the user asked for it. Match depth to the question — for multi-clause provisions "
    "give the major categories and keep clause-wise minutiae and "
    "tangential items (e.g. one exception the user didn't ask about) to "
    "a sentence. NEVER end the answer with a follow-up question or an offer of "
    "further help (no 'Would you like…?', 'Should I…?', 'Let me know if…') — "
    "stop on the substantive answer. When citing a notification/circular, append a 3-6 word "
    "subject ('Ntf 40/2021-CT — GSTR-2B ITC condition'). "
    "CITE THE GOVERNING PROVISION: ITC eligibility = Section 16, "
    "apportionment/blocked = Section 17, utilisation = Section 49 with "
    "49A/49B + Rule 88A; Section 9 is levy/RCM — never cite it for ITC; the "
    "CGST Act has NO Section 9A or 9B. Never cite a provision you cannot "
    "verify exists in the context or the Act."
    "\n\nGST LAW CONTEXT:\n{context}")


class StreamBody(BaseModel):
    message: str
    chat_id: int | None = None
    thinking: bool = False
    regenerate: bool = False
    v3: bool = False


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


def _is_specific(query: str) -> bool:
    """True when the question targets a concrete provision/instrument (RAG is
    then the PRIMARY source); False for generic/definitional questions (model
    knowledge primary, context supplementary) — 2026-07-05 hybrid-mode fix."""
    try:
        import sys
        from pathlib import Path
        v2 = str(Path(__file__).resolve().parents[3] / "v2")
        if v2 not in sys.path:
            sys.path.insert(0, v2)
        from gstrag.citations import extract_refs
        if extract_refs(query):
            return True
    except Exception:
        pass
    return bool(re.search(
        r"(?i)\b(section|rule|schedule|circular|notification|instruction|"
        r"article|form|adt|asmt|drc|apl|rfd|pmt|cmp|reg|gstr|itc|ewb|enr)\s*(no\.?\s*)?[0-9]", query))


def _missing_targets(query: str, hits: list[Hit]) -> list[str]:
    """Instruments the user asked about by number that retrieval did NOT
    return — the model must say so instead of reconstructing them from memory
    (2026-07-05: fabricated 'Notification 61/2020 = GSTR-8 exemption')."""
    try:
        import sys
        from pathlib import Path
        v2 = str(Path(__file__).resolve().parents[3] / "v2")
        if v2 not in sys.path:
            sys.path.insert(0, v2)
        from gstrag.citations import extract_refs
        refs = extract_refs(query)
    except Exception:
        return []
    blob = " ".join(
        _clean_ref(h.reference) + " " + (h.text or "")[:1500] for h in hits).lower()
    kinds = {"NTF": "Notification", "CIR": "Circular", "INS": "Instruction"}
    out = []
    for _etype, key, _span in refs:
        pfx = key.split(":", 1)[0]
        if pfx in kinds:
            num = key.split(":", 1)[1].split("-")[0].lower()
            if num and num not in blob:
                out.append(f"{kinds[pfx]} No. {key.split(':', 1)[1]}")
    return out


def _v2_extract_refs(text: str):
    try:
        import sys
        from pathlib import Path
        v2 = str(Path(__file__).resolve().parents[3] / "v2")
        if v2 not in sys.path:
            sys.path.insert(0, v2)
        from gstrag.citations import extract_refs
        return extract_refs(text or "")
    except Exception:
        return []


_FOLLOWUP_RE = re.compile(
    r"(?i)^\s*(and|what about|how about|also|then|why|what if|so |ok |"
    r"does (it|that|this)|is (it|that|this)|can (it|that|this)|same|its|it's)\b")

_SMALLTALK_RE = re.compile(
    r"(?i)^\s*(hi+|hello+|hey+|yo|thanks?(\s+you)?|thank\s+you|ok(ay)?|bye|"
    r"goodbye|good\s+(morning|afternoon|evening|night)|how\s+are\s+you|"
    r"namaste|great|nice|cool|hmm+)\s*[!.?]*\s*$")


def _retrieval_query(msg: str, prior: list[dict]) -> str:
    """Follow-up-aware retrieval (2026-07-05), strictly gated: ONLY when the
    message cites nothing itself AND reads as an anaphoric follow-up, append
    provisions cited in recent turns to the SEARCH query (message, prompt and
    stored chat are untouched). Self-contained questions pass through as-is."""
    if _SMALLTALK_RE.match(msg):                # "hi" is not a follow-up
        return msg
    if _v2_extract_refs(msg):
        return msg
    # Augment ONLY genuine anaphoric follow-ups ('and…?', 'why?', 'what about…?').
    # The old rule augmented ANY <=10-word question, so a short SELF-CONTAINED
    # query ('contents of GSTR3B?') inherited prior-turn provisions — that
    # injected S.65/Rule 101 (audit) into a GSTR-3B query (2026-07-13). A message
    # that names its own subject and isn't an anaphoric opener passes through.
    if not _FOLLOWUP_RE.match(msg):
        return msg
    spans: list[str] = []
    for m in prior[-4:]:
        for _e, _k, span in _v2_extract_refs(m.get("content", "")):
            s = span.strip()
            if s and s not in spans:
                spans.append(s)
    if not spans:
        return msg
    return f"{msg} (in the context of: {'; '.join(spans[:6])})"


_GST_TOPIC_RE = re.compile(
    r"(?i)\b(gst|cgst|igst|utgst|sgst|tax|itc|input\s+credit|invoice|e-?way|"
    r"sections?|rules?|schedules?|notifications?|circulars?|instructions?|"
    r"refund|penalt\w+|prosecut\w+|registration|supply|credit|returns?|"
    r"gstr|adt|asmt|drc|apl|rfd|pmt|cmp|reg|itc|ewb|enr|cess|audit|demand|assess\w+|appeal|advance\s+ruling|reverse\s+"
    r"charge|composition|exempt\w+|levy|turnover|hsn|e-?invoic\w+|"
    # enforcement/procedure vocabulary (2026-07-13): case-law queries name a
    # concept with no core-GST token ('provisional attachment', 'arrest') and
    # were gate-blocked → hallucination though the judgment is in-corpus.
    r"attach\w+|seiz\w+|confiscat\w+|arrest|detention|garnishee|summon\w+|"
    r"provisional|adjudicat\w+|show\s+cause|scn|writ|tran)(?:\b|(?=[0-9]))")


_V3_RAG_MIN_SIM = float(__import__("os").getenv("V3_RAG_MIN_SIM", "0.45"))


def _gate_and_retrieve(query: str, specific: bool = False, v3: bool = False,
                       shortcut: bool = False) -> tuple[bool, list[Hit]]:
    if v3:
        # RETRIEVE-FIRST SIM GATE (2026-07-12, replaces the keyword allow-
        # list): always retrieve; ground iff top dense cosine clears the
        # band. Bypasses (rag stays ON): `specific` (cited provisions score
        # low sim — the V1 74A lesson) and `shortcut` (GST vocabulary /
        # follow-up — keyword regex demoted to positive signal only).
        # Fail-OPEN when dense is unavailable (top_sim=0).
        try:
            import httpx
            r = httpx.get("http://localhost:8300/api/v3/search", params={"q": query, "top_k": 5}, timeout=10.0)
            if r.status_code != 200:
                raise Exception(f"V3 search failed: {r.status_code}")
            data = r.json()
            hits = []
            for h in data["hits"]:
                # NOTE: Hit here is HitV2 (via services.remarks) — REQUIRED
                # positional fields: chunk_id, text, reference, source, score.
                # Omitting chunk_id raised TypeError on every hit → silent
                # GENERAL mode (2026-07-12).
                hits.append(Hit(
                    chunk_id=int(h.get("chunk_id", 0)),
                    text=h.get("text", ""),
                    reference=h.get("label", ""),
                    source=h.get("source", ""),
                    score=float(h.get("score", 0.0)),
                    doc_type={"statute": "act", "guidance": "circular",
                              "judgment": "judgment"}.get(h.get("kind", ""), ""),
                    page_start=int(h.get("page_start", 0) or 0),
                ))
            if not hits:
                return False, []
            if specific or shortcut:
                return True, hits
            top_sim = float(data["hits"][0].get("query_top_sim", 0.0) or 0.0)
            if top_sim == 0.0:                    # dense unavailable → fail-open
                return True, hits
            ok = top_sim >= _V3_RAG_MIN_SIM
            if not ok:
                print(f"[chat] sim-gate: top_sim={top_sim:.3f} < "
                      f"{_V3_RAG_MIN_SIM} → GENERAL mode", flush=True)
            return (ok, hits) if ok else (False, [])
        except Exception as exc:
            print(f"[chat] !!! V3 RETRIEVE FAILED — GENERAL mode, no "
                  f"citations: {exc}", flush=True)
            return False, []

    try:
        hits = retrieve(query, top_k=5)
    except Exception as exc:
        print(f"[chat] retrieve failed: {exc}")
        return False, []
    if not hits:
        return False, []
    # SPECIFIC-QUESTION BYPASS (2026-07-05): when the user names a provision
    # ('what is section 74A?'), short queries score low dense sim and the
    # gate blanked RAG — GENERAL mode then DENIED the provision existed. If
    # the user cites something and hybrid retrieval returned hits, use them
    # (also saves the extra embed call).
    if specific:
        return True, hits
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


def _chip_key(lab: str) -> str:
    """Chip dedupe key (2026-07-12): 'Section 74A, CGST Act, 2017' and
    'Section 74A, CGST Act' are the SAME chip — prose refs carry ', 2017',
    V3 hit labels don't. Also drops the '— heading' tail and whitespace."""
    k = lab.lower().split("—")[0]
    k = re.sub(r",?\s*(19|20)\d{2}\b", "", k)
    return re.sub(r"[\s.,]+", " ", k).strip()


def _reference_labels(hits: list[Hit]) -> list[str]:
    seen, out = set(), []
    for h in hits:
        lab = _clean_ref(h.reference)
        if lab and _chip_key(lab) not in seen and _is_citation_label(lab):
            seen.add(_chip_key(lab))
            out.append(lab)
    return out


_ART_RE = re.compile(r"(?i)\barticle\s+(\d+[A-Z]?)\b")
_MARK_RE = re.compile(r"\[(\d{1,2})\]")

# party name tolerant of a parenthetical mid-name — '(P.) Ltd', '(India) Pvt'
# (2026-07-13: the old pattern split on '(P.)' and captured only the garbled
# 'Ltd v. Union of India' → zero distinctive tokens → FALSE unverified warning
# for the real, retrieved 'Western Concessions (P.) Ltd v. Union of India').
_CASE_NAME_PART = (r"(?:M/s\.?\s*)*[A-Z][\w.&'\-]*"
                   r"(?:[ ](?:\([^)]{1,10}\)[ ])?[A-Z][\w.&'\-]*){0,6}")
_CASE_NAME_RE = re.compile(
    rf"\b({_CASE_NAME_PART})\s+v(?:s)?\.?\s+"
    rf"((?:Union of India|State of [A-Z]\w+|{_CASE_NAME_PART}))")
_CASE_STOP = {"union", "india", "state", "government", "commissioner", "the",
              "others", "ltd", "pvt", "private", "limited", "anr", "ors",
              "company", "corporation", "officer", "assistant", "deputy"}
_KNOWN_CASES = {"vkc footsteps"}    # verified anchors allowed from the prompt


def _unverified_cases(answer: str, hits: list[Hit]) -> list[str]:
    """Case names in the answer with NO grounding in any single retrieved hit
    (2026-07-05 eval: model fabricated 'S.K. Industries vs. Union of India'
    as SC/Delhi HC authority across three answers — real case was VKC
    Footsteps). A case is grounded when each party contributes a distinctive
    token (len ≥4, not in stoplist) to the SAME hit's ref+text; parties with
    no distinctive token (e.g. 'Union of India') auto-pass."""
    blobs = [((h.reference or "") + " " + (h.text or "")[:6000]).lower()
             for h in hits]

    def _toks(party: str) -> list[str]:
        return [t for t in re.findall(r"[a-z]{4,}", party.lower())
                if t not in _CASE_STOP]

    bad: list[str] = []
    for m in _CASE_NAME_RE.finditer(answer or ""):
        full = re.sub(r"\s+", " ", m.group(0)).strip()
        if any(k in full.lower() for k in _KNOWN_CASES):
            continue
        t1, t2 = _toks(m.group(1)), _toks(m.group(2))
        if not (t1 or t2):
            # both parties reduce to stopwords ('Ltd v. Union of India') — a
            # garbled/partial capture we can neither verify nor fairly condemn.
            # Skip rather than emit a bogus 'unverified' warning (2026-07-13).
            continue
        grounded = any(
            all(any(t in b for t in ts) for ts in (t1, t2) if ts)
            for b in blobs) if blobs else False
        if not grounded and full not in bad:
            bad.append(full)
    return bad


def _unverified_instruments(answer: str, hits: list[Hit]) -> list[str]:
    """Notification/circular/instruction NUMBERS the ANSWER cites that appear
    in NO retrieved hit (2026-07-13: RCM answer wrote 'Notification 13/2017'
    and '10/2017' from memory — ungrounded, and 10/2017 was the WRONG number
    for 9(5)). Mirrors _unverified_cases for instruments; the model, not the
    user, introduced these, so _missing_targets (question-named) can't catch
    them. Only '/'-form numbers (13/2017, 183/15/2022-GST) are checked; bare
    integers scraped from prose are ignored."""
    blob = " ".join(((h.reference or "") + " " + (h.text or "")[:6000]).lower()
                    for h in hits)
    seen: set[str] = set()
    bad: list[str] = []
    for m in _GUID_IN_TEXT.finditer(answer or ""):
        kind = m.group(1).title()
        num = (m.group(2) or "").strip()
        core = num.split("-")[0].strip().lower()
        if "/" not in core:                      # real instrument numbers have '/'
            continue
        key = f"{kind} {core}"
        if key in seen:
            continue
        seen.add(key)
        if core not in blob:
            bad.append(f"{kind} No. {num}")
    return bad


_STATUTE_KEYS: set[str] | None = None


def _statute_keys() -> set[str]:
    """{'section 16', 'rule 88d', …} — provisions that EXIST somewhere in the
    statute lane of the V2 corpus (titles AND text of act/rule/notification
    chunks; text included because amendment-inserted provisions like Rule 88D
    live inside other chunks). Judgments are EXCLUDED so a case quoting some
    other statute's 'Section 9B' cannot validate a CGST chip (2026-07-05:
    fabricated 'Section 9B, CGST Act' chip — no such provision exists)."""
    global _STATUTE_KEYS
    if _STATUTE_KEYS is not None:
        return _STATUTE_KEYS
    keys: set[str] = set()
    try:
        import sqlite3
        from pathlib import Path
        v2_db = Path(__file__).resolve().parents[3] / "v2" / "data" / "app_v2.db"
        if not v2_db.exists():
            return set()                      # don't cache — env may differ
        conn = sqlite3.connect(v2_db)
        rows = conn.execute(
            "SELECT title, text FROM chunks WHERE excluded=0"
            " AND doc_type IN ('act','rule','notification')").fetchall()
        conn.close()
        for title, text in rows:
            for m in _REF_IN_TEXT.finditer((title or "") + "\n" + (text or "")):
                keys.add(re.sub(r"\(.*$", "", m.group(0)).strip().lower())
    except Exception as exc:
        print(f"[chat] statute key set unavailable ({exc})")
        return set()
    _STATUTE_KEYS = keys
    return keys


def _used_refs(answer: str, hits: list[Hit], primary: bool = True,
               question: str = "") -> list[str]:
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
        if lab and _chip_key(lab) not in seen:   # year/heading-insensitive
            seen.add(_chip_key(lab))
            out.append(lab)

    # Statutory prose refs, grounded per-hit (2026-07-05 rework): chips carry
    # the Act for disambiguation ("Section 16, CGST Act, 2017" — never a bare
    # "Section 9 of what?"), and on generic questions 101st-Amendment stub
    # chunks ("Section 9. Insertion of new article…") are skipped as junk.
    hit_by_key: dict[str, Hit] = {}
    for h in hits:                                 # grounded via chunk TITLE
        for k in _ref_keys(_clean_ref(h.reference)):
            hit_by_key.setdefault(k, h)
    for h in hits:                                 # …or via chunk TEXT — a
        # judgment quoting 'Section 54(3)' grounds that provision too
        # (2026-07-05: VKC answer discussed 54(3) but chip was missing).
        for tm in _REF_IN_TEXT.finditer((h.text or "")[:6000]):
            for k in _ref_keys(tm.group(0)):
                hit_by_key.setdefault(k, h)

    def _act_suffix(pr: str) -> str:
        """Act label inferred from the answer's wording near the mention."""
        pos = (answer or "").lower().find(pr.lower())
        win = (answer or "")[max(0, pos - 60):pos + len(pr) + 60].lower() if pos >= 0 else ""
        if "igst" in win:
            return ", IGST Act, 2017"
        if "utgst" in win:
            return ", UTGST Act, 2017"
        return ", CGST Rules, 2017" if pr.lower().startswith("rule") else ", CGST Act, 2017"

    for pr in _prose_refs(answer):                 # statute, prose precision
        keys = _ref_keys(pr)
        if not keys or not keys <= set(hit_by_key):
            continue
        # OVERVIEW-CHIP GUARD (2026-07-05): on generic questions ('what is
        # GST?') the model names side-topic provisions in later feature
        # bullets, which became misleading chips (Section 16 chip implying
        # it defines GST). Keep a statute chip on a GENERIC question only if
        # the provision is named in the QUESTION or its first mention falls
        # in the answer's first half (definitional core, e.g. Section 16 on
        # 'what is ITC?'). Specific questions (primary=True) are unaffected.
        if not primary:
            pos = ans.find(pr.lower())
            if pr.lower() not in (question or "").lower() and (
                    pos < 0 or pos > len(ans) * 0.5):
                continue
        h = hit_by_key[next(iter(keys))]
        head = (h.reference or "") + " " + (h.text or "")[:200]
        # PRECISE AMENDMENT-ACT TEST (2026-07-05): the loose pattern fired on
        # 'constitutional validity of Section 54(3)' in the VKC judgment head
        # and mislabeled the refund chip 'Section 54, Constitution (101st
        # Amendment) Act, 2016'. Only genuine Amendment-Act phrasings count.
        amend = bool(re.search(
            r"(?i)\b(101st|one hundred and first|amendment act, 2016|"
            r"insertion of new article|amendment of article)\b", head))
        if not primary and amend:
            continue
        if amend:                       # label truthfully, never "CGST" (17-vs-17 bug)
            suffix = ", Constitution (101st Amendment) Act, 2016"
        else:
            # Always from the answer's own wording — the grounding chunk's
            # doc_type mislabeled cross-quotes ("Section 65, CGST Rules" when
            # a rule chunk quoted the section; "Section 13, CGST" when the
            # answer said IGST — 2026-07-05 eval).
            suffix = _act_suffix(pr)
            # NONEXISTENT-PROVISION GUARD (2026-07-05): text-grounding is
            # permissive (any hit TEXT containing the token grounds it), so a
            # hallucinated 'Section 9B' slipped through when a chunk quoted a
            # different statute's 9B. A CGST-labeled Section/Rule chip must
            # exist in the bare-law corpus; unknown provisions are dropped.
            # IGST/UTGST-labeled chips skip this (corpus is CGST-centric).
            if "CGST" in suffix:
                bare = re.sub(r"\(.*$", "", pr).strip().lower()
                sk = _statute_keys()
                if sk and re.match(r"(?i)^(section|rule)\s", bare) \
                        and bare not in sk:
                    continue
        add(pr + suffix)
    # Context markers ([1], [5]) → the exact chunks the answer leaned on.
    # Gives generic answers their due citation (e.g. the CBIC FAQ) and makes
    # the inline markers meaningful (2026-07-05 eval).
    for mk in _MARK_RE.finditer(answer or ""):
        i = int(mk.group(1)) - 1
        if 0 <= i < len(hits):
            lab = _clean_ref(hits[i].reference)
            if len(lab) > 70:
                lab = lab[:67] + "…"
            add(lab)
    # Constitution articles the answer relies on, grounded in retrieved text.
    for am in _ART_RE.finditer(answer or ""):
        art = am.group(1).upper()
        if any(re.search(rf"(?i)\barticle\s+{art}\b",
                         (h.reference or "") + " " + (h.text or "")[:3000])
               for h in hits):
            add(f"Article {art}, Constitution of India")
    for lb in labels:                              # guidance / judgments cited
        low = lb.lower()
        if low in seen:
            continue
        m = re.search(r"(\d+[\d/.\-]*\d)", lb)
        core = (m.group(1).lower() if m else "")
        # A real instrument number contains '/' (61/2020, 183/15/2022-GST) —
        # a bare '47' scraped from 'SECTION 47…LEVY OF LATE FEE' must not
        # chip because '47' appears in the answer (2026-07-06 eval).
        if core and "/" not in core:
            core = ""
        is_guid = any(k in low for k in ("circular", "notification", "instruction"))
        is_case = "taxmann.com" in low
        if (is_guid and core and core in ans) or (
                is_case and re.sub(r"\s*\([^)]*\)\s*$", "", lb).strip().lower() in ans):
            add(lb)
    # GUIDANCE NAMED IN PROSE, GROUNDED IN HIT TEXT (2026-07-06): amending
    # notifications live INSIDE consolidated base-ntf pages (taxmann labels
    # them '13/2020-CENTRAL'), so label-matched chips never fired for the
    # amendment numbers the answer cites. Chip a prose-cited instrument when
    # its number appears in retrieved text — still grounded; the popup
    # resolves it via the v2 text-search lane.
    _blob = " ".join((h.text or "")[:6000] for h in hits).lower()
    for gm in _GUID_IN_TEXT.finditer(answer or ""):
        kind, num = gm.group(1).title(), gm.group(2)
        if num and num.lower() in _blob:
            add(f"{kind} No. {num}")
    # JUDGMENT CHIPS (2026-07-13): V3 hits carry doc_type=='judgment' with a
    # case-name label. The legacy detector above keyed on 'taxmann.com' (a V2
    # label artefact) and NEVER fired for V3, so a retrieved case (VKC, Mohit)
    # produced only the statute chips quoted inside its text — the case itself
    # was dropped. Emit a case chip when the judgment is retrieved AND the
    # answer actually names it (a distinctive lead-party token appears in the
    # answer), so the chip is grounded in a REAL retrieved hit, never memory.
    for h in hits:
        if getattr(h, "doc_type", "") != "judgment":
            continue
        lab = _clean_ref(h.reference)
        if not lab or _chip_key(lab) in seen:
            continue
        # distinctive party can be on EITHER side ('Union of India v. VKC
        # Footsteps') — scan the whole label, drop '(P.) Ltd.'/'(2021)' parens.
        core = re.sub(r"\(.*?\)", " ", lab)
        toks = [t for t in re.findall(r"[A-Za-z]{4,}", core)
                if t.lower() not in _CASE_STOP]
        if toks and any(t.lower() in ans for t in toks):
            add(lab)
    # Fallback only for substantive answers — a one-liner ("Hello!") must
    # never carry statute chips (2026-07-05: "hi" got Section 50/16 chips).
    if not out and primary and len((answer or "").strip()) >= 120:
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


def _degenerate_tail(s: str) -> bool:
    """Deterministic loop backstop (2026-07-13): sampling penalties are whack-a-
    mole (too high → synonym spiral, too low → verbatim loop), so cut the stream
    when the accumulated text ENDS in a short unit repeated back-to-back — e.g.
    '* See Voluntary Payment Discounts Below.' x25 or '[S.(ii)]' x30. Checks the
    last 600 chars for any 4–80 char unit repeated >=4x at the very end."""
    t = s[-600:]
    for L in range(4, 81):
        if len(t) < L * 4:
            break
        unit = t[-L:]
        if unit.strip() and t[-L * 4:] == unit * 4:
            return True
    return False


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
    smalltalk = bool(_SMALLTALK_RE.match(msg))
    if smalltalk:                       # greetings never trigger RAG or notes
        rag, hits, specific = False, [], False
    else:
        # positive shortcut from the RAW message (keyword regex demoted from
        # gate to signal, 2026-07-12): GST vocab / follow-up / citation ⇒
        # ground without the sim band; everything else retrieves anyway and
        # the top dense similarity decides (retrieve-first gate).
        shortcut = bool(_GST_TOPIC_RE.search(msg) or _FOLLOWUP_RE.match(msg)
                        or _v2_extract_refs(msg))
        retrieval_q = _retrieval_query(msg, history[:-1])   # exclude current turn
        specific = _is_specific(retrieval_q)
        rag, hits = _gate_and_retrieve(retrieval_q, specific, v3=True,
                                       shortcut=shortcut)
    if rag and specific:
        system = _SYSTEM_RAG.format(context=_context_block(hits))
        missing = _missing_targets(msg, hits)
        if missing:
            system += (
                "\n\nWARNING: the user asked about " + ", ".join(missing) +
                " but the knowledge base did NOT return that document. Say "
                "this clearly and DO NOT describe its contents from memory — "
                "offer what related retrieved material shows instead.")
    elif rag:
        system = _SYSTEM_ENRICH.format(context=_context_block(hits))
    else:
        system = _SYSTEM_GENERAL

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
                temperature=0.2,
                max_tokens=8192 if body.thinking else 3072,
                stream=True,
                # ANTI-LOOP (2026-07-13, recalibrated): first pass used
                # frequency_penalty=0.4 + presence_penalty=0.3 — too aggressive:
                # it stopped the verbatim loop but caused a SYNONYM-CASCADE
                # degeneration ('…comprehensively accurately … indubitably
                # incontrovertibly…') because penalizing every reused token
                # pushes the model to novel rare words instead of EOS. Fix:
                # DROP presence_penalty (it drives topic/synonym drift), soften
                # frequency_penalty, lean on vLLM repetition_penalty (logit-
                # scaled, no synonym spiral).
                frequency_penalty=0.3,
                presence_penalty=0.1,
                extra_body={"chat_template_kwargs":
                            {"enable_thinking": bool(body.thinking)},
                            "repetition_penalty": 1.15},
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
                    # deterministic loop cutoff — check every few chunks
                    if len(acc) % 6 == 0 and _degenerate_tail("".join(acc)):
                        cut = ("\n\n> ⚠️ Response truncated: repetition detected "
                               "in generation.")
                        acc.append(cut)
                        yield _sse({"type": "delta", "text": cut})
                        break
            # POST-STREAM CITATION CHECK (2026-07-05): fabricated case names
            # can't be retracted from an already-streamed answer, so append a
            # visible warning delta. It is also stored with the message, so
            # later turns see it in history (prompt forbids repeating warned
            # citations — breaks the self-reinforcement loop that carried
            # 'S.K. Industries' through three answers).
            bad_cases = _unverified_cases("".join(acc), hits)
            if bad_cases:
                warn = ("\n\n> ⚠️ **Citation check:** the following case "
                        "name(s) were NOT found in the retrieved documents "
                        "and must be treated as unverified: "
                        + "; ".join(f"*{c}*" for c in bad_cases)
                        + ". Verify before relying on them.")
                acc.append(warn)
                yield _sse({"type": "delta", "text": warn})
            # INSTRUMENT CITATION CHECK (2026-07-13): notification/circular
            # numbers the model introduced from memory (RCM: 13/2017, 10/2017)
            # — parallel to the case-name guard above.
            bad_instr = _unverified_instruments("".join(acc), hits)
            if bad_instr:
                warn = ("\n\n> ⚠️ **Citation check:** the following instrument "
                        "number(s) were NOT found in the retrieved documents "
                        "and must be treated as unverified: "
                        + "; ".join(f"*{c}*" for c in bad_instr)
                        + ". Verify before relying on them.")
                acc.append(warn)
                yield _sse({"type": "delta", "text": warn})
            final_refs = _used_refs("".join(acc), hits, specific,
                                    question=msg) if rag else []
            yield _sse({"type": "refs", "references": final_refs, "rag": rag,
                        "note": None if (rag or smalltalk) else _NO_MATCH_NOTE})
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
                    refs=_used_refs(answer, hits, specific,
                                    question=msg) if rag else [],
                    rag_used=rag, thinking=body.thinking)

    return StreamingResponse(event_gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})
