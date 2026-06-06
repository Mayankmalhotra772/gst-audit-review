"""LLM-as-judge reranker (DESIGN.md §3, demo).

Asks a small LLM to pick the most legally-relevant sections from the fused
candidate pool. Free-tier and rate-limited, so it fails soft: any error returns
the input order. Production swaps this for a cross-encoder via the same Protocol.
"""
from __future__ import annotations

import json
import re

RERANK_SYSTEM = (
    "You are a GST audit legal expert. "
    "Given an audit paragraph and candidate GST sections, "
    "return the node_ids of the most legally relevant sections. "
    'Respond ONLY with a JSON array of node_id strings, e.g. ["section_16", "rule_36"].'
)


class LLMReranker:
    def __init__(self, generator) -> None:
        # Reuses a Generator (OpenAI-compatible) pointed at the reranker model.
        self._gen = generator

    @property
    def configured(self) -> bool:
        return bool(getattr(self._gen, "configured", False))

    def rerank(self, query: str, candidates: list[dict], top_k: int) -> list[dict]:
        if not self.configured or len(candidates) <= top_k:
            return candidates[:top_k]
        try:
            lines = []
            for i, s in enumerate(candidates, 1):
                summary = s.get("summary") or s["text"][:200]
                lines.append(f'{i}. node_id="{s["node_id"]}" | {s["title"]}: {summary}')
            user = (
                f"Audit paragraph:\n{query}\n\n"
                f"Candidate sections:\n" + "\n".join(lines) +
                f"\n\nReturn the {top_k} most relevant node_ids as a JSON array."
            )
            raw = self._gen.complete(RERANK_SYSTEM, user, temperature=0.0, max_tokens=100)
            match = re.search(r"\[.*?\]", raw, re.DOTALL)
            chosen_ids: list[str] = json.loads(match.group()) if match else []

            id_map = {s["node_id"]: s for s in candidates}
            reranked = [id_map[nid] for nid in chosen_ids if nid in id_map]
            seen = set(chosen_ids)
            for s in candidates:
                if len(reranked) >= top_k:
                    break
                if s["node_id"] not in seen:
                    reranked.append(s)
            return reranked[:top_k]
        except Exception as exc:
            print(f"[reranker] failed: {exc} — using fused order")
            return candidates[:top_k]
