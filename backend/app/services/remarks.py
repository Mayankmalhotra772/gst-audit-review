"""Generate an auditor remark for a paragraph using hybrid RAG + the configured
generator (NVIDIA NIM Llama 3.1 70B in the demo, via the provider layer)."""
from __future__ import annotations

import json
import re

import sys
from pathlib import Path

from ..providers.registry import get_generator

v2_path = str(Path(__file__).resolve().parents[3] / "v2")
if v2_path not in sys.path:
    sys.path.insert(0, v2_path)

try:
    from gstrag.retriever import Hit as HitV2
    from gstrag.retriever import retrieve as retrieve_v2

    def retrieve(query: str, top_k: int = 4, as_of_date: str | None = None, scope: str | None = None):
        return retrieve_v2(query, top_k=top_k, as_of_date=as_of_date, scope=scope)

    Hit = HitV2
except Exception:
    from ..rag.retriever import Hit, retrieve


SYSTEM_PROMPT = (
    "You are a GST audit reviewer in India. For each paragraph from a GST audit "
    "report or a taxpayer's audit response, write a concise EVALUATIVE review "
    "FINDING — an auditor's assessment, NOT a summary or paraphrase of the "
    "paragraph. Reach a verdict grounded in the provided GST law context: state "
    "whether the treatment/position in the paragraph is IN ORDER (correct and "
    "compliant) or OBJECTIONABLE (a discrepancy, contravention, or unsupported "
    "claim), and give the reasoning. Where something is wrong, say specifically "
    "WHAT and WHY — e.g. 'the ITC claimed does not reconcile with GSTR-2B', "
    "'this is blocked credit under Section 17(5)(d)', 'the exemption relied on "
    "is not borne out by the cited notification', 'the demand under Section 73 "
    "appears time-barred'. Where the treatment is correct, state that it is in "
    "order and the basis. Where the paragraph's facts are insufficient to "
    "conclude, state what further verification/reconciliation is required rather "
    "than guessing. Do NOT merely restate the paragraph. "
    "CITATION RULE: set gst_reference using ONLY the labels listed under ALLOWED "
    "REFERENCES, copied verbatim (you may combine two with ' and '). "
    "Case law IS valid grounding: if an ALLOWED label is a court judgment (a "
    "citation like '[YYYY] NN taxmann.com NN (Court)' or a name 'X v. Y'), write "
    "the remark from the court's holding shown in the context and cite that case. "
    "PROCEDURAL & ADMINISTRATIVE PARAGRAPHS: For administrative headers, closing instructions, "
    "or DRC-01/03 procedural notices, write a brief review remark describing the required procedure, "
    "timeline, or next step. "
    "FAITHFULNESS RULES (mandatory): "
    "(1) Use ONLY facts explicitly stated in the PARAGRAPH. Never "
    "introduce events or omissions it does not state. "
    "(2) Do NOT assert a legal conclusion unless the paragraph's facts explicitly support it. "
    "(3) ATTRIBUTION: the paragraph is normally the AUDITOR'S observation, not the "
    "taxpayer's statement. NEVER write that the taxpayer 'admits', 'acknowledges', "
    "'accepts', 'concedes', or 'correctly identifies' anything unless the paragraph "
    "explicitly records the taxpayer doing so. Attribute findings as 'the audit "
    "observation records/notes ...'. "
    "(4) Cite judicial precedent ONLY when that judgment appears in the GST LAW "
    "CONTEXT — never from memory. "
    "(5) When naming provisions in the remark, name only provisions appearing in "
    "the context or the paragraph, and use the most specific sub-provision stated "
    "(e.g. 'Section 17(5)(d)', not just 'Section 17'). "
    "Respond ONLY with strict JSON: "
    '{"remark": "...", "gst_reference": "..."}'
)






def _extract_json(raw: str) -> dict:
    """Extract first valid JSON object from model reply, tolerating markdown blocks & raw prose."""
    if not raw:
        return {}
    # Strip thinking blocks from various models.
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL)
    raw = re.sub(r"<thought>.*?</thought>", "", raw, flags=re.DOTALL).strip()
    
    # 1. Check for markdown codeblocks ```json { ... } ```
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # 2. Try progressively shorter { ... } slices
    start = raw.find("{")
    if start != -1:
        for end in range(len(raw) - 1, start, -1):
            if raw[end] == "}":
                try:
                    return json.loads(raw[start:end + 1])
                except json.JSONDecodeError:
                    continue
                    
    # 3. Fallback: if model returned plain text prose instead of JSON, use text directly as remark
    if raw and len(raw) > 10 and not raw.startswith("["):
        return {"remark": raw, "gst_reference": ""}
        
    return {}



