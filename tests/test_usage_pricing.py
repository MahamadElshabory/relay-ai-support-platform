
from decimal import Decimal

from app.services.llm.usage_pricing import (
    estimate_api_cost_usd,
)


def test_local_ollama_has_no_api_fee():
    cost = estimate_api_cost_usd(
        provider_type="ollama",
        input_tokens=100,
        output_tokens=50,
    )

    assert cost == Decimal("0.00000000")


def test_unknown_provider_cost_is_not_invented():
    cost = estimate_api_cost_usd(
        provider_type="unknown",
        input_tokens=100,
        output_tokens=50,
    )

    assert cost is None
