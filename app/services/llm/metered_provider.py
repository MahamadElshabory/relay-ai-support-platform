
import time
from collections.abc import Callable, Iterator

from app.services.llm.provider import (
    LLMProvider,
    LLMResponse,
    Message,
)
from app.services.llm.usage_pricing import estimate_api_cost_usd
import logging



logger = logging.getLogger(__name__)


class MeteredLLMProvider:

    def __init__(
        self,
        provider: LLMProvider,
        tenant_id: str,
        recorder: Callable[..., object],
        clock: Callable[[], float] = time.perf_counter,
        provider_type: str = "unknown",
        prompt_version: str | None = None,
    ):
        self.provider = provider
        self.tenant_id = tenant_id
        self.recorder = recorder
        self.clock = clock
        self.provider_type = provider_type
        self.prompt_version = prompt_version

    def save_usage(
        self,
        model: str,
        status: str,
        started: float,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
    ):
        elapsed_ms = round(
            (self.clock() - started) * 1000
        )
        
        estimated_cost = estimate_api_cost_usd(
            provider_type=self.provider_type,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

        
        try:
            self.recorder(
                tenant_id=self.tenant_id,
                model=model,
                status=status,
                latency_ms=max(0, elapsed_ms),
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                estimated_cost_usd=estimated_cost,
                prompt_version=self.prompt_version,
            )

        except Exception:
            logger.exception(
                "Failed to record LLM usage "
                "(tenant=%s, model=%s)",
                self.tenant_id,
                model,
            )


    def generate(
        self,
        messages: list[Message],
        model: str,
    ) -> LLMResponse:

        started = self.clock()

        try:
            response = self.provider.generate(
                messages=messages,
                model=model,
            )
        except Exception:
            self.save_usage(model, "failure", started)
            raise

        self.save_usage(
            model=response.model,
            status="success",
            started=started,
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
        )

        return response

    def stream(
        self,
        messages: list[Message],
        model: str,
    ) -> Iterator[str]:

        started = self.clock()
        status = "cancelled"

        try:
            yield from self.provider.stream(
                messages=messages,
                model=model,
            )
        except Exception:
            status = "failure"
            raise
        else:
            status = "success"
        finally:
            self.save_usage(
                model=model,
                status=status,
                started=started,
            )
