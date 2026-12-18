
from app.core.config import Settings
from app.services.llm.ollama_provider import OllamaProvider


def test_ollama_uses_configured_timeouts(monkeypatch):

    settings = Settings(
        ollama_url="http://localhost:11434",
        llm_timeout_seconds=120.0,
        llm_connect_timeout_seconds=3.0,
    )

    monkeypatch.setattr(
        "app.services.llm.ollama_provider.get_settings",
        lambda: settings,
    )

    provider = OllamaProvider()

    try:
        assert provider.client.timeout.read == 120.0
        assert provider.client.timeout.write == 120.0
        assert provider.client.timeout.connect == 3.0
        assert provider.client.timeout.pool == 120.0

    finally:
        provider.close()


def test_ollama_allows_custom_timeout(monkeypatch):

    settings = Settings(
        llm_timeout_seconds=240.0,
        llm_connect_timeout_seconds=5.0,
    )

    monkeypatch.setattr(
        "app.services.llm.ollama_provider.get_settings",
        lambda: settings,
    )

    provider = OllamaProvider(timeout=60.0)

    try:
        assert provider.client.timeout.read == 60.0
        assert provider.client.timeout.connect == 5.0

    finally:
        provider.close()
