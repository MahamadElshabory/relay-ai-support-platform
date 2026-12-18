
import random
import time
from collections.abc import Callable, Iterator

from app.core.config import Settings, get_settings
from app.services.llm.provider import LLMProvider, Message
from app.services.llm.retrying_provider import RetryingLLMProvider
from app.services.llm.circuit_breaker import CircuitBreaker


class FallbackExecutor:

    def __init__(
        self,
        provider: LLMProvider,
        settings: Settings | None = None,
        sleep: Callable[[float], None] = time.sleep,
        random_uniform: Callable[[float, float], float] = random.uniform,
    ):

        self.settings = settings or get_settings()

        self._sleep = sleep
        self._random_uniform = random_uniform

        self.retrying_provider = RetryingLLMProvider(
            provider=provider,
            settings=self.settings,
            sleep=sleep,
            random_uniform=random_uniform,
        )

        self.circuit_breakers: dict[str, CircuitBreaker] = {}

    def get_breaker(self, model: str) -> CircuitBreaker:

        if model not in self.circuit_breakers:

            self.circuit_breakers[model] = CircuitBreaker(
                failure_threshold=(
                    self.settings.llm_circuit_failure_threshold
                ),
                recovery_timeout=(
                    self.settings.llm_circuit_recovery_seconds
                ),
            )

        return self.circuit_breakers[model]

    def generate(
        self,
        messages: list[Message],
        models: list[str],
        provider_override: LLMProvider | None = None,
        ):

        if not models:
            raise ValueError("At least one model is required")

        retrying = self.get_retrying_provider(
            provider_override
                                            )
        
        last_error = None

        for model in models:

            breaker = self.get_breaker(model)

            # Skip models whose circuits are OPEN.
            if not breaker.allow_request():
                last_error = RuntimeError(
                    f"Circuit is open for model: {model}"
                )
                continue

            try:

                result = retrying.generate(
                    messages=messages,
                    model=model,
                )

                breaker.record_success()
                return result

            except Exception as exc:

                if retrying.is_retryable(exc):
                    breaker.record_failure()
                    last_error = exc
                    continue

                # Non-retryable responses don't count as
                # dependency failures.
                breaker.record_success()
                raise

        raise RuntimeError(
            f"All configured LLM models failed or are unavailable: {models}"
        ) from last_error

    def stream(
        self,
        messages: list[Message],
        models: list[str],
        provider_override: LLMProvider | None = None,
    ) -> Iterator[str]:

        if not models:
            raise ValueError("At least one model is required")

        retrying = self.get_retrying_provider(
            provider_override )
        
        last_error = None

        for model in models:

            breaker = self.get_breaker(model)

            if not breaker.allow_request():
                last_error = RuntimeError(
                    f"Circuit is open for model: {model}"
                )
                continue

            received_chunk = False
            completed = False

            try:

                for chunk in retrying.stream(
                    messages=messages,
                    model=model,
                ):

                    received_chunk = True
                    yield chunk

                breaker.record_success()
                completed = True
                return

            except Exception as exc:

                completed = True

                if retrying.is_retryable(exc):
                    breaker.record_failure()
                    last_error = exc

                    if received_chunk:
                        raise

                    continue

                breaker.record_success()
                raise

            finally:

                if not completed:
                    breaker.record_neutral()

        raise RuntimeError(
            f"All configured LLM models failed or are unavailable: {models}"
        ) from last_error




    def get_retrying_provider(
        self,
        provider_override: LLMProvider | None = None,
    ) -> RetryingLLMProvider:

        if provider_override is None:
            return self.retrying_provider

        return RetryingLLMProvider(
            provider=provider_override,
            settings=self.settings,
            sleep=self._sleep,
            random_uniform=self._random_uniform,
        )
