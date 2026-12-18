
from app.core.config import Settings
from app.services.llm.model_router import ModelRouter, TaskType
from app.services.llm.mock_provider import MockLLMProvider
from app.services.llm.provider import LLMResponse, Message
from app.services.llm.support import generate_support_reply


class RecordingMockProvider(MockLLMProvider):

    def generate(
        self,
        messages: list[Message],
        model: str,
    ) -> LLMResponse:

        self.selected_model = model

        return super().generate(messages, model)


def test_support_uses_router_selected_model():

    settings = Settings(
        classification_model="qwen2.5:3b",
        response_model="gemma2:2b",
        groundedness_model="qwen2.5:3b",
    )

    router = ModelRouter(settings)

    provider = RecordingMockProvider("Hello from Relay!")

    messages = [
        {
            "role": "user",
            "content": "Hello!",
        }
    ]

    result = generate_support_reply(
        provider=provider,
        messages=messages,
        task=TaskType.RESPONSE_GENERATION,
        router=router,
    )

    assert result == "Hello from Relay!"
    assert provider.selected_model == "gemma2:2b"


def test_support_uses_different_model_for_classification():

    settings = Settings(
        classification_model="qwen2.5:3b",
        response_model="gemma2:2b",
        groundedness_model="qwen2.5:3b",
    )

    router = ModelRouter(settings)

    provider = RecordingMockProvider("Classification completed")

    result = generate_support_reply(
        provider=provider,
        messages=[
            {
                "role": "user",
                "content": "My order is damaged",
            }
        ],
        task=TaskType.CLASSIFICATION,
        router=router,
    )

    assert result == "Classification completed"
    assert provider.selected_model == "qwen2.5:3b"
