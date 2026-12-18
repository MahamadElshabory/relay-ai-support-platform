
import json

from app.services.llm.mock_provider import MockLLMProvider
from app.services.llm.sse import encode_sse


def test_mock_provider_produces_sse_events():

    provider = MockLLMProvider("Hello Relay!")

    chunks = provider.stream(
        messages=[
            {"role": "user", "content": "Hello"}
        ],
        model="mock-model",
    )

    events = list(encode_sse(chunks))

    assert events[0] == (
        'event: chunk\n'
        'data: {"text": "Hello"}\n\n'
    )

    assert events[-1] == (
        "event: done\n"
        "data: {}\n\n"
    )

    # Rebuild the original text from the events.
    text = ""

    for event in events[:-1]:
        data_line = event.split("data: ", 1)[1]
        payload = json.loads(data_line)
        text += payload["text"]

    assert text == "Hello Relay!"


def test_sse_preserves_unicode_and_newlines():

    events = list(
        encode_sse(["أهلاً\nكيف حالك؟"])
    )

    data_line = events[0].split("data: ", 1)[1]
    payload = json.loads(data_line)

    assert payload["text"] == "أهلاً\nكيف حالك؟"
    assert events[-1].startswith("event: done")


def test_sse_error_after_partial_output():

    def broken_stream():
        yield "Partial response"
        raise RuntimeError("Internal model failure")

    events = list(encode_sse(broken_stream()))

    assert "event: chunk" in events[0]
    assert "Partial response" in events[0]

    assert events[-1].startswith("event: error")

    assert "Draft generation failed" in events[-1]

    # Never expose internal error details to clients.
    assert "Internal model failure" not in events[-1]

    # Never report successful completion after failure.
    assert not any(
        "event: done" in event
        for event in events
    )


def test_sse_error_before_first_chunk():

    def broken_stream():
        raise RuntimeError("Model unavailable")
        yield "unused"

    events = list(encode_sse(broken_stream()))

    assert len(events) == 1

    assert events[0].startswith("event: error")

    assert "Model unavailable" not in events[0]
    assert "event: done" not in events[0]
