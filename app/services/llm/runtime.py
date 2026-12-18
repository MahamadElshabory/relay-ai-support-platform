
from functools import lru_cache

from app.core.config import get_settings
from app.services.llm.fallback import FallbackExecutor
from app.services.llm.ollama_provider import OllamaProvider


@lru_cache(maxsize=1)
def get_llm_executor() -> FallbackExecutor:
    settings = get_settings()

    provider = OllamaProvider(
        base_url=settings.ollama_url,
    )

    return FallbackExecutor(
        provider=provider,
        settings=settings,
    )
