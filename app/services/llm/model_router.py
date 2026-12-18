
from enum import Enum

from app.core.config import Settings, get_settings


class TaskType(str, Enum):
    CLASSIFICATION = "classification"
    RESPONSE_GENERATION = "response_generation"
    GROUNDEDNESS = "groundedness"


class ModelRouter:

    def __init__(self, settings: Settings | None = None):
        settings = settings or get_settings()

        self.models = {
            TaskType.CLASSIFICATION: settings.classification_model,
            TaskType.RESPONSE_GENERATION: settings.response_model,
            TaskType.GROUNDEDNESS: settings.groundedness_model,
        }

        self.fallback_models = {
            TaskType.CLASSIFICATION: settings.classification_fallback_model,
            TaskType.RESPONSE_GENERATION: settings.response_fallback_model,
            TaskType.GROUNDEDNESS: settings.groundedness_fallback_model,
        }

    def _normalize_task(self, task: TaskType | str) -> TaskType:
        try:
            return TaskType(task)
        except ValueError:
            raise ValueError(f"Unsupported LLM task: {task}")

    def get_model(self, task: TaskType | str) -> str:
        task = self._normalize_task(task)
        return self.models[task]

    def get_models(self, task: TaskType | str) -> list[str]:
        task = self._normalize_task(task)

        primary = self.models[task]
        fallback = self.fallback_models[task]

        # Avoid duplicate models in the fallback chain
        return list(dict.fromkeys([primary, fallback]))
