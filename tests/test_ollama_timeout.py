
from app.core.config import Settings
from app.services.llm.ollama_provider import OllamaProvider
import httpx
from time import monotonic
from app.services.agent.deadline import (
    set_deadline,
    reset_deadline,
)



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

def test_ollama_generate_respects_agent_deadline():
    captured_timeouts = []

    def handler(request: httpx.Request):
        captured_timeouts.append(
            request.extensions["timeout"]
        )

        return httpx.Response(
            200,
            json={
                "model": "mock-model",
                "message": {
                    "content": "Hello"
                },
            },
        )

    transport = httpx.MockTransport(handler)

    with httpx.Client(
        base_url="http://localhost:11434",
        transport=transport,
        timeout=httpx.Timeout(
            120.0,
            connect=3.0,
        ),
    ) as client:

        provider = OllamaProvider(client=client)

        token = set_deadline(
            monotonic() + 5.0
        )

        try:
            result = provider.generate(
                messages=[
                    {
                        "role": "user",
                        "content": "Hello",
                    }
                ],
                model="mock-model",
            )
        finally:
            reset_deadline(token)

    assert result.text == "Hello"
    assert len(captured_timeouts) == 1

    timeout = captured_timeouts[0]

    assert 0 < timeout["read"] <= 5.0
    assert 0 < timeout["write"] <= 5.0
    assert 0 < timeout["pool"] <= 5.0

    # Preserves the shorter configured
    # connection timeout.
    assert timeout["connect"] == 3.0