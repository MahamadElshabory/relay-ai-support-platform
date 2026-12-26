
import json
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.api.dependencies import TenantContext
from app.db.session import get_db
from app.models.approval_request import ApprovalRequest
from app.models.order import Order
from app.models.ticket import Ticket
from app.services.agent.tools.issue_refund import (
    IssueRefundArgs,
    build_issue_refund_tool,
)

from tests.conftest import user
from tests.helpers import ticket


def test_refund_creates_pending_approval(client):
    headers = user(client, "refund-approval")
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
            user_id="test-user",
        )

        tool = build_issue_refund_tool(
            ctx=ctx,
            db=db,
        )

        result = json.loads(
            tool.execute(
                IssueRefundArgs(
                    order_id="123",
                    amount="50.00",
                    currency="USD",
                    reason="Customer returned the product",
                )
            )
        )

        assert result["status"] == (
            "requires_human_approval"
        )
        assert result["approval_request_created"] is True
        assert result["refund_issued"] is False

        approval_id = result["approval_request_id"]

        approval = db.get(
            ApprovalRequest,
            approval_id,
        )

        assert approval is not None
        assert approval.tenant_id == tenant_id
        assert approval.order_id == order.id
        assert approval.requested_by_user_id == "test-user"

        assert approval.amount == Decimal("50.00")
        assert approval.currency == "USD"
        assert approval.status == "pending"

        assert approval.decided_at is None
        assert approval.decided_by_user_id is None
        assert approval.executed_at is None

        # The order remains unchanged.
        db.refresh(order)
        assert order.status == "delivered"

    finally:
        db_generator.close()


def test_refund_cannot_access_foreign_tenant_order(client):
    headers_a = user(client, "refund-tenant-a")
    headers_b = user(client, "refund-tenant-b")

    ticket_a = ticket(client, headers_a)
    ticket_b = ticket(client, headers_b)

    db_generator = client.app.dependency_overrides[get_db]()
    db = next(db_generator)

    try:
        tenant_a = db.get(Ticket, ticket_a).tenant_id
        tenant_b = db.get(Ticket, ticket_b).tenant_id

        # The order belongs only to tenant B.
        db.add(
            Order(
                tenant_id=tenant_b,
                order_number="999",
                status="delivered",
            )
        )
        db.commit()

        ctx_a = TenantContext(
            tenant_id=tenant_a,
            user_id="user-a",
        )

        tool_a = build_issue_refund_tool(
            ctx=ctx_a,
            db=db,
        )

        result = json.loads(
            tool_a.execute(
                IssueRefundArgs(
                    order_id="999",
                    amount="50.00",
                    currency="USD",
                    reason="Returned product",
                )
            )
        )

        assert result["error"] == "order_not_found"
        assert result["refund_issued"] is False
        assert result["approval_request_created"] is False

        approvals = db.query(ApprovalRequest).all()
        assert approvals == []

    finally:
        db_generator.close()


def test_negative_refund_is_rejected():
    with pytest.raises(ValidationError):
        IssueRefundArgs(
            order_id="123",
            amount="-50",
            currency="USD",
            reason="Returned product",
        )


def test_invalid_currency_is_rejected():
    with pytest.raises(ValidationError):
        IssueRefundArgs(
            order_id="123",
            amount="50",
            currency="usd",
            reason="Returned product",
        )


def test_llm_cannot_override_tenant_or_approval():
    with pytest.raises(ValidationError):
        IssueRefundArgs.model_validate({
            "order_id": "123",
            "amount": "50",
            "currency": "USD",
            "reason": "Returned product",
            "tenant_id": "another-tenant",
            "skip_approval": True,
        })
