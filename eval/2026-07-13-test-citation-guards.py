#!/usr/bin/env python3
"""Regression tests for the post-stream citation guards in
backend/app/routers/chat.py:

  * _unverified_instruments  — flags notification/circular/instruction NUMBERS
    the ANSWER cites that appear in NO retrieved hit (2026-07-13: RCM answer
    wrote 'Notification No. 13/2017' / '10/2017' from memory; 10/2017 was the
    WRONG number for s.9(5)). This is the model-introduced-citation hole that
    _missing_targets (question-named only) cannot catch.
  * _unverified_cases        — companion guard for fabricated case names.

Run on the box (deps present):
    python eval/2026-07-13-test-citation-guards.py
Exit code 0 = all pass, 1 = a failure, 2 = skipped (imports unavailable).

No pytest dependency — plain asserts + a tiny runner so it works in the
vllm_qwen36 env exactly as the app imports it.
"""
from __future__ import annotations

import sys
from pathlib import Path

# repo root on path so 'backend.app...' imports resolve
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    from backend.app.routers.chat import (_unverified_instruments,
                                          _unverified_cases)
except Exception as exc:  # heavy deps (vLLM/qdrant) missing → skip, don't fail
    print(f"SKIP: could not import chat guards ({type(exc).__name__}: {exc})")
    print("      run this on the box inside the app env.")
    sys.exit(2)


class _Hit:
    """Duck-typed stand-in — the guards only read .reference and .text."""
    def __init__(self, reference: str = "", text: str = ""):
        self.reference = reference
        self.text = text


# ----------------------------------------------------------------- cases
FAILURES: list[str] = []


def check(name: str, got, want) -> None:
    if got == want:
        print(f"PASS  {name}")
    else:
        print(f"FAIL  {name}\n        got : {got}\n        want: {want}")
        FAILURES.append(name)


def run_instruments() -> None:
    # only 13/2017 is retrieved; the others are memory-cited → must be flagged
    hits = [_Hit("Notification No. 13/2017-Central Tax (Rate)",
                 "RCM on GTA and legal services ... 13/2017")]
    ans = ("RCM on GTA [Notification No. 13/2017-Central Tax (Rate)]. "
           "E-commerce food delivery [Notification No. 10/2017-Central Tax (Rate)]. "
           "Section 9(4) omitted by Notification No. 04/2019. "
           "See Circular No. 183/15/2022-GST for the mismatch procedure. "
           "And again Notification No. 10/2017 (duplicate mention).")
    check("instruments: flags ungrounded, dedupes, spares grounded",
          _unverified_instruments(ans, hits),
          ["Notification No. 10/2017", "Notification No. 04/2019",
           "Circular No. 183/15/2022"])

    # every cited number is grounded → no false positives
    hits2 = [_Hit("Notification No. 10/2017", "...10/2017..."),
             _Hit("Notification No. 13/2017", "...13/2017...")]
    check("instruments: no false positive when all grounded",
          _unverified_instruments(
              "Per Notification No. 13/2017 and Notification No. 10/2017.", hits2),
          [])

    # grounding may come from hit TEXT, not just the label
    hits3 = [_Hit("Section 17(5), CGST Act",
                  "as clarified by Circular No. 183/15/2022-GST ...")]
    check("instruments: grounded via hit text",
          _unverified_instruments("See Circular No. 183/15/2022-GST.", hits3),
          [])

    # bare integers (no '/') are ignored — 'Section 47' style must not chip
    check("instruments: bare integer ignored",
          _unverified_instruments("Notification No. 47 is not a real instrument.",
                                  [_Hit("", "")]),
          [])

    # empty answer / no hits → nothing
    check("instruments: empty answer", _unverified_instruments("", []), [])


def run_cases() -> None:
    # companion guard sanity: fabricated case flagged, grounded case spared.
    # Assert membership (not the exact captured span, which the case-name regex
    # may trim/extend) so this stays robust to harmless boundary changes.
    hits = [_Hit("VKC Footsteps India (P.) Ltd v. Union of India",
                 "inverted duty refund ... VKC Footsteps")]
    flagged = _unverified_cases(
        "As held in S.K. Industries v. Union of India, credit is allowed.", hits)
    check("cases: fabricated flagged",
          any("s.k. industries" in c.lower() for c in flagged), True)
    check("cases: retrieved case not flagged",
          _unverified_cases(
              "The court in VKC Footsteps India v. Union of India ruled ...", hits),
          [])


if __name__ == "__main__":
    print("== _unverified_instruments ==")
    run_instruments()
    print("\n== _unverified_cases (companion) ==")
    run_cases()
    print(f"\n{'ALL PASS' if not FAILURES else str(len(FAILURES)) + ' FAILED'}")
    sys.exit(1 if FAILURES else 0)
