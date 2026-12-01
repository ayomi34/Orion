"""OpenRouter provider — access 100+ models via unified API (no `openai` SDK)."""

from __future__ import annotations
from typing import Iterator, List, Optional
from ai.provider import AIProvider, AIMessage
from ai._http import stream_sse_post
from utils.credentials import get_api_key


class OpenRouterProvider(AIProvider):
    def __init__(self, model: str = "openai/gpt-4o-mini"):
        super().__init__(model)

    def stream_chat(self, messages: List[AIMessage], system_prompt: str = "") -> Iterator[str]:
        api_key = get_api_key("openrouter")
        if not api_key:
            yield "[Error] No OpenRouter API key configured. Add one with: /key openrouter"
            return

        system = system_prompt or self.get_system_prompt()
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}] + [m.to_dict() for m in messages],
            "stream": True,
            "max_tokens": 4096,
        }
        headers = {
            "Authorization": f"Bearer {api_key}",
            "HTTP-Referer": "https://orion.local",
            "X-Title": "Orion",
        }

        def _extract(obj: dict) -> Optional[str]:
            choices = obj.get("choices") or []
            if not choices:
                return None
            return choices[0].get("delta", {}).get("content")

        yield from stream_sse_post("openrouter.ai", "/api/v1/chat/completions", headers, payload, _extract)
