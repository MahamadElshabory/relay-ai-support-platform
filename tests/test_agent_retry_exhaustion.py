
import json

import httpx
import pytest

from app.api.dependencies import TenantContext
from app.db.session import get_db
from app.models.agent_audit import AgentRun, AgentStep
from app.models.ticket import Ticket

from app.services.agent.audit import AgentAuditRecorder
from app.services.agent.runner import (
    AgentRunner,
    AgentRunTimeout,
)

from tests.conftest import user
from tests.helpers import ticket


class AlwaysFailProvider:
    def __init__(self):
        self.calls = 0

    def generate(self, messages, model):
        self.calls += 1
        raise httpx.ConnectError(
            "Temporary model service failure"
        )


def test_model_retry_exhaustion(monkeypatch):
    # Avoid sleeping during tests.
    monkeypatch.setattr(
        "app.services.agent.retry.time.sleep",
        lambda seconds: None,
    )

    provider = AlwaysFailProvider()

    runner = AgentRunner(
        provider=provider,
        model="mock-model",
        tools=[],
        max_transient_retries=2,
    )

    with pytest.raises(httpx.ConnectError):
        runner.run("Hello")

    # One initial call + two retries.
    assert provider.calls == 3


def test_retry_exhaustion_is_audited(client, monkeypatch):
    monkeypatch.setattr(
        "app.services.agent.retry.time.sleep",
        lambda seconds: None,
    )

    headers = user(client, "retry-audit")
    ticket_id = ticket(client, headers)

    db_generator = client.app.dependency_overrides[get_db]()
    db = next(db_generator)

    try:
        tenant_id = db.get(Ticket, ticket_id).tenant_id

        ctx = TenantContext(
            tenant_id=tenant_id,
            user_id="test-user",
        )

        audit = AgentAuditRecorder(
            db=db,
            ctx=ctx,
        )

        provider = AlwaysFailProvider()

        runner = AgentRunner(
            provider=provider,
            model="mock-model",
            tools=[],
            max_transient_retries=1,
            audit=audit,
        )

        with pytest.raises(httpx.ConnectError):
            runner.run("Check my order")

        assert provider.calls == 2

        run = db.get(AgentRun, audit.run_id)

        assert run.status == "failed"
        assert run.final_answer is None
        assert run.finished_at is not None

        steps = (
            db.query(AgentStep)
            .filter(AgentStep.run_id == run.id)
            .order_by(AgentStep.step_number)
            .all()
        )

        assert len(steps) == 1
        assert steps[0].event_type == "agent_error"

        details = json.loads(steps[0].details)

        assert details["error_type"] == "ConnectError"

    finally:
        db_generator.close()


def test_deadline_prevents_additional_retries(
    monkeypatch,
):
    clock = [0.0]

    monkeypatch.setattr(
        "app.services.agent.runner.monotonic",
        lambda: clock[0],
    )

    class SlowFailingProvider:
        def __init__(self):
            self.calls = 0

        def generate(self, messages, model):
            self.calls += 1

            # Simulate a request taking two seconds.
            clock[0] += 2.0

            raise httpx.ConnectError(
                "Temporary connection failure"
            )

    provider = SlowFailingProvider()

    runner = AgentRunner(
        provider=provider,
        model="mock-model",
        tools=[],
        run_timeout_seconds=1.0,
        max_transient_retries=3,
    )

    with pytest.raises(AgentRunTimeout):
        runner.run("Hello")

    # Time budget exhausted after the first attempt.
    assert provider.calls == 1
