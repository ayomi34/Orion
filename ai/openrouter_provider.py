"""OpenRouter provider — access 100+ models via unified API."""

from __future__ import annotations
from typing import AsyncIterator, List
from ai.provider import AIProvider, AIMessage
from utils.credentials import get_api_key


class OpenRouterProvider(AIProvider):
    BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(self, model: str = "openai/gpt-4o-mini"):
        super().__init__(model)

    async def stream_chat(
        self,
        messages: List[AIMessage],
        system_prompt: str = "",
    ) -> AsyncIterator[str]:
        try:
            from openai import AsyncOpenAI
        except ImportError:
            yield "[Error] openai package not installed."
            return

        api_key = get_api_key("openrouter")
        if not api_key:
            yield "[Error] No OpenRouter API key configured. Please add it in Settings."
            return

        client = AsyncOpenAI(
            api_key=api_key,
            base_url=self.BASE_URL,
        )
        system = system_prompt or self.get_system_prompt()
        payload = [{"role": "system", "content": system}] + [m.to_dict() for m in messages]

        try:
            stream = await client.chat.completions.create(
                model=self.model,
                messages=payload,
                stream=True,
                max_tokens=4096,
                extra_headers={
                    "HTTP-Referer": "https://ai-assistant-desktop",
                    "X-Title": "AI Desktop Assistant",
                },
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
        except Exception as e:
            yield f"[Error] {str(e)}"
