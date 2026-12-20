
import json

import pytest
from pydantic import ValidationError

from app.services.agent.tools.issue_refund import (
    IssueRefundArgs,
    build_issue_refund_tool,
)


def test_refund_requires_approval():
    tool = build_issue_refund_tool()

    args = IssueRefundArgs(
        order_id="123",
        amount="150.00",
        currency="USD",
        reason="Customer returned the product",
    )

    result = json.loads(tool.execute(args))

    assert result["status"] == "requires_human_approval"
    assert result["refund_issued"] is False
    assert result["approval_request_created"] is False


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
