
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Protocol


Message = dict[str, str]


@dataclass
class LLMResponse:
    text: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class LLMProvider(Protocol):

    def generate(
        self,
        messages: list[Message],
        model: str,
    ) -> LLMResponse:
        ...

    def stream(
        self,
        messages: list[Message],
        model: str,
    ) -> Iterator[str]:
        ...
