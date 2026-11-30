"""OpenAI provider implementation."""

from __future__ import annotations
from typing import AsyncIterator, List
from ai.provider import AIProvider, AIMessage
from utils.credentials import get_api_key


class OpenAIProvider(AIProvider):
    def __init__(self, model: str = "gpt-4o-mini"):
        super().__init__(model)

    async def stream_chat(
        self,
        messages: List[AIMessage],
        system_prompt: str = "",
    ) -> AsyncIterator[str]:
        try:
            from openai import AsyncOpenAI
        except ImportError:
            yield "[Error] openai package not installed. Run: pip install openai"
            return

        api_key = get_api_key("openai")
        if not api_key:
            yield "[Error] No OpenAI API key configured. Please add it in Settings."
            return

        client = AsyncOpenAI(api_key=api_key)
        system = system_prompt or self.get_system_prompt()
        payload = [{"role": "system", "content": system}] + [m.to_dict() for m in messages]

        try:
            stream = await client.chat.completions.create(
                model=self.model,
                messages=payload,
                stream=True,
                max_tokens=4096,
                temperature=0.7,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
        except Exception as e:
            err = str(e)
            if "authentication" in err.lower() or "api key" in err.lower():
                yield "[Error] Invalid OpenAI API key. Please check your settings."
            elif "rate limit" in err.lower():
                yield "[Error] Rate limit reached. Please wait a moment and try again."
            elif "timeout" in err.lower():
                yield "[Error] Request timed out. Please check your internet connection."
            else:
                yield f"[Error] {err}"
