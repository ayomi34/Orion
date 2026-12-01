"""AI provider abstraction layer — synchronous generator streaming (stdlib only).

No asyncio: `http.client` streaming is inherently blocking, and the UI layer
already runs every provider call off the main thread (see StreamWorker in
ui/chat_window.py), so a plain generator is simpler and dependency-free.
"""

from __future__ import annotations
from typing import Dict, Iterator, List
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

    def stream_chat(self, messages: List[AIMessage], system_prompt: str = "") -> Iterator[str]:
        raise NotImplementedError

    def chat(self, messages: List[AIMessage], system_prompt: str = "") -> str:
        return "".join(self.stream_chat(messages, system_prompt))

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
