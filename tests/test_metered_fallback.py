
import httpx

from app.core.config import Settings
from app.services.llm.fallback import FallbackExecutor
from app.services.llm.metered_provider import MeteredLLMProvider
from app.services.llm.mock_provider import MockLLMProvider


class FailingPrimaryProvider(MockLLMProvider):

    def generate(self, messages, model):

        if model == "primary":
            raise httpx.ConnectError("Primary unavailable")

        return super().generate(messages, model)


def test_retry_and_fallback_are_metered():

    settings = Settings(
        llm_max_attempts=2,
        llm_retry_base_delay_seconds=0,
        llm_retry_max_delay_seconds=0,
        llm_retry_jitter_seconds=0,
    )

    provider = FailingPrimaryProvider("Fallback worked!")

    executor = FallbackExecutor(
        provider=provider,
        settings=settings,
        sleep=lambda seconds: None,
        random_uniform=lambda low, high: 0,
    )

    events = []

    metered = MeteredLLMProvider(
        provider=provider,
        tenant_id="tenant-a",
        recorder=lambda **event: events.append(event),
    )

    result = executor.generate(
        messages=[],
        models=["primary", "fallback"],
        provider_override=metered,
    )

    assert result.text == "Fallback worked!"

    assert [event["model"] for event in events] == [
        "primary",
        "primary",
        "fallback",
    ]

    assert [event["status"] for event in events] == [
        "failure",
        "failure",
        "success",
    ]

    assert all(
        event["tenant_id"] == "tenant-a"
        for event in events
    )
