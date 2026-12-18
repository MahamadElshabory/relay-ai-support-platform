
import httpx
import pytest
from types import SimpleNamespace

from app.core.config import Settings
from app.services.llm.circuit_breaker import (
    CircuitBreaker,
    CircuitState,
)
from app.services.llm.fallback import FallbackExecutor


def test_circuit_opens_after_failure_threshold():

    now = [0.0]

    breaker = CircuitBreaker(
        failure_threshold=2,
        recovery_timeout=10,
        clock=lambda: now[0],
    )

    assert breaker.allow_request()

    breaker.record_failure()

    assert breaker.state == CircuitState.CLOSED

    breaker.record_failure()

    assert breaker.state == CircuitState.OPEN

    assert not breaker.allow_request()


def test_circuit_enters_half_open_after_recovery():

    now = [0.0]

    breaker = CircuitBreaker(
        failure_threshold=1,
        recovery_timeout=10,
        clock=lambda: now[0],
    )

    breaker.record_failure()

    assert breaker.state == CircuitState.OPEN

    now[0] = 10

    assert breaker.allow_request()

    assert breaker.state == CircuitState.HALF_OPEN

    # Only one probe is allowed.
    assert not breaker.allow_request()

    breaker.record_success()

    assert breaker.state == CircuitState.CLOSED
    assert breaker.failure_count == 0


def test_half_open_failure_reopens_circuit():

    now = [0.0]

    breaker = CircuitBreaker(
        failure_threshold=1,
        recovery_timeout=10,
        clock=lambda: now[0],
    )

    breaker.record_failure()

    now[0] = 10

    assert breaker.allow_request()

    breaker.record_failure()

    assert breaker.state == CircuitState.OPEN
    assert breaker.opened_at == 10


def test_success_resets_failure_count():

    breaker = CircuitBreaker(failure_threshold=3)

    breaker.record_failure()
    breaker.record_failure()

    breaker.record_success()

    assert breaker.failure_count == 0
    assert breaker.state == CircuitState.CLOSED


class AlwaysFailingPrimary:

    def __init__(self):
        self.calls = {"primary": 0, "fallback": 0}

    def generate(self, messages, model):

        self.calls[model] += 1

        if model == "primary":
            raise httpx.ConnectError("Primary unavailable")

        return SimpleNamespace(
            text="Fallback succeeded",
            model=model,
            input_tokens=10,
            output_tokens=5,
        )

    def stream(self, messages, model):
        yield "Response"


def test_fallback_skips_open_primary():

    settings = Settings(
        llm_max_attempts=1,
        llm_retry_base_delay_seconds=0,
        llm_retry_max_delay_seconds=0,
        llm_retry_jitter_seconds=0,
        llm_circuit_failure_threshold=1,
        llm_circuit_recovery_seconds=30,
    )

    provider = AlwaysFailingPrimary()

    executor = FallbackExecutor(
        provider,
        settings=settings,
        sleep=lambda delay: None,
        random_uniform=lambda low, high: 0,
    )

    # First request: primary fails, fallback succeeds.
    first = executor.generate([], ["primary", "fallback"])

    assert first.text == "Fallback succeeded"

    # Second request: primary is OPEN, so it is skipped.
    second = executor.generate([], ["primary", "fallback"])

    assert second.text == "Fallback succeeded"

    assert provider.calls["primary"] == 1
    assert provider.calls["fallback"] == 2


def test_non_retryable_error_does_not_open_circuit():

    request = httpx.Request("POST", "http://localhost")
    response = httpx.Response(401, request=request)

    error = httpx.HTTPStatusError(
        "Unauthorized",
        request=request,
        response=response,
    )

    class UnauthorizedProvider:

        def generate(self, messages, model):
            raise error

        def stream(self, messages, model):
            yield "unused"

    settings = Settings(
        llm_circuit_failure_threshold=1,
    )

    executor = FallbackExecutor(
        UnauthorizedProvider(),
        settings=settings,
    )

    with pytest.raises(httpx.HTTPStatusError):
        executor.generate([], ["primary", "fallback"])

    breaker = executor.get_breaker("primary")

    assert breaker.state == CircuitState.CLOSED
    assert breaker.failure_count == 0