def _context_block(hits: list[Hit]) -> str:
    if not hits:
        return "(no relevant GST context retrieved)"
    # Clean the label so chunk artifacts ("Rule 43 (cont. 3)", "..._part 1.pdf")
    # never reach the model and get echoed into the remark prose.
    parts = []
    for i, h in enumerate(hits, 1):
        # Prevent abnormally large chunks (such as judgment ingest anomalies)
        # from exceeding the LLM's context window.
        text = h.text
        if len(text) > 8000:
            text = text[:8000] + "... [truncated due to length]"
        parts.append(f"[{i}] ({_clean_ref(h.reference)}) {text}")
    return "\n\n".join(parts)


def _allowed_refs(hits: list[Hit]) -> list[str]:
    """De-duplicated, cleaned reference labels from the retrieved context, order
    preserved — the only citations the model is permitted to use."""
    seen, out = set(), []
    for h in hits:
        label = _clean_ref(h.reference)
        if label and label.lower() not in seen:
            seen.add(label.lower())
            out.append(label)
    return out


def _ref_keys(s: str) -> set[str]:
    # lowercase: prose writes "section 65", hit labels write "Section 65" —
    # case-sensitive keys silently failed the grounding check (fix 2026-07-04).
    return {m.lower() for m in
            re.findall(r"(?i)\b(?:section|rule|schedule)\s+\d+[a-z]?", s)}


# A statutory citation as written in prose: "Section 17(2)", "Rule 42(1)(h)", "Rule 43".
_REF_IN_TEXT = re.compile(r"(?i)\b(?:Section|Rule|Schedule)\s+\d+[A-Z]?(?:\([0-9a-z]+\))*")

# Guidance cited in prose: "Circular No. 183/15/2022-GST", "Notification No. 19/2022".
_GUID_IN_TEXT = re.compile(r"(?i)\b(circular|notification|instruction)\s+no\.?\s*([0-9]+(?:/[0-9]+)*)")

# PLURAL & MULTI-INSTRUMENT FIX: prose writes "sections 73(1) and 74(1)",
# "Notification No. 10/2023-Central Tax", "Circular No. 183/2022-GST".
_REF_LIST = re.compile(
    r"(?i)\b(section|rule|schedule|notification|circular|instruction)s?\s+"
    r"(?:no\.?\s*)?"
    r"(\d+[A-Z]?(?:\([0-9a-z]+\))*"
    r"(?:/[\d/]+\s*-?\s*[A-Za-z]*)?"
    r"(?:\s*(?:,|and|or)\s+\d+[A-Z]?(?:\([0-9a-z]+\))*)*)")

_REF_TOK = re.compile(r"(?i)\d+[A-Z]?(?:\([0-9a-z]+\))*")


def _prose_refs(remark: str) -> list[str]:
    """['Section 73(1)', 'Section 74(1)', 'Rule 23', ...] from remark prose,
    handling plural keywords and and/or/comma lists."""
    out: list[str] = []
    for m in _REF_LIST.finditer(remark or ""):
        kind = m.group(1).capitalize()
        for tok in _REF_TOK.findall(m.group(2)):
            ref = f"{kind} {tok}"
            if ref not in out:
                out.append(ref)
    return out


def _clean_ref(s: str) -> str:
    """Normalize a stored title into a clean citation label.
    "Rule 43 (cont. 3)" → "Rule 43";  "rule 8" → "Rule 8";
    "Instruction_DRC_03.pdf (part 1)" → "Instruction DRC 03";
    "Inserted vide Notification No. 31/2019 - CT dated…" → "Notification No. 31/2019-CT"."""
    s = re.sub(r"\s*\(cont\.[^)]*\)", "", s, flags=re.I)
    s = re.sub(r"\.pdf.*$", "", s, flags=re.I)        # filename "(part N)" tail
    s = re.sub(r"^\s*\d+\.\s*", "", s)                 # leading bare number "6. "
    s = s.replace("_", " ").strip()
    # Reduce a notification/circular/instruction mention to its clean number form.
    m = re.search(r"(?i)\b(notification|circular|instruction)\s+no\.?\s*([\d/]+\s*-?\s*[A-Za-z]*)", s)
    if m:
        num_part = re.sub(r'\s*-\s*', '-', m.group(2)).strip()
        return f"{m.group(1).title()} No. {num_part}"
    # Normalize the statutory keyword's case: "rule 8" → "Rule 8".
    s = re.sub(r"(?i)^(section|rule|schedule)\b", lambda mm: mm.group(1).capitalize(), s)
    return re.sub(r"\s{2,}", " ", s).strip(" -–—,;")


