
from app.services.llm.provider import LLMProvider, Message
from app.services.llm.model_router import ModelRouter, TaskType
from app.services.llm.fallback import FallbackExecutor
from app.services.llm.runtime import get_llm_executor

def generate_support_reply(
    provider: LLMProvider | None,
    messages: list[Message],
    task: TaskType,
    router: ModelRouter | None = None,
    executor: FallbackExecutor | None = None,
) -> str:

    router = router or ModelRouter()

    if executor is None:
        if provider is None:
            # Normal application use: shared executor.
            executor = get_llm_executor()
        else:
            # Tests or custom providers.
            executor = FallbackExecutor(provider)

    models = router.get_models(task)

    response = executor.generate(
        messages=messages,
        models=models,
    )

    return response.text