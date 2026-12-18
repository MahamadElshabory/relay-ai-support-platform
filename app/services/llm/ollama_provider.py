
import json
import httpx
from app.services.llm.provider import LLMResponse, Message
from app.core.config import get_settings


class OllamaProvider:

    def __init__(
            self,
            base_url: str | None = None,
            timeout: float | None = None,
            client: httpx.Client | None = None,
                ):
            settings = get_settings()

            request_timeout = (
                timeout
                if timeout is not None
                else settings.llm_timeout_seconds
            )

            self.client = client or httpx.Client(
                base_url=base_url or settings.ollama_url,
                timeout=httpx.Timeout(
                    request_timeout,
                    connect=settings.llm_connect_timeout_seconds,
                ),
            )
        
        
    def generate(
        self,
        messages: list[Message],
        model: str,
    ) -> LLMResponse:

        response = self.client.post(
            "/api/chat",
            json={
                "model": model,
                "messages": messages,
                "stream": False,
            },
        )

        response.raise_for_status()
        data = response.json()

        return LLMResponse(
            text=data["message"]["content"],
            model=data.get("model", model),
            input_tokens=data.get("prompt_eval_count"),
            output_tokens=data.get("eval_count"),
        )

    def stream(
        self,
        messages: list[Message],
        model: str,
    ):
        with self.client.stream(
            "POST",
            "/api/chat",
            json={
                "model": model,
                "messages": messages,
                "stream": True,
            },
        ) as response:

            response.raise_for_status()

            for line in response.iter_lines():
                if not line:
                    continue

                data = json.loads(line)

                if "error" in data:
                    raise RuntimeError(data["error"])

                chunk = data.get(
                    "message", {}
                ).get("content", "")

                if chunk:
                    yield chunk

                if data.get("done"):
                    break

    def close(self):
        self.client.close()
