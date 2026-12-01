"""Google Gemini provider — raw HTTPS streaming (no `google-generativeai` SDK)."""

from __future__ import annotations
from typing import Iterator, List, Optional
from ai.provider import AIProvider, AIMessage
from ai._http import stream_sse_post
from utils.credentials import get_api_key


class GeminiProvider(AIProvider):
    def __init__(self, model: str = "gemini-1.5-flash"):
        super().__init__(model)

    def stream_chat(self, messages: List[AIMessage], system_prompt: str = "") -> Iterator[str]:
        api_key = get_api_key("gemini")
        if not api_key:
            yield "[Error] No Gemini API key configured. Please add it in Settings."
            return

        system = system_prompt or self.get_system_prompt()

        # Gemini uses "user" / "model" roles, not "user" / "assistant".
        contents = []
        for m in messages:
            role = "model" if m.role == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": m.content}]})

        payload = {
            "contents": contents,
            "systemInstruction": {"parts": [{"text": system}]},
            "generationConfig": {"maxOutputTokens": 4096, "temperature": 0.7},
        }
        headers = {"x-goog-api-key": api_key}
        path = f"/v1beta/models/{self.model}:streamGenerateContent?alt=sse"

        def _extract(obj: dict) -> Optional[str]:
            candidates = obj.get("candidates") or []
            if not candidates:
                return None
            parts = candidates[0].get("content", {}).get("parts") or []
            if not parts:
                return None
            return parts[0].get("text")

        yield from stream_sse_post(
            "generativelanguage.googleapis.com", path, headers, payload, _extract
        )
