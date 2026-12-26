
import pytest

from app.services.agent.deadline import (
    has_active_deadline,
    remaining_seconds,
)
from app.services.agent.runner import AgentRunner
from app.services.llm.provider import LLMResponse


def test_runner_propagates_and_cleans_up_deadline():
    observed = []

    class Provider:
        def generate(self, messages, model):
            assert has_active_deadline()

            observed.append(remaining_seconds())

            return LLMResponse(
                text='{"action":"final_answer","answer":"OK"}',
                model=model,
            )

    runner = AgentRunner(
        provider=Provider(),
        model="mock-model",
        tools=[],
        max_steps=2,
        run_timeout_seconds=5.0,
    )

    assert not has_active_deadline()

    answer = runner.run("Hello")

    assert answer == "OK"
    assert len(observed) == 1
    assert 0 < observed[0] <= 5.0

    # The deadline must not leak into future requests.
    assert not has_active_deadline()


def test_runner_cleans_up_deadline_after_failure():
    class FailingProvider:
        def generate(self, messages, model):
            assert has_active_deadline()
            raise RuntimeError("Simulated failure")

    runner = AgentRunner(
        provider=FailingProvider(),
        model="mock-model",
        tools=[],
        run_timeout_seconds=5.0,
    )

    with pytest.raises(RuntimeError):
        runner.run("Hello")

    assert not has_active_deadline()
