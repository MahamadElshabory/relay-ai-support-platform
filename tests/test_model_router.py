
import pytest

from app.core.config import Settings
from app.services.llm.model_router import ModelRouter, TaskType


@pytest.fixture
def router():

    settings = Settings(
        classification_model="qwen2.5:3b",
        response_model="gemma2:2b",
        groundedness_model="qwen2.5:3b",
    )

    return ModelRouter(settings)


def test_classification_model(router):

    assert router.get_model(
        TaskType.CLASSIFICATION
    ) == "qwen2.5:3b"


def test_response_generation_model(router):

    assert router.get_model(
        TaskType.RESPONSE_GENERATION
    ) == "gemma2:2b"


def test_groundedness_model(router):

    assert router.get_model(
        TaskType.GROUNDEDNESS
    ) == "qwen2.5:3b"


def test_string_task_is_supported(router):

    assert router.get_model(
        "classification"
    ) == "qwen2.5:3b"


def test_unknown_task_raises_error(router):

    with pytest.raises(ValueError):
        router.get_model("unknown_task")



def test_response_fallback_chain(router):
    assert router.get_models(
        TaskType.RESPONSE_GENERATION
    ) == ["gemma2:2b", "qwen2.5:3b"]


def test_classification_fallback_chain(router):
    assert router.get_models(
        TaskType.CLASSIFICATION
    ) == ["qwen2.5:3b", "gemma2:2b"]


def test_fallback_chain_has_no_duplicates():
    settings = Settings(
        classification_model="qwen2.5:3b",
        classification_fallback_model="qwen2.5:3b",
    )

    router = ModelRouter(settings)

    assert router.get_models(
        TaskType.CLASSIFICATION
    ) == ["qwen2.5:3b"]
