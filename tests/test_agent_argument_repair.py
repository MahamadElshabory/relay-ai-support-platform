
import json

import pytest

from app.services.agent.runner import (
    AgentRunner,
    AgentTool,
    AgentArgumentRepairFailed,
)
from app.services.agent.tools.lookup_order import (
    LookupOrderArgs,
)
from app.services.agent.permissions import (
    ToolPermissionPolicy,
)
from app.services.llm.provider import LLMResponse


class ScriptedProvider:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def generate(self, messages, model):
        self.calls.append(list(messages))

        return LLMResponse(
            text=next(self.responses),
            model=model,
        )


def build_runner(responses, executed, max_steps=4):

    def lookup(args):
        executed.append(args.order_id)
        return json.dumps({"status": "shipped"})

    return AgentRunner(
        provider=ScriptedProvider(responses),
        model="mock-model",
        tools=[
            AgentTool(
                name="lookup_order",
                args_schema=LookupOrderArgs,
                execute=lookup,
            )
        ],
        permissions=ToolPermissionPolicy(
            allowed_tools=frozenset({"lookup_order"})
        ),
        max_steps=max_steps,
    )


def tool_call(order_id):
    return json.dumps({
        "action": "tool_call",
        "tool": "lookup_order",
        "arguments": {"order_id": order_id},
    })


def final_answer():
    return json.dumps({
        "action": "final_answer",
        "answer": "Order 123 has shipped.",
    })


def test_invalid_arguments_are_repaired():
    executed = []

    runner = build_runner(
        responses=[
            tool_call(123),       # Invalid: integer
            tool_call("123"),     # Repaired: string
            final_answer(),
        ],
        executed=executed,
    )

    answer = runner.run("Check order 123")

    assert answer == "Order 123 has shipped."
    assert executed == ["123"]


def test_second_invalid_attempt_fails():
    executed = []

    runner = build_runner(
        responses=[
            tool_call(123),
            tool_call(456),
        ],
        executed=executed,
    )

    with pytest.raises(AgentArgumentRepairFailed):
        runner.run("Check order 123")

    assert executed == []


def test_no_repair_if_step_budget_is_exhausted():
    executed = []

    runner = build_runner(
        responses=[tool_call(123)],
        executed=executed,
        max_steps=1,
    )

    with pytest.raises(AgentArgumentRepairFailed):
        runner.run("Check order 123")

    assert executed == []
