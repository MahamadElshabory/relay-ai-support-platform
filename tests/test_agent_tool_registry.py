
import json

from app.api.dependencies import TenantContext
from app.services.agent.tools.registry import (
    build_agent_tools,
)
from app.services.agent.tools.search_kb import SearchKBArgs


class FakeEmbedder:
    def embed(self, texts):
        return [[0.1, 0.2] for _ in texts]


class FakeVectors:
    def search(self, tenant_id, vector, limit):
        return [{
            "chunk_id": f"{tenant_id}-chunk-1",
            "document_id": "doc-1",
            "content": f"Refund policy for {tenant_id}",
            "score": 0.9,
        }]


class FakeSparseRetriever:
    def __init__(self, db, context):
        self.context = context

    def search(self, tenant_id, query, limit):
        assert tenant_id == self.context.tenant_id

        return [{
            "id": f"{tenant_id}-chunk-1",
            "document_id": "doc-1",
            "content": f"Refund policy for {tenant_id}",
            "score": 1.0,
        }]


def test_registry_uses_authenticated_tenant(monkeypatch):
    import app.services.agent.tools.registry as registry

    monkeypatch.setattr(
        registry,
        "SparseRetriever",
        FakeSparseRetriever,
    )

    for tenant_id in ("tenant-a", "tenant-b"):
        ctx = TenantContext(
            tenant_id=tenant_id,
            user_id="test-user",
        )

        tools = build_agent_tools(
            ctx=ctx,
            db=None,
            embedder=FakeEmbedder(),
            vectors=FakeVectors(),
        )

        assert len(tools) == 3

        assert {tool.name for tool in tools} == {
            "search_kb",
            "get_ticket_history",
            "lookup_order",
        }
        
        
        assert tools[0].name == "search_kb"

        result = json.loads(
            tools[0].execute(
                SearchKBArgs(query="refund policy")
            )
        )

        assert len(result["results"]) > 0

        for item in result["results"]:
            assert tenant_id in item["content"]
