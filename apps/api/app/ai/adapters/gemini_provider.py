"""Google Gemini adapter implementing BaseLLMProvider Protocol."""

from collections.abc import AsyncIterator
from typing import TypeVar

from pydantic import BaseModel

from app.ai.adapters.mock_provider import _deterministic_embedding
from app.ai.base import EmbeddingResponse, LLMMessage, LLMResponse
from app.core.logging import get_logger
from app.core.metrics import metrics_registry

T = TypeVar("T", bound=BaseModel)
logger = get_logger(__name__)


class GeminiLLMProvider:
    """Production Gemini API adapter with structured Pydantic outputs and embeddings."""

    provider_name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-2.5-flash",
        embedding_model: str = "text-embedding-004",
    ) -> None:
        from google import genai  # lazy import so offline tests never require live SDK network

        self.client = genai.Client(api_key=api_key)
        self.model = model
        self.embedding_model = embedding_model

    @staticmethod
    def _format_messages(messages: list[LLMMessage]) -> tuple[str | None, str]:
        system_parts = [m.content for m in messages if m.role == "system"]
        convo_parts = [f"{m.role.upper()}: {m.content}" for m in messages if m.role != "system"]
        return ("\n".join(system_parts) if system_parts else None), "\n\n".join(convo_parts)

    async def generate_text(
        self,
        messages: list[LLMMessage],
        temperature: float = 0.2,
    ) -> LLMResponse:
        from google.genai import types

        system_inst, prompt = self._format_messages(messages)
        config = types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=system_inst,
        )
        resp = await self.client.aio.models.generate_content(
            model=self.model,
            contents=prompt,
            config=config,
        )
        text = resp.text or ""
        usage = getattr(resp, "usage_metadata", None)
        tokens = int(getattr(usage, "total_token_count", 0) or 0)
        metrics_registry.record_llm(self.provider_name, tokens)
        return LLMResponse(
            text=text, model=self.model, provider=self.provider_name, tokens_used=tokens
        )

    async def generate_structured(
        self,
        messages: list[LLMMessage],
        response_schema: type[T],
        temperature: float = 0.1,
    ) -> T:
        from google.genai import types

        system_inst, prompt = self._format_messages(messages)
        config = types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=system_inst,
            response_mime_type="application/json",
            response_schema=response_schema,
        )
        resp = await self.client.aio.models.generate_content(
            model=self.model,
            contents=prompt,
            config=config,
        )
        usage = getattr(resp, "usage_metadata", None)
        metrics_registry.record_llm(
            self.provider_name, int(getattr(usage, "total_token_count", 0) or 0)
        )
        return response_schema.model_validate_json(resp.text or "{}")

    async def stream_text(
        self,
        messages: list[LLMMessage],
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        from google.genai import types

        system_inst, prompt = self._format_messages(messages)
        config = types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=system_inst,
        )
        async for chunk in await self.client.aio.models.generate_content_stream(
            model=self.model,
            contents=prompt,
            config=config,
        ):
            if chunk.text:
                yield chunk.text

    async def embed(self, text: str, dim: int = 768) -> EmbeddingResponse:
        try:
            resp = await self.client.aio.models.embed_content(
                model=self.embedding_model,
                contents=text,
            )
            values = list(resp.embeddings[0].values)[:dim]
            return EmbeddingResponse(
                vector=values,
                model=self.embedding_model,
                provider=self.provider_name,
            )
        except Exception as exc:
            logger.warning("Gemini embed failed, falling back to deterministic vector: %s", exc)
            return EmbeddingResponse(
                vector=_deterministic_embedding(text, dim=dim),
                model="fallback-local-embed",
                provider=self.provider_name,
            )

    async def embed_batch(self, texts: list[str], dim: int = 768) -> list[EmbeddingResponse]:
        return [await self.embed(t, dim=dim) for t in texts]
