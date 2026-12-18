
from collections.abc import Iterator

from app.services.llm.provider import (
    LLMResponse,
    Message,
)


class MockLLMProvider:

    def __init__(self, response_text: str = "Mock response"):
        self.response_text = response_text

    def generate(
        self,
        messages: list[Message],
        model: str,
    ) -> LLMResponse:

        return LLMResponse(
            text=self.response_text,
            model=model,
            input_tokens=0,
            output_tokens=0,
        )

    def stream(
        self,
        messages: list[Message],
        model: str,
    ) -> Iterator[str]:

        for i in range(0, len(self.response_text), 5):
            yield self.response_text[i:i + 5]