# A label is a real citation if it names a provision/notification/circular/instruction
# or a judgment ("X v. Y") — NOT a body sentence or stray heading fragment.
_CITATION_LABEL = re.compile(
    r"(?i)^(?:section|rule|schedule)\s+\d|\b(?:notification|circular|instruction)\b|\sv\.\s|taxmann\.com"
)


def _is_citation_label(s: str) -> bool:
    return bool(_CITATION_LABEL.search(s))


def _references(remark: str, model_ref: str, hits: list[Hit],
                allow_fallback: bool = True) -> tuple[str, str]:
    """All provisions the remark actually relies on, grounded in retrieved context,
    de-duplicated, as a clean comma-separated list (the UI renders one chip each).
    Pulls citations from the remark prose + the model's chosen reference; drops any
    not present in the retrieved corpus (no phantom citations) and any non-citation
    fallback (body fragments / stray headings).

    Returns (reference_str, warning). CITATION-VALIDATION (review_10 Obs 5): if the
    remark prose names a provision (e.g. 'Rule 48') that was NOT retrieved, we do
    NOT silently substitute an unrelated top hit (the old bug surfaced 'Section 9').
    Instead the prose provision is emitted tagged '(unverified)' and a mismatch
    warning is returned for the UI / audit log."""
    # DETERMINISTIC BINDING (no trust in the model's free-text gst_reference,
    # which drifts — reasons S17 but labels S41/S18):
    #   1. the section/rule the REMARK PROSE relies on, IF it was retrieved
    #      (grounded anchor — fixes the model naming a neighbour provision);
    #   2. if the prose names none, the top retrieved statute/guidance hit;
    #   3. plus the lead judgment when the paragraph is case-led.
    allowed = set().union(*(_ref_keys(h.reference) for h in hits)) if hits else set()
    out: list[str] = []
    seen: set[str] = set()

    def _add(label: str) -> bool:
        label = _clean_ref(label or "")
        if label and label.lower() not in seen and _is_citation_label(label):
            seen.add(label.lower())
            out.append(label)
            return True
        return False

    warning = ""
    prose_named = [m for m in _prose_refs(remark) if _ref_keys(m)]
    # PER-REF BINDING (UI-mismatch fix, 2026-07-04): EVERY provision the prose
    # names becomes a chip — grounded ones plain, non-retrieved ones tagged
    # '(unverified)'. The old code emitted unverified chips only when NO prose
    # ref grounded, silently dropping e.g. Section 122 whenever Section 50 also
    # grounded — the remark text and the chip panel then disagreed.
    unverified: list[str] = []
    for m in prose_named:
        if _ref_keys(m) <= allowed:                  # prose ref, grounded in retrieval
            _add(m)
        else:
            lab = _clean_ref(m)
            if lab and lab.lower() not in seen and _is_citation_label(lab):
                seen.add(lab.lower())
                unverified.append(lab)
    # GUIDANCE IN PROSE (2026-07-05, Obs 12): remarks rely on circulars /
    # notifications by number, but the statute-only regex above never saw them,
    # so they never became chips. Ground each against the retrieved labels;
    # ungrounded ones join `unverified` (warning + clean chip).
    hit_labels = [_clean_ref(h.reference) for h in hits]
    for gm in _GUID_IN_TEXT.finditer(remark or ""):
        kind, core = gm.group(1).title(), gm.group(2)
        matched = next((lb for lb in hit_labels
                        if core in lb and kind.lower() in lb.lower()), None)
        if matched:
            _add(matched)
        else:
            lab = _clean_ref(f"{kind} No. {core}")
            if lab and lab.lower() not in seen and _is_citation_label(lab):
                seen.add(lab.lower())
                unverified.append(lab)

    if unverified:
        # Chip label stays clean (2026-07-05 UI request) — the not-retrieved
        # signal lives ONLY in citation_warning for the UI badge / audit log.
        warning = ("prose cites %s but it was not in the retrieved context "
                   "— verify manually" % ", ".join(sorted(unverified)))
        out.extend(sorted(unverified))
    # STATUTE-FIRST FALLBACK (2026-07-05): when the prose names no provision,
    # chip the top act/rule/schedule hit before any circular/notification —
    # guidance often outranks the statute and produced mismatched-looking chips
    # (e.g. a header row chipped with an unrelated Notification).
    ranked = sorted(hits, key=lambda h: 0 if getattr(h, "doc_type", "")
                    in ("act", "rule", "schedule") else 1)
    if not out and allow_fallback:                    # prose named nothing → top hit
        for h in ranked:
            if "taxmann.com" not in (h.reference or "").lower() and _add(h.reference):
                break
    if allow_fallback and hits and "taxmann.com" in (hits[0].reference or "").lower():
        _add(hits[0].reference)                       # lead judgment precedent

    # Fallback: the top retrieved reference — but only if it's a real citation
    # (skip filenames / body-fragment chunk titles, which would read as noise).
    if not out and allow_fallback:
        for h in ranked:
            label = _clean_ref(h.reference)
            if label and _is_citation_label(label):
                _add(label)
                break

    # Drop a bare "Section 16" when a more specific "Section 16(2)" is also present.
    subs = {re.match(r"(?i)^((?:section|rule|schedule)\s+\d+[a-z]?)\(", r).group(1).lower()
            for r in out if re.match(r"(?i)^((?:section|rule|schedule)\s+\d+[a-z]?)\(", r)}
    out = [r for r in out
           if not (re.fullmatch(r"(?i)(section|rule|schedule)\s+\d+[a-z]?", r) and r.lower() in subs)]
    return ", ".join(out), warning


