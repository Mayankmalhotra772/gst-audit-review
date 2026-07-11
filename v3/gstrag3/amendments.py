"""S3 — amendment timeline extraction + version materialization (plan.md S3).

Input: Node.footnotes anchored by hierarchy.parse_book.
Output: amendments rows + versions rows per section/rule node.
Parse failures degrade to note-only events (raw text kept) — nothing dropped.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta

_TYPE_RE = re.compile(
    r"(?i)\b(Inserted|Substituted|Omitted|Renumbered|Enforced|Amended)\b")
_INSTR_RES = [
    re.compile(r"(?i)(Notification\s+No\.?\s*[\d/OlI]+[\s\-–]*"
               r"(?:C\.?T\.?|Central Tax(?:\s*\(Rate\))?|CT\s*\(R\)|Integrated Tax|Union Territory Tax|Compensation Cess)?(?:\s*\(Rate\))?)"),
    re.compile(r"(?i)((?:The\s+)?(?:Central Goods and Services Tax\s*)?"
               r"(?:\(?Amendment\)?\s*)?(?:Finance(?:\s*\(No\.\s*\d\))?\s+Act|Act),?\s*\d{4})"),
]
_DATED_RE = re.compile(r"(?i)dated\.?\s*(\d{1,2})[.\-/](\d{1,2})[.\-/](\d{4})")
_WEF_RE = re.compile(r"(?i)w\.?e\.?f\.?\s*(\d{1,2})(?:st|nd|rd|th)?[\s.\-/]+"
                     r"(\d{1,2}|[A-Za-z]+)[\s,.\-/]+(\d{4})")
_READAS_RE = re.compile(
    r"(?i)prior to its (?:substitution|omission|amendment)[^:]{0,60}(?:read as|was)\s*:?\s*[\"“\[]?(.*)$",
    re.S)
_MONTHS = {m[:3].lower(): i for i, m in enumerate(
    ("January February March April May June July August September October "
     "November December").split(), 1)}


def _iso(d: str, mo: str, y: str) -> str:
    if mo.isdigit():
        mi = int(mo)
    else:
        mi = _MONTHS.get(mo[:3].lower(), 0)
    if not (1 <= mi <= 12 and 1 <= int(d) <= 31):
        return ""
    return f"{y}-{mi:02d}-{int(d):02d}"


@dataclass
class AmendEvent:
    amend_type: str
    instrument: str = ""
    instrument_date: str = ""
    effective_from: str = ""
    prev_text: str = ""
    description: str = ""
    target_label: str = ""
    footnote_marker: str = ""


def parse_footnote(text: str) -> AmendEvent:
    """Never raises. Unparseable → amend_type='note'."""
    t = " ".join((text or "").split())
    ev = AmendEvent(amend_type="note", description=t[:2000])
    m = _TYPE_RE.search(t)
    if m:
        ev.amend_type = m.group(1).lower()
    for rx in _INSTR_RES:
        im = rx.search(t)
        if im:
            ev.instrument = " ".join(im.group(1).split())[:120]
            break
    dm = _DATED_RE.search(t)
    if dm:
        ev.instrument_date = _iso(dm.group(1), dm.group(2), dm.group(3))
    wm = _WEF_RE.search(t)
    if wm:
        ev.effective_from = _iso(wm.group(1), wm.group(2), wm.group(3))
    if not ev.effective_from:
        ev.effective_from = ev.instrument_date       # fallback order (plan S3.2)
    rm = _READAS_RE.search(t)
    if rm:
        ev.prev_text = rm.group(1).strip().strip('"”').strip()[:20000]
    return ev


def _day_before(iso: str) -> str:
    try:
        return (date.fromisoformat(iso) - timedelta(days=1)).isoformat()
    except Exception:
        return iso


def materialize_versions(current_text: str, events: list[AmendEvent],
                         act_start: str = "2017-07-01") -> list[dict]:
    """→ versions list (plan S3.3). version 1 = original; each dated event
    opens a new version. Current version text = book text (exact). Older
    versions: prev_text splice when available (partial), else current text +
    title_note (note_only). Undated events contribute notes to version 1."""
    dated = sorted({e.effective_from for e in events
                    if e.effective_from and e.effective_from > act_start})
    versions: list[dict] = []
    n_v = len(dated) + 1
    bounds = [act_start] + dated
    for i, ef in enumerate(bounds):
        et = _day_before(bounds[i + 1]) if i + 1 < len(bounds) else None
        is_current = et is None
        evs_at = [e for e in events if e.effective_from == ef] if i else []
        note = "; ".join(f"{e.amend_type} by {e.instrument or 'amendment'}"
                         f" w.e.f. {e.effective_from}" for e in evs_at)
        if is_current:
            text, rec = current_text, "exact"
            if note:
                note = f"[as amended: {note}]"
        else:
            nxt = [e for e in events if e.effective_from == bounds[i + 1]]
            prevs = [e.prev_text for e in nxt if e.prev_text]
            if prevs:
                text = (current_text
                        + "\n\n[PRE-AMENDMENT TEXT (in force this period)]:\n"
                        + "\n".join(prevs))
                rec = "partial"
            else:
                text, rec = current_text, "note_only"
            chg = "; ".join(f"{e.amend_type} by {e.instrument or 'amendment'}"
                            f" w.e.f. {e.effective_from}" for e in nxt)
            note = (f"[version in force {ef} → {et}; later {chg}; "
                    f"text shown is the CURRENT version"
                    + ("; pre-amendment text appended" if prevs else
                       " — historical wording not fully reconstructable") + "]")
        versions.append({"version": i + 1, "effective_from": ef,
                         "effective_to": et, "text": text,
                         "reconstruction": rec, "title_note": note})
    assert len(versions) == n_v
    return versions
