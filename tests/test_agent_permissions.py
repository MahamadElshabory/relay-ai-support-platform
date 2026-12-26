
import json

import pytest
from pydantic import BaseModel, ConfigDict

from app.services.agent.runner import AgentRunner, AgentTool
from app.services.agent.permissions import (
    ToolPermissionDenied,
    ToolPermissionPolicy,
)
from app.services.llm.provider import LLMResponse


class ToolArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    order_id: str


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


def test_unauthorized_tool_never_executes():
    executed = []

    def execute_tool(args):
        executed.append(args.order_id)
        return "shipped"

    provider = ScriptedProvider([
        json.dumps({
            "action": "tool_call",
            "tool": "lookup_order",
            "arguments": {"order_id": "123"},
        })
    ])

    runner = AgentRunner(
        provider=provider,
        model="mock-model",
        tools=[
            AgentTool(
                name="lookup_order",
                args_schema=ToolArgs,
                execute=execute_tool,
            )
        ],
        permissions=ToolPermissionPolicy(
            allowed_tools=frozenset()
        ),
    )

    with pytest.raises(ToolPermissionDenied):
        runner.run("Check order 123")

    # Security invariant: the tool never ran.
    assert executed == []

    # Restricted tools are not advertised.
    assert "lookup_order" not in (
        provider.calls[0][0]["content"]
    )


def test_authorized_tool_executes():
    executed = []

    def execute_tool(args):
        executed.append(args.order_id)
        return json.dumps({"status": "shipped"})

    provider = ScriptedProvider([
        json.dumps({
            "action": "tool_call",
            "tool": "lookup_order",
            "arguments": {"order_id": "123"},
        }),
        json.dumps({
            "action": "final_answer",
            "answer": "Order 123 is shipped.",
        }),
    ])

    runner = AgentRunner(
        provider=provider,
        model="mock-model",
        tools=[
            AgentTool(
                name="lookup_order",
                args_schema=ToolArgs,
                execute=execute_tool,
            )
        ],
        permissions=ToolPermissionPolicy(
            allowed_tools=frozenset({
                "lookup_order",
            })
        ),
    )

    answer = runner.run("Check order 123")

    assert answer == "Order 123 is shipped."
    assert executed == ["123"]
