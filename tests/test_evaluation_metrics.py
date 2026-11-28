
import pytest

from evals.metrics import recall_at_k, reciprocal_rank


def test_recall_at_k():
    results = [
        "shipping.md",
        "refund_policy.md",
        "warranty.md",
    ]

    assert recall_at_k(results, "refund_policy.md", 1) == 0.0
    assert recall_at_k(results, "refund_policy.md", 2) == 1.0


def test_reciprocal_rank():
    results = [
        "shipping.md",
        "refund_policy.md",
        "warranty.md",
    ]

    assert reciprocal_rank(results, "refund_policy.md", 3) == 0.5
    assert reciprocal_rank(results, "shipping.md", 3) == 1.0


def test_missing_document():
    results = ["shipping.md", "warranty.md"]

    assert recall_at_k(results, "refund_policy.md", 2) == 0.0
    assert reciprocal_rank(results, "refund_policy.md", 2) == 0.0


def test_duplicate_document_chunks():
    results = [
        "shipping.md",
        "shipping.md",
        "refund_policy.md",
    ]

    assert recall_at_k(results, "refund_policy.md", 2) == 1.0
    assert reciprocal_rank(results, "refund_policy.md", 2) == 0.5


def test_invalid_k():
    with pytest.raises(ValueError):
        recall_at_k(["refund_policy.md"], "refund_policy.md", 0)
