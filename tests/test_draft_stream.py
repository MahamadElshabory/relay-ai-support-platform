
from fastapi.testclient import TestClient

from app.main import app
from app.api.dependencies import get_tenant_context
from app.core.config import Settings
from app.services.llm.runtime import get_llm_executor
from app.services.llm.fallback import FallbackExecutor
from app.services.llm.mock_provider import MockLLMProvider
from app.api.dependencies import TenantContext
from app.services.llm.usage_meter import get_usage_recorder


def test_stream_draft_with_mock():

    settings = Settings(
        llm_max_attempts=1,
    )

    mock_provider = MockLLMProvider(
        "Hello from Relay!"
    )

    mock_executor = FallbackExecutor(
        provider=mock_provider,
        settings=settings,
    )

    # Replace real dependencies for this test only.
    app.dependency_overrides[get_tenant_context] = (
        lambda: TenantContext(
            tenant_id="test-tenant",
            user_id="test-user",
        )
    )

    app.dependency_overrides[get_llm_executor] = (
        lambda: mock_executor
    )
    
    app.dependency_overrides[get_usage_recorder] = (
        lambda: (lambda **usage: None)
    )

    try:
        with TestClient(app) as client:

            response = client.post(
                "/drafts/stream",
                json={
                    "customer_message": (
                        "My order arrived damaged."
                    )
                },
            )

            assert response.status_code == 200

            assert "text/event-stream" in (
                response.headers["content-type"]
            )

            assert "event: chunk" in response.text

            assert "Hello from Relay!" == "".join(
                __import__("json").loads(
                    event.split("data: ", 1)[1]
                )["text"]
                for event in response.text.split("\n\n")
                if event.startswith("event: chunk")
            )

            assert "event: done" in response.text

    finally:
        # Restore the real dependencies.
        app.dependency_overrides.pop(
            get_tenant_context, None
        )
        app.dependency_overrides.pop(
            get_llm_executor, None
        )
        
        app.dependency_overrides.pop(get_usage_recorder, None)
