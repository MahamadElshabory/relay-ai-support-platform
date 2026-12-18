
from decimal import Decimal


def estimate_api_cost_usd(
    provider_type: str,
    input_tokens: int | None,
    output_tokens: int | None,
) -> Decimal | None:

    # Locally hosted Ollama has no per-token API fee.
    if provider_type == "ollama":
        return Decimal("0.00000000")

    # Hosted-provider pricing is not configured yet.
    return None
