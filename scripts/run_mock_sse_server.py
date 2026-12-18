
import time

import uvicorn

from app.main import app
from app.api.dependencies import TenantContext, get_tenant_context
from app.core.config import Settings
from app.services.llm.fallback import FallbackExecutor
from app.services.llm.mock_provider import MockLLMProvider
from app.services.llm.runtime import get_llm_executor


class SlowMockProvider(MockLLMProvider):

    def stream(self, messages, model):

        for chunk in super().stream(messages, model):
            time.sleep(0.4)
            yield chunk


provider = SlowMockProvider(
    "Hello from Relay streaming!"
)

executor = FallbackExecutor(
    provider=provider,
    settings=Settings(llm_max_attempts=1),
)

# LOCAL DEMO ONLY:
# Authentication is replaced so we can focus on streaming.
app.dependency_overrides[get_tenant_context] = (
    lambda: TenantContext(
        tenant_id="demo-tenant",
        user_id="demo-user",
    )
)

app.dependency_overrides[get_llm_executor] = (
    lambda: executor
)


if __name__ == "__main__":
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000,
    )
