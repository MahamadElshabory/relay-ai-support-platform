from unittest.mock import Mock

import pytest

from app.services.retrieval import DenseRetriever, HybridRetriever, SparseRetriever
from tests.conftest import user
from tests.helpers import document


def test_dense_search_never_leaks_across_tenants(client):
    a = user(client, "a")
    b = user(client, "b")

    document(client, a)
    document(client, b)

    a_results = client.post(
        "/knowledge/search",
        json={"query": "refund policy"},
        headers=a,
    ).json()["results"]

    b_results = client.post(
        "/knowledge/search",
        json={"query": "refund policy"},
        headers=b,
    ).json()["results"]

    assert len(a_results) == len(b_results) == 1
    assert a_results[0]["chunk_id"] != b_results[0]["chunk_id"]


def test_hybrid_search_fuses_ranks_and_applies_limit():
    dense = Mock(spec=DenseRetriever)
    sparse = Mock(spec=SparseRetriever)

    dense.search.return_value = [
        {
            "chunk_id": "a",
            "document_id": "doc-a",
            "content": "A",
            "score": 0.99,
        },
        {
            "chunk_id": "b",
            "document_id": "doc-b",
            "content": "B",
            "score": 0.50,
        },
    ]

    sparse.search.return_value = [
        {
            "id": "b",
            "document_id": "doc-b",
            "content": "B",
            "score": 10.0,
        },
        {
            "id": "c",
            "document_id": "doc-c",
            "content": "C",
            "score": 9.0,
        },
    ]

    retriever = HybridRetriever(dense, sparse)
    results = retriever.search("tenant-a", "refund policy", limit=3)

    assert [hit["chunk_id"] for hit in results] == ["b", "a", "c"]
    assert results[0]["score"] == pytest.approx(1 / 62 + 1 / 61)

    dense.search.assert_called_once_with("tenant-a", "refund policy", 20)
    sparse.search.assert_called_once_with("tenant-a", "refund policy", 20)

    top_hit = retriever.search("tenant-a", "refund policy", limit=1)
    assert [hit["chunk_id"] for hit in top_hit] == ["b"]