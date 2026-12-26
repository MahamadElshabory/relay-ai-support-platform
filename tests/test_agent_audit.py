
import json

from app.api.dependencies import TenantContext
from app.db.session import get_db
from app.models.agent_audit import AgentRun, AgentStep
from app.models.ticket import Ticket
from app.services.agent.audit import AgentAuditRecorder
from app.services.agent.runner import AgentRunner
from app.services.agent.tools.lookup_order import (
    build_lookup_order_tool,
)
from app.services.llm.provider import LLMResponse
from tests.conftest import user
from tests.helpers import ticket
import pytest
from app.services.agent.runner import AgentStepLimitExceeded
from app.services.agent.runner import AgentRunTimeout


class ScriptedProvider:

    def __init__(self, responses):
        self.responses = iter(responses)

    def generate(self, messages, model):
        return LLMResponse(
            text=next(self.responses),
            model=model,
        )


def test_agent_execution_is_audited(client):

    headers = user(client, "audit-user")
    ticket_id = ticket(client, headers)

    db_generator = client.app.dependency_overrides[get_db]()
    db = next(db_generator)

    try:
        tenant_id = db.get(Ticket, ticket_id).tenant_id

        ctx = TenantContext(
            tenant_id=tenant_id,
            user_id="test-user",
        )

        provider = ScriptedProvider([
            json.dumps({
                "action": "tool_call",
                "tool": "lookup_order",
                "arguments": {"order_id": "123"},
            }),
            json.dumps({
                "action": "final_answer",
                "answer": "Order 123 was not found.",
            }),
        ])

        audit = AgentAuditRecorder(db=db, ctx=ctx)

        runner = AgentRunner(
            provider=provider,
            model="mock-model",
            tools=[
                build_lookup_order_tool(ctx=ctx, db=db)
            ],
            max_steps=3,
            audit=audit,
        )

        answer = runner.run("Where is order 123?")

        assert answer == "Order 123 was not found."

        run = db.get(AgentRun, audit.run_id)

        assert run is not None
        assert run.status == "completed"
        assert run.tenant_id == tenant_id
        assert run.final_answer == answer
        assert run.finished_at is not None

        steps = (
            db.query(AgentStep)
            .filter(AgentStep.run_id == run.id)
            .order_by(AgentStep.step_number)
            .all()
        )

        assert [step.event_type for step in steps] == [
            "model_decision",
            "tool_result",
            "model_decision",
        ]

        assert [step.step_number for step in steps] == [
            1, 2, 3
        ]

        assert steps[1].tool_name == "lookup_order"

        result = json.loads(steps[1].details)
        assert "order_not_found" in result["result"]

    finally:
        db_generator.close()



@pytest.mark.parametrize(
    "decision,max_steps,expected_error,expected_events",
    [
        (
            {
                "action": "tool_call",
                "tool": "unknown_tool",
                "arguments": {},
            },
            3,
            ValueError,
            ["model_decision", "agent_error"],
        ),
        (
            {
                "action": "tool_call",
                "tool": "lookup_order",
                "arguments": {"order_id": "123"},
            },
            1,
            AgentStepLimitExceeded,
            [
                "model_decision",
                "tool_result",
                "agent_error",
            ],
        ),
    ],
)
def test_failed_agent_run_is_audited(
    client,
    decision,
    max_steps,
    expected_error,
    expected_events,
):
    headers = user(client, "audit-failure")
    ticket_id = ticket(client, headers)

    db_generator = client.app.dependency_overrides[get_db]()
    db = next(db_generator)

    try:
        tenant_id = db.get(Ticket, ticket_id).tenant_id

        ctx = TenantContext(
            tenant_id=tenant_id,
            user_id="test-user",
        )

        audit = AgentAuditRecorder(db=db, ctx=ctx)

        provider = ScriptedProvider([
            json.dumps(decision),
        ])

        runner = AgentRunner(
            provider=provider,
            model="mock-model",
            tools=[
                build_lookup_order_tool(
                    ctx=ctx,
                    db=db,
                )
            ],
            max_steps=max_steps,
            audit=audit,
        )

        with pytest.raises(expected_error):
            runner.run("Where is my order?")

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

        assert [s.event_type for s in steps] == (
            expected_events
        )

        error_details = json.loads(steps[-1].details)

        assert error_details["error_type"] == (
            expected_error.__name__
        )

    finally:
        db_generator.close()


def test_agent_timeout_is_audited(client, monkeypatch):
    clock = [0.0]

    # Simulate elapsed time without sleeping.
    monkeypatch.setattr(
        "app.services.agent.runner.monotonic",
        lambda: clock[0],
    )

    class SlowProvider:
        def generate(self, messages, model):
            # Model takes 2 simulated seconds.
            clock[0] += 2.0

            return LLMResponse(
                text=json.dumps({
                    "action": "final_answer",
                    "answer": "Your order has shipped.",
                }),
                model=model,
            )

    headers = user(client, "audit-timeout")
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

        runner = AgentRunner(
            provider=SlowProvider(),
            model="mock-model",
            tools=[],
            max_steps=3,
            run_timeout_seconds=1.0,
            audit=audit,
        )

        # The agent must reject the late answer.
        with pytest.raises(AgentRunTimeout):
            runner.run("Where is my order?")

        run = db.get(AgentRun, audit.run_id)

        assert run is not None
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

        error_details = json.loads(steps[0].details)

        assert error_details["error_type"] == (
            "AgentRunTimeout"
        )

    finally:
        db_generator.close()
