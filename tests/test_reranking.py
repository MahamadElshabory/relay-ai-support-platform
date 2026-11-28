
from unittest.mock import Mock

import pytest

from app.services.reranking import rerank


def test_reranking_changes_order():
    hits = [
        {
            "chunk_id": "A",
            "document_id": "doc-1",
            "content": "Refunds within 14 days",
            "score": 0.03,
        },
        {
            "chunk_id": "B",
            "document_id": "doc-2",
            "content": "Defective products can be refunded",
            "score": 0.02,
        },
        {
            "chunk_id": "C",
            "document_id": "doc-3",
            "content": "Headphones include a warranty",
            "score": 0.01,
        },
    ]

    model = Mock()
    model.predict.return_value = [0.4, 0.9, 0.2]

    results = rerank(
        query="Can I refund defective headphones?",
        hits=hits,
        limit=2,
        model=model,
    )

    assert [hit["chunk_id"] for hit in results] == ["B", "A"]
    assert results[0]["score"] == pytest.approx(0.9)
    assert results[0]["rrf_score"] == pytest.approx(0.02)

    # Original results must remain unchanged.
    assert hits[0]["score"] == 0.03

    model.predict.assert_called_once()


def test_reranking_empty_results():
    model = Mock()

    results = rerank("refund", [], limit=5, model=model)

    assert results == []
    model.predict.assert_not_called()


def test_reranking_rejects_wrong_score_count():
    model = Mock()
    model.predict.return_value = []

    hits = [
        {"chunk_id": "A", "content": "Refund policy", "score": 0.03}
    ]

    with pytest.raises(ValueError):
        rerank("refund", hits, limit=5, model=model)
