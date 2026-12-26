
import json
from decimal import Decimal

from app.api.dependencies import TenantContext
from app.db.session import get_db
from app.models.agent_audit import AgentRun, AgentStep
from app.models.approval_request import ApprovalRequest
from app.models.order import Order
from app.models.simulated_refund import SimulatedRefund
from app.models.ticket import Ticket

from app.services.agent.audit import AgentAuditRecorder
from app.services.agent.permissions import ToolPermissionPolicy
from app.services.agent.runner import AgentRunner
from app.services.agent.tools.issue_refund import (
    build_issue_refund_tool,
)
from app.services.llm.provider import LLMResponse

from tests.conftest import user
from tests.helpers import ticket


class ScriptedProvider:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def generate(self, messages, model):
        self.calls.append(list(messages))

        return LLMResponse(
            text=next(self.responses),
            model=model,
        )


def test_agent_creates_refund_approval_without_execution(client):
    headers = user(client, "agent-refund-integration")
    ticket_id = ticket(client, headers)

    db_generator = client.app.dependency_overrides[get_db]()
    db = next(db_generator)

    try:
        tenant_id = db.get(Ticket, ticket_id).tenant_id

        order = Order(
            tenant_id=tenant_id,
            order_number="123",
            status="delivered",
        )

        db.add(order)
        db.commit()

        ctx = TenantContext(
            tenant_id=tenant_id,
            user_id="agent-requester",
        )

        provider = ScriptedProvider([
            json.dumps({
                "action": "tool_call",
                "tool": "issue_refund",
                "arguments": {
                    "order_id": "123",
                    "amount": "50.00",
                    "currency": "USD",
                    "reason": "Customer returned the product",
                },
            }),
            json.dumps({
                "action": "final_answer",
                "answer": (
                    "Your refund request is pending "
                    "human approval. No refund was issued."
                ),
            }),
        ])

        audit = AgentAuditRecorder(
            db=db,
            ctx=ctx,
        )

        runner = AgentRunner(
            provider=provider,
            model="mock-model",
            tools=[
                build_issue_refund_tool(
                    ctx=ctx,
                    db=db,
                )
            ],
            permissions=ToolPermissionPolicy(
                allowed_tools=frozenset({
                    "issue_refund",
                })
            ),
            audit=audit,
            max_steps=3,
        )

        answer = runner.run(
            "Please request a $50 refund for order 123."
        )

        # The agent must not claim execution.
        assert "pending human approval" in answer
        assert "No refund was issued" in answer

        # Exactly one approval request exists.
        approvals = db.query(ApprovalRequest).all()

        assert len(approvals) == 1

        approval = approvals[0]

        assert approval.tenant_id == tenant_id
        assert approval.order_id == order.id
        assert approval.requested_by_user_id == (
            "agent-requester"
        )
        assert approval.amount == Decimal("50.00")
        assert approval.status == "pending"
        assert approval.decided_at is None
        assert approval.executed_at is None

        # No simulated refund was executed.
        assert db.query(SimulatedRefund).count() == 0

        # The original order remains unchanged.
        db.refresh(order)
        assert order.status == "delivered"

        # The agent execution was audited.
        run = db.get(AgentRun, audit.run_id)

        assert run.status == "completed"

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

        assert steps[1].tool_name == "issue_refund"

        # The model received the persisted result.
        assert "approval_request_id" in (
            provider.calls[1][-1]["content"]
        )

    finally:
        db_generator.close()
