"""Generate an auditor remark for a paragraph using hybrid RAG + the configured
generator (NVIDIA NIM Llama 3.1 70B in the demo, via the provider layer)."""
from __future__ import annotations

import json
import re

from ..providers.registry import get_generator
from ..rag.retriever import Hit, retrieve

SYSTEM_PROMPT = (
    "You are a GST audit reviewer in India. For each paragraph from a taxpayer's "
    "audit response, write a concise, professional review remark grounded ONLY in "
    "the provided GST law context. "
    "CITATION RULE: set gst_reference using ONLY the labels listed under ALLOWED "
    "REFERENCES, copied verbatim (you may combine two with ' and '). Never cite a "
    "section, rule, circular, or notification that is not in that list — if none "
    "fits, set gst_reference to \"\" and say the point needs manual review. "
    "Respond ONLY with strict JSON: "
    '{"remark": "...", "gst_reference": "..."}'
)


def _extract_json(raw: str) -> dict:
    """Extract first valid JSON object from model reply, tolerating extra text."""
    # Strip thinking blocks from various models.
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL)
    raw = re.sub(r"<thought>.*?</thought>", "", raw, flags=re.DOTALL)
    raw = raw.strip()
    start = raw.find("{")
    if start == -1:
        return {}
    # Try progressively shorter slices until json.loads succeeds.
    for end in range(len(raw) - 1, start, -1):
        if raw[end] == "}":
            try:
                return json.loads(raw[start:end + 1])
            except json.JSONDecodeError:
                continue
    return {}


def _context_block(hits: list[Hit]) -> str:
    if not hits:
        return "(no relevant GST context retrieved)"
    # Clean the label so chunk artifacts ("Rule 43 (cont. 3)", "..._part 1.pdf")
    # never reach the model and get echoed into the remark prose.
    parts = []
    for i, h in enumerate(hits, 1):
        parts.append(f"[{i}] ({_clean_ref(h.reference)}) {h.text}")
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
    return set(re.findall(r"(?i)\b(?:section|rule|schedule)\s+\d+[a-z]?", s))


# A statutory citation as written in prose: "Section 17(2)", "Rule 42(1)(h)", "Rule 43".
_REF_IN_TEXT = re.compile(r"(?i)\b(?:Section|Rule|Schedule)\s+\d+[A-Z]?(?:\([0-9a-z]+\))*")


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
        return f"{m.group(1).title()} No. {re.sub(r'\s*-\s*', '-', m.group(2)).strip()}"
    # Normalize the statutory keyword's case: "rule 8" → "Rule 8".
    s = re.sub(r"(?i)^(section|rule|schedule)\b", lambda mm: mm.group(1).capitalize(), s)
    return re.sub(r"\s{2,}", " ", s).strip(" -–—,;")


# A label is a real citation if it names a provision/notification/circular/instruction
# or a judgment ("X v. Y") — NOT a body sentence or stray heading fragment.
_CITATION_LABEL = re.compile(
    r"(?i)^(?:section|rule|schedule)\s+\d|\b(?:notification|circular|instruction)\b|\sv\.\s"
)


def _is_citation_label(s: str) -> bool:
    return bool(_CITATION_LABEL.search(s))


def _references(remark: str, model_ref: str, hits: list[Hit]) -> str:
    """All provisions the remark actually relies on, grounded in retrieved context,
    de-duplicated, as a clean comma-separated list (the UI renders one chip each).
    Pulls citations from the remark prose + the model's chosen reference; drops any
    not present in the retrieved corpus (no phantom citations) and any non-citation
    fallback (body fragments / stray headings)."""
    allowed = set().union(*(_ref_keys(h.reference) for h in hits)) if hits else set()
    out: list[str] = []
    seen: set[str] = set()

    def _add(label: str) -> None:
        label = _clean_ref(label)
        if label and label.lower() not in seen:
            seen.add(label.lower())
            out.append(label)

    for m in _REF_IN_TEXT.findall(remark) + _REF_IN_TEXT.findall(model_ref):
        label = re.sub(r"\s+", " ", m).strip()
        keys = _ref_keys(label)
        if keys and (not allowed or keys <= allowed):  # grounded section/rule
            _add(label)

    # A non-section reference the model chose (judgment / circular), if grounded.
    if model_ref and not _ref_keys(model_ref) and _is_citation_label(model_ref):
        rl = model_ref.lower()
        if any(rl in h.reference.lower() or h.reference.lower() in rl for h in hits):
            _add(model_ref)

    # Fallback: the top retrieved reference — but only if it's a real citation
    # (skip filenames / body-fragment chunk titles, which would read as noise).
    if not out:
        for h in hits:
            label = _clean_ref(h.reference)
            if label and _is_citation_label(label):
                _add(label)
                break

    # Drop a bare "Section 16" when a more specific "Section 16(2)" is also present.
    subs = {re.match(r"(?i)^((?:section|rule|schedule)\s+\d+[a-z]?)\(", r).group(1).lower()
            for r in out if re.match(r"(?i)^((?:section|rule|schedule)\s+\d+[a-z]?)\(", r)}
    out = [r for r in out
           if not (re.fullmatch(r"(?i)(section|rule|schedule)\s+\d+[a-z]?", r) and r.lower() in subs)]
    return ", ".join(out)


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
        "Write the review remark and cite the most relevant ALLOWED reference."
    )

    try:
        raw = generator.complete(SYSTEM_PROMPT, user_prompt, temperature=0.2, max_tokens=2000) or "{}"
        data = _extract_json(raw)
        remark = str(data.get("remark", "")).strip()
        model_ref = str(data.get("gst_reference", "")).strip()
    except Exception as exc:
        remark = f"[Remark generation failed: {exc}]"
        model_ref = ""

    # Never return an empty remark — a blank would leave the paragraph looking
    # "not generated" and stall the frontend's done-count poll forever.
    if not remark:
        remark = "No specific provision identified — review manually."

    # Structured citation: every grounded provision the remark relies on (clean
    # labels, de-duped), as a comma-separated list the UI renders one chip each.
    reference = _references(remark, model_ref, hits)

    return {
        "remark": remark,
        "gst_reference": reference,
        "sources": [h.reference for h in hits],
    }
