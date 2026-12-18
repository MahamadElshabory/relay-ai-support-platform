
import json

import pytest
from sqlalchemy import delete

from app.main import app
from app.db.session import get_db
from app.models import TicketMessage
from app.core.config import Settings
from app.services.llm.fallback import FallbackExecutor
from app.services.llm.mock_provider import MockLLMProvider
from app.services.llm.runtime import get_llm_executor

from tests.conftest import user
from app.services.llm.usage_meter import get_usage_recorder
from app.services.llm.prompts import load_support_prompt




class RecordingMockProvider(MockLLMProvider):
    """
    A fake AI model that also records the prompt
    passed to it.
    """

    def __init__(self):
        super().__init__("Draft response from mock!")
        self.last_messages = None

    def stream(self, messages, model):
        self.last_messages = messages
        yield from super().stream(messages, model)



@pytest.fixture
def mock_executor():
    provider = RecordingMockProvider()

    executor = FallbackExecutor(
        provider=provider,
        settings=Settings(llm_max_attempts=1),
    )

    # Replace Ollama with a mock.
    app.dependency_overrides[get_llm_executor] = (
        lambda: executor
    )

    # Prevent this isolated API test from writing
    # usage records to the real PostgreSQL database.
    app.dependency_overrides[get_usage_recorder] = (
        lambda: (lambda **usage: None)
    )

    yield provider

    # Clean up both overrides after the test.
    app.dependency_overrides.pop(
        get_llm_executor, None
    )

    app.dependency_overrides.pop(
        get_usage_recorder, None
    )



def create_ticket(client, headers):
    response = client.post(
        "/tickets",
        headers=headers,
        json={
            "subject": "Damaged package",
            "message": "My package arrived damaged.",
        },
    )

    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_stream_own_ticket(client, mock_executor):
    a = user(client, "streama")
    ticket_id = create_ticket(client, a)

    response = client.post(
        f"/drafts/tickets/{ticket_id}/stream",
        headers=a,
    )

    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    assert "event: done" in response.text
    assert mock_executor.last_messages[0]["content"] == (
        load_support_prompt("v1").content
    )

    # Reconstruct the response from SSE chunks.
    chunks = []

    for event in response.text.split("\n\n"):
        if event.startswith("event: chunk"):
            data = event.split("data: ", 1)[1]
            chunks.append(json.loads(data)["text"])

    assert "".join(chunks) == "Draft response from mock!"

    # Verify we actually passed the stored ticket message
    # to the AI provider.
    assert mock_executor.last_messages is not None

    prompt = mock_executor.last_messages[-1]["content"]

    assert "Damaged package" in prompt
    assert "My package arrived damaged." in prompt


def test_cannot_stream_another_tenants_ticket(
    client, mock_executor
):
    a = user(client, "streama")
    b = user(client, "streamb")

    ticket_id = create_ticket(client, b)

    response = client.post(
        f"/drafts/tickets/{ticket_id}/stream",
        headers=a,
    )

    assert response.status_code == 404

    # Unauthorized requests must never reach the model.
    assert mock_executor.last_messages is None


def test_stream_nonexistent_ticket(client, mock_executor):
    a = user(client, "streama")

    response = client.post(
        "/drafts/tickets/does-not-exist/stream",
        headers=a,
    )

    assert response.status_code == 404
    assert mock_executor.last_messages is None


def test_stream_ticket_without_messages(
    client, mock_executor
):
    a = user(client, "streama")
    ticket_id = create_ticket(client, a)

    # Reuse the existing SQLite test database.
    session_generator = app.dependency_overrides[get_db]()
    db = next(session_generator)

    try:
        db.execute(
            delete(TicketMessage).where(
                TicketMessage.ticket_id == ticket_id
            )
        )
        db.commit()
    finally:
        session_generator.close()

    response = client.post(
        f"/drafts/tickets/{ticket_id}/stream",
        headers=a,
    )

    assert response.status_code == 422
    assert mock_executor.last_messages is None


def test_stream_requires_authentication(
    client, mock_executor
):
    response = client.post(
        "/drafts/tickets/any-ticket-id/stream"
    )

    assert response.status_code in (401, 403)
    assert mock_executor.last_messages is None
