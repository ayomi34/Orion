"""AI provider abstraction layer with async streaming support."""

from __future__ import annotations
import asyncio
from typing import AsyncIterator, List, Dict, Any, Optional
from utils.credentials import get_api_key
from core.config import Config


class AIMessage:
    def __init__(self, role: str, content: str):
        self.role = role
        self.content = content

    def to_dict(self) -> Dict[str, str]:
        return {"role": self.role, "content": self.content}


class AIProvider:
    """Base class for AI providers."""

    def __init__(self, model: str):
        self.model = model
        self.config = Config()

    async def stream_chat(
        self,
        messages: List[AIMessage],
        system_prompt: str = "",
    ) -> AsyncIterator[str]:
        raise NotImplementedError

    async def chat(
        self,
        messages: List[AIMessage],
        system_prompt: str = "",
    ) -> str:
        chunks = []
        async for chunk in self.stream_chat(messages, system_prompt):
            chunks.append(chunk)
        return "".join(chunks)

    @staticmethod
    def get_system_prompt() -> str:
        name = Config().get("assistant_name", "Orion")
        return (
            f"You are {name}, an intelligent AI assistant running on the user's desktop. "
            "You are helpful, concise, and professional. "
            "You can assist with writing, coding, analysis, research, and general questions. "
            "When providing code, use proper markdown code blocks. "
            "Keep responses focused and actionable."
        )


def build_provider() -> AIProvider:
    cfg = Config()
    provider_name = cfg.get("ai_provider", "openai")
    model = cfg.get("ai_model", "gpt-4o-mini")

    if provider_name == "openai":
        from ai.openai_provider import OpenAIProvider
        return OpenAIProvider(model=model)
    elif provider_name == "gemini":
        from ai.gemini_provider import GeminiProvider
        return GeminiProvider(model=model)
    elif provider_name == "openrouter":
        from ai.openrouter_provider import OpenRouterProvider
        return OpenRouterProvider(model=model)
    else:
        from ai.openai_provider import OpenAIProvider
        return OpenAIProvider(model=model)
