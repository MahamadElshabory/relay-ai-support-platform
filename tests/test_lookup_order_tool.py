
import json

import pytest
from pydantic import ValidationError

from app.api.dependencies import TenantContext
from app.db.session import get_db
from app.models.order import Order
from app.models.ticket import Ticket
from app.services.agent.tools.lookup_order import (
    LookupOrderArgs,
    build_lookup_order_tool,
)
from tests.conftest import user
from tests.helpers import ticket


def test_lookup_order_is_tenant_safe(client):
    headers_a = user(client, "order-a")
    headers_b = user(client, "order-b")

    ticket_a = ticket(client, headers_a)
    ticket_b = ticket(client, headers_b)

    db_generator = client.app.dependency_overrides[get_db]()
    db = next(db_generator)

    try:
        tenant_a = db.get(Ticket, ticket_a).tenant_id
        tenant_b = db.get(Ticket, ticket_b).tenant_id

        db.add_all([
            Order(
                tenant_id=tenant_a,
                order_number="123",
                status="shipped",
            ),
            Order(
                tenant_id=tenant_b,
                order_number="123",
                status="processing",
            ),
            Order(
                tenant_id=tenant_b,
                order_number="999",
                status="delivered",
            ),
        ])
        db.commit()

        tool_a = build_lookup_order_tool(
            ctx=TenantContext(
                tenant_id=tenant_a,
                user_id="user-a",
            ),
            db=db,
        )

        tool_b = build_lookup_order_tool(
            ctx=TenantContext(
                tenant_id=tenant_b,
                user_id="user-b",
            ),
            db=db,
        )

        args = LookupOrderArgs(order_id="123")

        result_a = json.loads(tool_a.execute(args))
        result_b = json.loads(tool_b.execute(args))

        assert result_a["status"] == "shipped"
        assert result_b["status"] == "processing"

        # Order 999 belongs only to Tenant B.
        foreign_result = json.loads(
            tool_a.execute(LookupOrderArgs(order_id="999"))
        )

        assert foreign_result == {
            "error": "order_not_found"
        }

    finally:
        db_generator.close()


def test_llm_cannot_override_order_tenant():
    with pytest.raises(ValidationError):
        LookupOrderArgs.model_validate({
            "order_id": "123",
            "tenant_id": "another-tenant",
        })
