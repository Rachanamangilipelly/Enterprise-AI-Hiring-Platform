"""Factory selecting the active BaseLLMProvider with safe offline fallback."""

from app.ai.adapters.gemini_provider import GeminiLLMProvider
from app.ai.adapters.mock_provider import MockLLMProvider
from app.ai.base import BaseLLMProvider
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def get_llm_provider() -> BaseLLMProvider:
    """Return GeminiLLMProvider if configured with an API key, else MockLLMProvider."""
    settings = get_settings()
    if settings.llm_provider == "gemini" and settings.gemini_api_key.strip():
        return GeminiLLMProvider(
            api_key=settings.gemini_api_key.strip(),
            model=settings.gemini_model,
            embedding_model=settings.gemini_embedding_model,
        )
    if settings.llm_provider == "gemini" and not settings.gemini_api_key.strip():
        logger.warning("LLM_PROVIDER=gemini without GEMINI_API_KEY; using MockLLMProvider fallback")
    return MockLLMProvider()
