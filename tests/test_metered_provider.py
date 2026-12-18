
import httpx
import pytest

from app.services.llm.metered_provider import MeteredLLMProvider
from app.services.llm.mock_provider import MockLLMProvider


def test_successful_generation_is_metered():

    events = []

    provider = MockLLMProvider("Hello Relay!")

    metered = MeteredLLMProvider(
        provider=provider,
        tenant_id="tenant-a",
        recorder=lambda **event: events.append(event),
        clock=iter([10.0, 10.125]).__next__,
    )

    result = metered.generate(
        [{"role": "user", "content": "Hello"}],
        "mock-model",
    )

    assert result.text == "Hello Relay!"
    assert len(events) == 1

    assert events[0]["tenant_id"] == "tenant-a"
    assert events[0]["model"] == "mock-model"
    assert events[0]["status"] == "success"
    assert events[0]["latency_ms"] == 125
    assert events[0]["input_tokens"] == 0
    assert events[0]["output_tokens"] == 0


def test_failed_generation_is_metered():

    class FailingProvider:
        def generate(self, messages, model):
            raise httpx.ConnectError("Connection failed")

    events = []

    metered = MeteredLLMProvider(
        provider=FailingProvider(),
        tenant_id="tenant-a",
        recorder=lambda **event: events.append(event),
        clock=iter([5.0, 5.050]).__next__,
    )

    with pytest.raises(httpx.ConnectError):
        metered.generate([], "gemma2:2b")

    assert len(events) == 1
    assert events[0]["status"] == "failure"
    assert events[0]["latency_ms"] == 50


def test_streaming_is_metered():

    events = []

    metered = MeteredLLMProvider(
        provider=MockLLMProvider("Hello!"),
        tenant_id="tenant-a",
        recorder=lambda **event: events.append(event),
        clock=iter([2.0, 2.200]).__next__,
    )

    chunks = list(
        metered.stream([], "mock-model")
    )

    assert "".join(chunks) == "Hello!"
    assert len(events) == 1
    assert events[0]["status"] == "success"
    assert events[0]["latency_ms"] == 200
    assert events[0]["input_tokens"] is None
    assert events[0]["output_tokens"] is None



def test_generation_survives_metering_failure(caplog):

    def failing_recorder(**usage):
        raise RuntimeError("Database unavailable")

    provider = MeteredLLMProvider(
        provider=MockLLMProvider("Hello Relay!"),
        tenant_id="tenant-a",
        recorder=failing_recorder,
    )

    result = provider.generate([], "mock-model")

    assert result.text == "Hello Relay!"
    assert "Failed to record LLM usage" in caplog.text


def test_stream_survives_metering_failure(caplog):

    def failing_recorder(**usage):
        raise RuntimeError("Database unavailable")

    provider = MeteredLLMProvider(
        provider=MockLLMProvider("Hello Relay!"),
        tenant_id="tenant-a",
        recorder=failing_recorder,
    )

    result = "".join(
        provider.stream([], "mock-model")
    )

    assert result == "Hello Relay!"
    assert "Failed to record LLM usage" in caplog.text
