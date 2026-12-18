
from types import SimpleNamespace

import httpx
import pytest

from app.core.config import Settings
from app.services.llm.fallback import FallbackExecutor


class FakeProvider:

    def __init__(self, failures=None):
        self.failures = failures or {}
        self.calls = []

    def generate(self, messages, model):

        self.calls.append(model)

        errors = self.failures.get(model, [])

        if errors:
            raise errors.pop(0)

        return SimpleNamespace(
            text=f"Response from {model}",
            model=model,
            input_tokens=10,
            output_tokens=5,
        )

    def stream(self, messages, model):

        self.calls.append(model)

        if model == "primary":
            raise httpx.ConnectError("Primary unavailable")

        yield f"Response from {model}"


def make_settings():

    return Settings(
        llm_max_attempts=2,
        llm_retry_base_delay_seconds=1.0,
        llm_retry_max_delay_seconds=8.0,
        llm_retry_jitter_seconds=0.0,
    )


def test_fallback_after_primary_retries():

    provider = FakeProvider({
        "primary": [
            httpx.ConnectError("Connection failed"),
            httpx.ConnectError("Connection failed"),
        ]
    })

    waits = []

    executor = FallbackExecutor(
        provider,
        settings=make_settings(),
        sleep=waits.append,
        random_uniform=lambda low, high: 0,
    )

    result = executor.generate(
        messages=[],
        models=["primary", "fallback"],
    )

    assert result.text == "Response from fallback"

    assert provider.calls == [
        "primary",
        "primary",
        "fallback",
    ]

    assert waits == [1.0]


def test_no_fallback_for_unauthorized_error():

    request = httpx.Request("POST", "http://localhost")
    response = httpx.Response(401, request=request)

    error = httpx.HTTPStatusError(
        "Unauthorized",
        request=request,
        response=response,
    )

    provider = FakeProvider({
        "primary": [error]
    })

    executor = FallbackExecutor(
        provider,
        settings=make_settings(),
        sleep=lambda delay: None,
    )

    with pytest.raises(httpx.HTTPStatusError):

        executor.generate(
            messages=[],
            models=["primary", "fallback"],
        )

    assert provider.calls == ["primary"]


def test_all_models_fail():

    provider = FakeProvider({
        "primary": [
            httpx.ConnectError("Failed"),
            httpx.ConnectError("Failed"),
        ],
        "fallback": [
            httpx.ConnectError("Failed"),
            httpx.ConnectError("Failed"),
        ],
    })

    executor = FallbackExecutor(
        provider,
        settings=make_settings(),
        sleep=lambda delay: None,
        random_uniform=lambda low, high: 0,
    )

    with pytest.raises(RuntimeError, match="All configured"):

        executor.generate(
            messages=[],
            models=["primary", "fallback"],
        )

    assert provider.calls == [
        "primary",
        "primary",
        "fallback",
        "fallback",
    ]


def test_stream_fallback_before_first_chunk():

    provider = FakeProvider()

    executor = FallbackExecutor(
        provider,
        settings=make_settings(),
        sleep=lambda delay: None,
        random_uniform=lambda low, high: 0,
    )

    result = "".join(
        executor.stream(
            messages=[],
            models=["primary", "fallback"],
        )
    )

    assert result == "Response from fallback"

    assert provider.calls == [
        "primary",
        "primary",
        "fallback",
    ]
