from unittest.mock import Mock

import pytest

from app.api.dependencies import TenantContext
from app.db.session import SessionLocal
from app.models import KBChunk, KBDocument, Tenant
from app.services.retrieval import SparseRetriever


def test_sparse_search_ranks_matches_and_isolates_tenants():
    with SessionLocal() as db:
        if db.get_bind().dialect.name != "postgresql":
            pytest.skip("Sparse retrieval requires PostgreSQL")

        tenant_a = Tenant(name="Sparse Search Test A")
        tenant_b = Tenant(name="Sparse Search Test B")
        db.add_all([tenant_a, tenant_b])
        db.flush()

        doc_a = KBDocument(
            tenant_id=tenant_a.id, filename="a.md", title="Policy A", status="ready"
        )
        doc_b = KBDocument(
            tenant_id=tenant_b.id, filename="b.md", title="Policy B", status="ready"
        )
        db.add_all([doc_a, doc_b])
        db.flush()

        strong_match = KBChunk(
            tenant_id=tenant_a.id,
            document_id=doc_a.id,
            position=0,
            content="Refund policy. Refund requests. Refund processing.",
        )
        weak_match = KBChunk(
            tenant_id=tenant_a.id,
            document_id=doc_a.id,
            position=1,
            content="A refund is available.",
        )
        unrelated = KBChunk(
            tenant_id=tenant_a.id,
            document_id=doc_a.id,
            position=2,
            content="Orders ship on Mondays.",
        )
        other_tenant_match = KBChunk(
            tenant_id=tenant_b.id,
            document_id=doc_b.id,
            position=0,
            content=strong_match.content,
        )
        db.add_all([strong_match, weak_match, unrelated, other_tenant_match])
        db.flush()

        context = TenantContext(tenant_id=tenant_a.id, user_id="test-user")
        retriever = SparseRetriever(db, context)

        results = retriever.search(tenant_a.id, "refund", limit=5)

        assert [result["id"] for result in results] == [
            strong_match.id,
            weak_match.id,
        ]
        assert results[0]["score"] > results[1]["score"]

        top_result = retriever.search(tenant_a.id, "refund", limit=1)
        assert [result["id"] for result in top_result] == [strong_match.id]


def test_sparse_search_rejects_tenant_context_mismatch():
    db = Mock()
    context = TenantContext(tenant_id="tenant-a", user_id="test-user")
    retriever = SparseRetriever(db, context)

    with pytest.raises(ValueError, match="Tenant context mismatch"):
        retriever.search("tenant-b", "refund", limit=5)

    db.execute.assert_not_called()