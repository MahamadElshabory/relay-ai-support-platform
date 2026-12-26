
import json

import httpx
import pytest
from pydantic import BaseModel

from app.services.agent.runner import (
    AgentRunner,
    AgentTool,
)
from app.services.llm.provider import LLMResponse


class OrderArgs(BaseModel):
    order_id: str


class FlakyProvider:
    def __init__(self):
        self.calls = 0

    def generate(self, messages, model):
        self.calls += 1

        if self.calls == 1:
            raise httpx.ConnectError(
                "Temporary LLM connection failure"
            )

        return LLMResponse(
            text=json.dumps({
                "action": "final_answer",
                "answer": "Recovered successfully.",
            }),
            model=model,
        )


def test_transient_model_failure_is_retried():
    provider = FlakyProvider()

    runner = AgentRunner(
        provider=provider,
        model="mock-model",
        tools=[],
        max_transient_retries=1,
    )

    result = runner.run("Hello")

    assert result == "Recovered successfully."
    assert provider.calls == 2


def test_read_only_tool_failure_is_retried():
    calls = []

    def lookup(args):
        calls.append(args.order_id)

        if len(calls) == 1:
            raise httpx.ConnectError(
                "Temporary order service outage"
            )

        return json.dumps({"status": "shipped"})

    class ScriptedProvider:
        def __init__(self):
            self.responses = iter([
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

        def generate(self, messages, model):
            return LLMResponse(
                text=next(self.responses),
                model=model,
            )

    runner = AgentRunner(
        provider=ScriptedProvider(),
        model="mock-model",
        tools=[
            AgentTool(
                name="lookup_order",
                args_schema=OrderArgs,
                execute=lookup,
                retry_safe=True,
            )
        ],
        max_transient_retries=1,
    )

    result = runner.run("Check order 123")

    assert result == "Order 123 is shipped."
    assert calls == ["123", "123"]


def test_sensitive_tool_is_not_retried():
    calls = []

    def issue_refund(args):
        calls.append(args.order_id)

        raise httpx.ConnectError(
            "Response lost after request"
        )

    class RefundProvider:
        def generate(self, messages, model):
            return LLMResponse(
                text=json.dumps({
                    "action": "tool_call",
                    "tool": "issue_refund",
                    "arguments": {"order_id": "123"},
                }),
                model=model,
            )

    runner = AgentRunner(
        provider=RefundProvider(),
        model="mock-model",
        tools=[
            AgentTool(
                name="issue_refund",
                args_schema=OrderArgs,
                execute=issue_refund,
                retry_safe=False,
            )
        ],
        max_transient_retries=2,
    )

    with pytest.raises(httpx.ConnectError):
        runner.run("Refund order 123")

    # Critical invariant: only one execution attempt.
    assert calls == ["123"]


def test_non_transient_tool_error_is_not_retried():
    calls = []

    def broken_lookup(args):
        calls.append(args.order_id)
        raise ValueError("Invalid business rule")

    tool = AgentTool(
        name="lookup_order",
        args_schema=OrderArgs,
        execute=broken_lookup,
        retry_safe=True,
    )

    from app.services.agent.retry import retry_transient

    with pytest.raises(ValueError):
        retry_transient(
            lambda: tool.execute(
                OrderArgs(order_id="123")
            ),
            max_retries=2,
            check_deadline=lambda: None,
        )

    assert calls == ["123"]
