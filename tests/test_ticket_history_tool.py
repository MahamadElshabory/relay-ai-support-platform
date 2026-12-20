
import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.api.dependencies import TenantContext
from app.services.agent.tools import get_ticket_history as module
from app.services.agent.tools.get_ticket_history import (
    TicketHistoryArgs,
    build_ticket_history_tool,
)


class FakeRepository:
    def __init__(self, db, ctx):
        self.ctx = ctx

    def get(self, model, ticket_id):
        if ticket_id == "owned-ticket":
            return SimpleNamespace(
                id="owned-ticket",
                subject="Delayed delivery",
            )

        return None


class FakeQuery:
    def __init__(self):
        self.filters = []

    def filter(self, *conditions):
        self.filters.extend(conditions)
        return self

    def order_by(self, *columns):
        return self

    def all(self):
        return [
            SimpleNamespace(body="My order is late."),
            SimpleNamespace(body="We're checking it."),
        ]


class FakeDB:
    def __init__(self):
        self.query_result = FakeQuery()
        self.query_count = 0

    def query(self, model):
        self.query_count += 1
        return self.query_result


def test_history_returns_messages(monkeypatch):
    monkeypatch.setattr(
        module, "TenantRepository", FakeRepository
    )

    db = FakeDB()
    ctx = TenantContext(
        tenant_id="tenant-a",
        user_id="user-a",
    )

    tool = build_ticket_history_tool(ctx=ctx, db=db)

    result = json.loads(
        tool.execute(
            TicketHistoryArgs(ticket_id="owned-ticket")
        )
    )

    assert result["subject"] == "Delayed delivery"
    assert len(result["messages"]) == 2
    assert result["messages"][0]["body"] == "My order is late."

    # Verify the SQL filters use the trusted tenant.
    conditions = [
        str(condition.compile(
            compile_kwargs={"literal_binds": True}
        ))
        for condition in db.query_result.filters
    ]

    assert any("tenant-a" in c for c in conditions)
    assert any("owned-ticket" in c for c in conditions)


def test_missing_or_foreign_ticket_is_not_read(monkeypatch):
    monkeypatch.setattr(
        module, "TenantRepository", FakeRepository
    )

    db = FakeDB()
    ctx = TenantContext(
        tenant_id="tenant-a",
        user_id="user-a",
    )

    tool = build_ticket_history_tool(ctx=ctx, db=db)

    result = json.loads(
        tool.execute(
            TicketHistoryArgs(ticket_id="foreign-ticket")
        )
    )

    assert result == {"error": "ticket_not_found"}
    assert db.query_count == 0


def test_llm_cannot_override_tenant():
    with pytest.raises(ValidationError):
        TicketHistoryArgs.model_validate({
            "ticket_id": "owned-ticket",
            "tenant_id": "tenant-b",
        })
