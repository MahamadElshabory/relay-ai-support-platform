
import json

import pytest
from pydantic import ValidationError

from app.services.agent.tools.search_kb import (
    SearchKBArgs,
    build_search_kb_tool,
)


class FakeRetriever:

    def __init__(self):
        self.calls = []

    def search(self, tenant_id, query, limit):
        self.calls.append((tenant_id, query, limit))

        return [
            {
                "tenant_id": tenant_id,
                "text": f"Policy for {tenant_id}",
            }
        ]


def test_search_kb_uses_trusted_tenant():
    retriever = FakeRetriever()

    tool = build_search_kb_tool(
        tenant_id="tenant-a",
        retriever=retriever,
    )

    args = SearchKBArgs(
        query="refund policy",
        limit=2,
    )

    result = json.loads(tool.execute(args))

    assert retriever.calls == [
        ("tenant-a", "refund policy", 2)
    ]

    assert result["results"][0]["tenant_id"] == "tenant-a"


def test_llm_cannot_supply_tenant_id():
    with pytest.raises(ValidationError):
        SearchKBArgs.model_validate({
            "query": "refund policy",
            "tenant_id": "tenant-b",
        })


def test_search_is_isolated_per_tenant():
    retriever = FakeRetriever()

    tool_a = build_search_kb_tool(
        tenant_id="tenant-a",
        retriever=retriever,
    )

    tool_b = build_search_kb_tool(
        tenant_id="tenant-b",
        retriever=retriever,
    )

    args = SearchKBArgs(query="delivery policy")

    result_a = json.loads(tool_a.execute(args))
    result_b = json.loads(tool_b.execute(args))

    assert result_a["results"][0]["tenant_id"] == "tenant-a"
    assert result_b["results"][0]["tenant_id"] == "tenant-b"


def test_search_limits_are_validated():
    with pytest.raises(ValidationError):
        SearchKBArgs(query="refund", limit=100)
