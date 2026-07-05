"""OpenAI-compatible text generator (DESIGN.md §3).

One implementation for every backend that speaks the OpenAI API: NVIDIA NIM,
Google AI Studio, Cerebras (demo, free-tier) and Ollama / vLLM / TGI
(production, local). Swapping is a base_url + model change, no code change.
"""
from __future__ import annotations

import re

_THINK_RE = re.compile(r"<think>.*?</think>|<thought>.*?</thought>", re.DOTALL)


class OpenAICompatGenerator:
    def __init__(self, api_key: str, model: str, base_url: str,
                 *, max_retries: int = 5, timeout: float = 60.0,
                 default_headers: dict | None = None) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self._max_retries = max_retries
        self._timeout = timeout
        self._default_headers = default_headers
        self._client = None

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _get_client(self):
        if self._client is None:
            from openai import OpenAI
            self._client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                max_retries=self._max_retries,
                timeout=self._timeout,
                default_headers=self._default_headers,
            )
        return self._client

    def complete(self, system: str, user: str, *, temperature: float = 0.2,
                 max_tokens: int = 1024) -> str:
        if not self.configured:
            return ""
        kwargs = dict(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        # Disable Qwen-style thinking (vLLM chat_template_kwargs): reasoning
        # burns the token budget and can leave content empty → blank remarks.
        # Backends that reject the extra field get one plain retry.
        try:
            resp = self._get_client().chat.completions.create(
                **kwargs,
                extra_body={"chat_template_kwargs": {"enable_thinking": False}},
            )
        except Exception:
            resp = self._get_client().chat.completions.create(**kwargs)
        raw = resp.choices[0].message.content or ""
        # Strip reasoning blocks some models emit before the answer.
        return _THINK_RE.sub("", raw).strip()