def generate_remark(paragraph: str, as_of_date: str | None = None,
                    scope: str | None = None) -> dict:
    try:
        # as_of_date scopes retrieval to the law in force in the audit's tax
        # period (DESIGN.md §5); scope adds this case's own context PDFs (§7).
        hits = retrieve(paragraph, as_of_date=as_of_date, scope=scope)
    except Exception as exc:  # never let retrieval sink the whole batch
        print(f"[remarks] retrieve failed: {exc}")
        hits = []
    context = _context_block(hits)
    top_ref = hits[0].reference if hits else ""

    generator = get_generator()
    if not generator.configured:
        return {
            "remark": "[Generator not configured — remark not generated]",
            "gst_reference": top_ref,
            "sources": [h.reference for h in hits],
        }

    allowed = _allowed_refs(hits)
    allowed_block = "\n".join(f"- {r}" for r in allowed) or "(none — set gst_reference to \"\")"
    user_prompt = (
        f"GST LAW CONTEXT:\n{context}\n\n"
        f"ALLOWED REFERENCES (cite gst_reference using only these, verbatim):\n{allowed_block}\n\n"
        f"AUDIT RESPONSE PARAGRAPH:\n{paragraph}\n\n"
        "Write the review FINDING (a verdict on whether the paragraph's position "
        "is in order or objectionable, with reasoning — not a summary) and cite "
        "the most relevant ALLOWED reference."
    )

    try:
        raw = generator.complete(SYSTEM_PROMPT, user_prompt, temperature=0.2, max_tokens=2048) or "{}"
        raw_clean = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
        data = _extract_json(raw_clean)
        remark = str(data.get("remark", "")).strip()
        model_ref = str(data.get("gst_reference", "")).strip()
    except Exception as exc:
        remark = f"[Remark generation failed: {exc}]"
        model_ref = ""



    # Never return an empty remark — for headers/metadata without statutory claims,
    # display a clean informational description.
    is_admin = False
    if not remark or remark == "No specific provision identified — review manually.":
        is_admin = True
        if any(w in paragraph.lower() for w in ["government of india", "principal place of business", "period of audit", "gstin"]):
            remark = "Document header / taxpayer identification metadata — no audit discrepancy observed."
        else:
            remark = "Procedural notice / administrative instruction — verify required next step."


    # Structured citation: every grounded provision the remark relies on (clean
    # labels, de-duped), as a comma-separated list the UI renders one chip each.
    # Header/procedural rows get NO fallback chip — a nearest-neighbour circular
    # on an administrative header reads as a wrong citation (UI bug 2026-07-05).
    reference, citation_warning = _references(remark, model_ref, hits,
                                              allow_fallback=not is_admin)

    return {
        "remark": remark,
        "gst_reference": reference,
        "sources": [h.reference for h in hits],
        "citation_warning": citation_warning,
    }
