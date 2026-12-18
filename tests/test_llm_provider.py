
from app.services.llm.provider import LLMProvider
from app.services.llm.mock_provider import MockLLMProvider


MESSAGES = [
    {
        "role": "user",
        "content": "What is the refund policy?",
    }
]


def test_generate():

    provider: LLMProvider = MockLLMProvider(
        "Refunds are allowed within 14 days."
    )

    result = provider.generate(
        messages=MESSAGES,
        model="mock-model",
    )

    assert result.text == "Refunds are allowed within 14 days."
    assert result.model == "mock-model"


def test_stream():

    provider: LLMProvider = MockLLMProvider(
        "Hello from Relay!"
    )

    chunks = list(
        provider.stream(
            messages=MESSAGES,
            model="mock-model",
        )
    )

    assert "".join(chunks) == "Hello from Relay!"
    assert len(chunks) > 1
