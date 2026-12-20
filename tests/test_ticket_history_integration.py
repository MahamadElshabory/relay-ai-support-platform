
import json

from app.api.dependencies import TenantContext
from app.db.session import get_db
from app.models.ticket import Ticket
from app.models.ticket_message import TicketMessage
from app.services.agent.tools.get_ticket_history import (
    TicketHistoryArgs,
    build_ticket_history_tool,
)
from tests.conftest import user
from tests.helpers import ticket


def test_ticket_history_enforces_tenant_isolation(client):
    # Create two independent tenants and their tickets.
    headers_a = user(client, "history-tenant-a")
    headers_b = user(client, "history-tenant-b")

    ticket_a = ticket(client, headers_a)
    ticket_b = ticket(client, headers_b)

    # Use the isolated SQLite database from the client fixture.
    db_generator = client.app.dependency_overrides[get_db]()
    db = next(db_generator)

    try:
        tenant_a = db.get(Ticket, ticket_a).tenant_id
        tenant_b = db.get(Ticket, ticket_b).tenant_id

        db.add_all([
            TicketMessage(
                tenant_id=tenant_a,
                ticket_id=ticket_a,
                body="Private message for A",
                is_customer=True,
            ),
            TicketMessage(
                tenant_id=tenant_b,
                ticket_id=ticket_b,
                body="Private message for B",
                is_customer=True,
            ),
        ])
        db.commit()

        # Build a tool restricted to Tenant A.
        ctx = TenantContext(
            tenant_id=tenant_a,
            user_id="test-user",
        )

        tool = build_ticket_history_tool(
            ctx=ctx,
            db=db,
        )

        # Tenant A can read its own history.
        own_result = json.loads(
            tool.execute(
                TicketHistoryArgs(ticket_id=ticket_a)
            )
        )

        
        # Extract all message bodies from Tenant A's ticket.
        message_bodies = [
            message["body"]
            for message in own_result["messages"]
        ]

        # Tenant A can read its own message.
        assert "Private message for A" in message_bodies

        # Tenant B's private message must not appear.
        assert "Private message for B" not in message_bodies


        # Tenant A cannot read Tenant B's history.
        foreign_result = json.loads(
            tool.execute(
                TicketHistoryArgs(ticket_id=ticket_b)
            )
        )

        assert foreign_result == {
            "error": "ticket_not_found"
        }

    finally:
        db_generator.close()
