
import random
import time
from collections.abc import Callable, Iterator

import httpx

from app.core.config import Settings, get_settings
from app.services.llm.provider import LLMProvider, LLMResponse, Message


class RetryingLLMProvider:

    def __init__(
        self,
        provider: LLMProvider,
        settings: Settings | None = None,
        sleep: Callable[[float], None] = time.sleep,
        random_uniform: Callable[[float, float], float] = random.uniform,
    ):
        settings = settings or get_settings()

        self.provider = provider
        self.max_attempts = settings.llm_max_attempts
        self.base_delay = settings.llm_retry_base_delay_seconds
        self.max_delay = settings.llm_retry_max_delay_seconds
        self.jitter = settings.llm_retry_jitter_seconds

        self.sleep = sleep
        self.random_uniform = random_uniform

    @staticmethod
    def is_retryable(exc: Exception) -> bool:

        # Temporary network and connection errors
        if isinstance(exc, httpx.TransportError):
            return True

        # Retry rate limits and server errors
        if isinstance(exc, httpx.HTTPStatusError):
            status = exc.response.status_code

            return status in (408, 429) or status >= 500

        # Do not retry other errors
        return False

    def get_delay(self, attempt: int) -> float:

        exponential_delay = min(
            self.base_delay * (2 ** (attempt - 1)),
            self.max_delay,
        )

        jitter = self.random_uniform(0, self.jitter)

        return exponential_delay + jitter

    def generate(
        self,
        messages: list[Message],
        model: str,
    ) -> LLMResponse:

        for attempt in range(1, self.max_attempts + 1):

            try:
                return self.provider.generate(
                    messages=messages,
                    model=model,
                )

            except Exception as exc:

                if (
                    not self.is_retryable(exc)
                    or attempt == self.max_attempts
                ):
                    raise

                delay = self.get_delay(attempt)

                self.sleep(delay)

        raise RuntimeError("LLM retry attempts exhausted")

    def stream(
        self,
        messages: list[Message],
        model: str,
    ) -> Iterator[str]:

        attempt = 1

        while attempt <= self.max_attempts:

            received_chunk = False

            try:
                for chunk in self.provider.stream(
                    messages=messages,
                    model=model,
                ):
                    received_chunk = True
                    yield chunk

                return

            except Exception as exc:

                # Never restart after sending partial output.
                if (
                    received_chunk
                    or not self.is_retryable(exc)
                    or attempt == self.max_attempts
                ):
                    raise

                self.sleep(self.get_delay(attempt))
                attempt += 1
