"""LLM access behind an interface so it can be faked in tests."""

import asyncio
import logging
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from app.config import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ChatTurn:
    role: Literal["system", "user", "assistant"]
    content: str


class LLMError(Exception):
    """Any failure talking to the model. Safe to turn into a generic user-facing error."""


class LLMClient(ABC):
    @abstractmethod
    def stream(self, messages: Sequence[ChatTurn]) -> AsyncIterator[str]:
        """Yield the reply as text chunks. Implementations are async generators.

        `messages` may start with system turns, followed by user/assistant history.
        Failures must surface as LLMError.
        """


class FakeLLMClient(LLMClient):
    """Deterministic client for tests and for running without an API key."""

    def __init__(
        self,
        reply: str = (
            "This is a fake reply from SENTIMI's built-in test model. No real AI was called."
        ),
        fail_after_chunks: int | None = None,
        delay_seconds: float = 0.0,
    ) -> None:
        self.reply = reply
        # None = never fail; 0 = fail before the first chunk; n = fail after n chunks.
        self.fail_after_chunks = fail_after_chunks
        self.delay_seconds = delay_seconds
        self.calls: list[list[ChatTurn]] = []

    async def stream(self, messages: Sequence[ChatTurn]) -> AsyncIterator[str]:
        self.calls.append(list(messages))
        # Split on spaces but keep them, so "".join(chunks) == reply.
        words = self.reply.split(" ")
        chunks = [w + " " for w in words[:-1]] + [words[-1]]
        for index, chunk in enumerate(chunks):
            if self.fail_after_chunks is not None and index >= self.fail_after_chunks:
                raise LLMError("fake LLM failure")
            if self.delay_seconds:
                await asyncio.sleep(self.delay_seconds)
            yield chunk
        if self.fail_after_chunks is not None and self.fail_after_chunks >= len(chunks):
            raise LLMError("fake LLM failure")


class GeminiClient(LLMClient):
    """Gemini via the google-genai SDK. The API key is only ever read on the server."""

    def __init__(self, api_key: str, model: str, client: Any = None) -> None:
        if not api_key or not model:
            raise ValueError(
                "GEMINI_API_KEY and GEMINI_MODEL are required when LLM_PROVIDER=gemini"
            )
        self._model = model
        if client is None:
            from google import genai

            client = genai.Client(api_key=api_key)
        self._client = client

    async def stream(self, messages: Sequence[ChatTurn]) -> AsyncIterator[str]:
        from google.genai import types

        system = "\n".join(m.content for m in messages if m.role == "system")
        contents = [
            # Gemini calls the assistant role "model".
            types.Content(
                role="model" if m.role == "assistant" else "user",
                parts=[types.Part(text=m.content)],
            )
            for m in messages
            if m.role != "system"
        ]
        config = types.GenerateContentConfig(system_instruction=system or None)
        try:
            response = await self._client.aio.models.generate_content_stream(
                model=self._model, contents=contents, config=config
            )
            async for chunk in response:
                if chunk.text:
                    yield chunk.text
        except Exception as exc:
            # Log the real cause server-side; callers only see a generic LLMError.
            logger.exception("gemini_stream_failed")
            raise LLMError("Gemini request failed") from exc


def build_llm_client(settings: Settings) -> LLMClient:
    if settings.llm_provider == "fake":
        return FakeLLMClient(delay_seconds=0.05)
    key = settings.gemini_api_key.get_secret_value() if settings.gemini_api_key else ""
    return GeminiClient(api_key=key, model=settings.gemini_model)
