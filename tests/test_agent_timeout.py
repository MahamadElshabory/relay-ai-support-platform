
import json

import pytest

from app.services.agent.runner import (
    AgentRunner,
    AgentRunTimeout,
    AgentTool,
)
from app.services.agent.permissions import (
    ToolPermissionPolicy,
)
from app.services.agent.tools.lookup_order import (
    LookupOrderArgs,
)
from app.services.llm.provider import LLMResponse


class ClockAdvancingProvider:
    def __init__(self, clock, responses, delays):
        self.clock = clock
        self.responses = iter(responses)
        self.delays = iter(delays)

    def generate(self, messages, model):
        self.clock[0] += next(self.delays)

        return LLMResponse(
            text=next(self.responses),
            model=model,
        )


def make_tool(executed):
    def execute(args):
        executed.append(args.order_id)
        return json.dumps({"status": "shipped"})

    return AgentTool(
        name="lookup_order",
        args_schema=LookupOrderArgs,
        execute=execute,
    )


def test_timeout_prevents_tool_execution(monkeypatch):
    clock = [0.0]
    executed = []

    monkeypatch.setattr(
        "app.services.agent.runner.monotonic",
        lambda: clock[0],
    )

    provider = ClockAdvancingProvider(
        clock=clock,
        responses=[
            json.dumps({
                "action": "tool_call",
                "tool": "lookup_order",
                "arguments": {"order_id": "123"},
            })
        ],
        delays=[2.0],
    )

    runner = AgentRunner(
        provider=provider,
        model="mock-model",
        tools=[make_tool(executed)],
        max_steps=5,
        run_timeout_seconds=1.0,
        permissions=ToolPermissionPolicy(
            allowed_tools=frozenset({"lookup_order"})
        ),
    )

    with pytest.raises(AgentRunTimeout):
        runner.run("Check order 123")

    # The model returned too late.
    # No tool should have executed.
    assert executed == []


def test_agent_completes_within_deadline(monkeypatch):
    clock = [0.0]
    executed = []

    monkeypatch.setattr(
        "app.services.agent.runner.monotonic",
        lambda: clock[0],
    )

    provider = ClockAdvancingProvider(
        clock=clock,
        responses=[
            json.dumps({
                "action": "tool_call",
                "tool": "lookup_order",
                "arguments": {"order_id": "123"},
            }),
            json.dumps({
                "action": "final_answer",
                "answer": "Order 123 has shipped.",
            }),
        ],
        delays=[0.2, 0.3],
    )

    runner = AgentRunner(
        provider=provider,
        model="mock-model",
        tools=[make_tool(executed)],
        max_steps=5,
        run_timeout_seconds=1.0,
        permissions=ToolPermissionPolicy(
            allowed_tools=frozenset({"lookup_order"})
        ),
    )

    result = runner.run("Check order 123")

    assert result == "Order 123 has shipped."
    assert executed == ["123"]


@pytest.mark.parametrize(
    "timeout",
    [0, -1, float("inf"), float("nan")],
)
def test_invalid_run_timeout_is_rejected(timeout):
    with pytest.raises(ValueError):
        AgentRunner(
            provider=None,
            model="mock-model",
            tools=[],
            run_timeout_seconds=timeout,
        )
