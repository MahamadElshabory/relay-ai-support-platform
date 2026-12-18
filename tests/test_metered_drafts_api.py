
import jwt

from app.main import app
from app.core.config import Settings, get_settings
from app.services.llm.fallback import FallbackExecutor
from app.services.llm.mock_provider import MockLLMProvider
from app.services.llm.runtime import get_llm_executor
from app.services.llm.usage_meter import get_usage_recorder

from tests.conftest import user
from tests.helpers import ticket

def test_both_draft_endpoints_record_tenant_usage(client):
    events = []

    executor = FallbackExecutor(
        provider=MockLLMProvider("Hello from Relay!"),
        settings=Settings(llm_max_attempts=1),
    )

    app.dependency_overrides[get_llm_executor] = (
        lambda: executor
    )

    app.dependency_overrides[get_usage_recorder] = (
        lambda: (lambda **event: events.append(event))
    )

    try:
        headers = user(client, "metered-draft")
        ticket_id = ticket(client, headers)

        # Test draft from direct customer message.
        response1 = client.post(
            "/drafts/stream",
            headers=headers,
            json={"customer_message": "Hello"},
        )

        # Test draft from stored ticket.
        response2 = client.post(
            f"/drafts/tickets/{ticket_id}/stream",
            headers=headers,
        )

        assert response1.status_code == 200
        assert response2.status_code == 200

        assert "event: done" in response1.text
        assert "event: done" in response2.text

        # Each model call should have one usage record.
        assert len(events) == 2

        token = headers["Authorization"].split(" ", 1)[1]

        tenant_id = jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=["HS256"],
        )["tenant_id"]

        for event in events:
            assert event["tenant_id"] == tenant_id
            assert event["model"] == "gemma2:2b"
            assert event["status"] == "success"
            assert event["latency_ms"] >= 0
            assert event["prompt_version"] == "v1"
            
            # Our current streaming interface does not
            # expose final token counts.
            assert event["input_tokens"] is None
            assert event["output_tokens"] is None

    finally:
        app.dependency_overrides.pop(
            get_llm_executor, None
        )
        app.dependency_overrides.pop(
            get_usage_recorder, None
        )