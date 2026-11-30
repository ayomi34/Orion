"""Google Gemini provider implementation."""

from __future__ import annotations
from typing import AsyncIterator, List
import asyncio
from ai.provider import AIProvider, AIMessage
from utils.credentials import get_api_key


class GeminiProvider(AIProvider):
    def __init__(self, model: str = "gemini-1.5-flash"):
        super().__init__(model)

    async def stream_chat(
        self,
        messages: List[AIMessage],
        system_prompt: str = "",
    ) -> AsyncIterator[str]:
        try:
            import google.generativeai as genai
        except ImportError:
            yield "[Error] google-generativeai package not installed."
            return

        api_key = get_api_key("gemini")
        if not api_key:
            yield "[Error] No Gemini API key configured. Please add it in Settings."
            return

        genai.configure(api_key=api_key)
        system = system_prompt or self.get_system_prompt()

        # Convert messages to Gemini format
        history = []
        for m in messages[:-1]:
            role = "user" if m.role == "user" else "model"
            history.append({"role": role, "parts": [m.content]})

        last_message = messages[-1].content if messages else ""

        try:
            model = genai.GenerativeModel(
                model_name=self.model,
                system_instruction=system,
            )
            chat = model.start_chat(history=history)

            # Run in thread to avoid blocking
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: chat.send_message(last_message, stream=True)
            )
            for chunk in response:
                if chunk.text:
                    yield chunk.text
        except Exception as e:
            err = str(e)
            if "api key" in err.lower() or "authentication" in err.lower():
                yield "[Error] Invalid Gemini API key."
            elif "quota" in err.lower():
                yield "[Error] Gemini quota exceeded."
            else:
                yield f"[Error] {err}"
