
from types import SimpleNamespace

import httpx
import pytest

from app.core.config import Settings
from app.services.llm.retrying_provider import RetryingLLMProvider


class FakeProvider:

    def __init__(self, failures=0, error=None):
        self.failures = failures
        self.error = error
        self.calls = 0

    def generate(self, messages, model):

        self.calls += 1

        if self.error:
            raise self.error

        if self.failures > 0:
            self.failures -= 1
            raise httpx.ConnectError("Temporary failure")

        return SimpleNamespace(
            text="Success",
            model=model,
            input_tokens=10,
            output_tokens=5,
        )

    def stream(self, messages, model):
        yield "Success"


def make_settings():
    return Settings(
        llm_max_attempts=3,
        llm_retry_base_delay_seconds=1.0,
        llm_retry_max_delay_seconds=8.0,
        llm_retry_jitter_seconds=0.5,
    )


def test_retries_then_succeeds():

    provider = FakeProvider(failures=2)
    waits = []

    retrying = RetryingLLMProvider(
        provider,
        settings=make_settings(),
        sleep=waits.append,
        random_uniform=lambda low, high: 0.25,
    )

    result = retrying.generate([], "gemma2:2b")

    assert result.text == "Success"
    assert provider.calls == 3
    assert waits == [1.25, 2.25]


def test_exhausts_all_attempts():

    provider = FakeProvider(failures=5)
    waits = []

    retrying = RetryingLLMProvider(
        provider,
        settings=make_settings(),
        sleep=waits.append,
        random_uniform=lambda low, high: 0,
    )

    with pytest.raises(httpx.ConnectError):
        retrying.generate([], "gemma2:2b")

    assert provider.calls == 3
    assert len(waits) == 2


def test_does_not_retry_client_errors():

    request = httpx.Request("POST", "http://localhost")
    response = httpx.Response(401, request=request)

    error = httpx.HTTPStatusError(
        "Unauthorized",
        request=request,
        response=response,
    )

    provider = FakeProvider(error=error)
    waits = []

    retrying = RetryingLLMProvider(
        provider,
        settings=make_settings(),
        sleep=waits.append,
    )

    with pytest.raises(httpx.HTTPStatusError):
        retrying.generate([], "gemma2:2b")

    assert provider.calls == 1
    assert waits == []


def test_retries_server_errors():

    request = httpx.Request("POST", "http://localhost")
    response = httpx.Response(503, request=request)

    error = httpx.HTTPStatusError(
        "Service unavailable",
        request=request,
        response=response,
    )

    provider = FakeProvider(failures=2, error=None)

    # Simulate two temporary connection failures
    retrying = RetryingLLMProvider(
        provider,
        settings=make_settings(),
        sleep=lambda delay: None,
        random_uniform=lambda low, high: 0,
    )

    result = retrying.generate([], "gemma2:2b")

    assert result.text == "Success"
    assert provider.calls == 3


def test_stream_works():

    provider = FakeProvider()

    retrying = RetryingLLMProvider(
        provider,
        settings=make_settings(),
    )

    result = "".join(
        retrying.stream([], "gemma2:2b")
    )

    assert result == "Success"


def test_retries_http_503_then_succeeds():

    request = httpx.Request("POST", "http://localhost")

    response = httpx.Response(503, request=request)

    error = httpx.HTTPStatusError(
        "Service unavailable",
        request=request,
        response=response,
    )

    class ServerErrorThenSuccessProvider:

        def __init__(self):
            self.calls = 0

        def generate(self, messages, model):

            self.calls += 1

            if self.calls <= 2:
                raise error

            return SimpleNamespace(
                text="Recovered successfully",
                model=model,
                input_tokens=10,
                output_tokens=5,
            )

        def stream(self, messages, model):
            yield "unused"

    provider = ServerErrorThenSuccessProvider()
    waits = []

    retrying = RetryingLLMProvider(
        provider,
        settings=make_settings(),
        sleep=waits.append,
        random_uniform=lambda low, high: 0,
    )

    result = retrying.generate([], "gemma2:2b")

    assert result.text == "Recovered successfully"
    assert provider.calls == 3
    assert waits == [1.0, 2.0]
