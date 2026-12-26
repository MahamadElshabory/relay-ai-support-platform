
import pytest
from pydantic import BaseModel, ConfigDict, ValidationError
from app.services.agent.runner import AgentArgumentRepairFailed
from app.services.llm.provider import LLMResponse
from app.services.agent.runner import (
    AgentRunner,
    AgentTool,
    AgentStepLimitExceeded,
)


class OrderArgs(BaseModel):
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


def make_tool():
    return AgentTool(
        name="lookup_order",
        args_schema=OrderArgs,
        execute=lambda args: (
            f"Order {args.order_id} is shipped"
        ),
    )


def test_agent_calls_tool_then_answers():

    provider = ScriptedProvider([
        '{"action":"tool_call",'
        '"tool":"lookup_order",'
        '"arguments":{"order_id":"123"}}',

        '{"action":"final_answer",'
        '"answer":"Your order 123 is shipped."}',
    ])

    runner = AgentRunner(
        provider=provider,
        model="mock-model",
        tools=[make_tool()],
        max_steps=3,
    )

    result = runner.run("Where is order 123?")

    assert result == "Your order 123 is shipped."
    assert len(provider.calls) == 2

    # The second model call receives the tool result.
    assert "Order 123 is shipped" in (
        provider.calls[1][-1]["content"]
    )


def test_agent_stops_at_step_limit():

    tool_call = (
        '{"action":"tool_call",'
        '"tool":"lookup_order",'
        '"arguments":{"order_id":"123"}}'
    )

    runner = AgentRunner(
        provider=ScriptedProvider([
            tool_call,
            tool_call,
        ]),
        model="mock-model",
        tools=[make_tool()],
        max_steps=2,
    )

    with pytest.raises(AgentStepLimitExceeded):
        runner.run("Where is my order?")


def test_unknown_tool_is_rejected():

    provider = ScriptedProvider([
        '{"action":"tool_call",'
        '"tool":"delete_everything",'
        '"arguments":{}}',
    ])

    runner = AgentRunner(
        provider=provider,
        model="mock-model",
        tools=[make_tool()],
    )

    with pytest.raises(ValueError, match="Unknown tool"):
        runner.run("Delete everything")



def test_invalid_tool_arguments_are_rejected():

    provider = ScriptedProvider([
        '{"action":"tool_call",'
        '"tool":"lookup_order",'
        '"arguments":{"wrong_field":"123"}}',
    ])

    runner = AgentRunner(
        provider=provider,
        model="mock-model",
        tools=[make_tool()],
        max_steps=1,
    )

    with pytest.raises(AgentArgumentRepairFailed):
        runner.run("Where is my order?")

    assert len(provider.calls) == 1




class SearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str


def test_agent_can_use_multiple_tools():

    provider = ScriptedProvider([
        # Step 1: Look up the order
        '{"action":"tool_call",'
        '"tool":"lookup_order",'
        '"arguments":{"order_id":"123"}}',

        # Step 2: Search the knowledge base
        '{"action":"tool_call",'
        '"tool":"search_kb",'
        '"arguments":{"query":"delivery policy"}}',

        # Step 3: Generate the final answer
        '{"action":"final_answer",'
        '"answer":"Order 123 is shipped. '
        'Delivery takes 3-5 business days."}',
    ])

    search_tool = AgentTool(
        name="search_kb",
        args_schema=SearchArgs,
        execute=lambda args: (
            "Delivery takes 3-5 business days"
        ),
    )

    runner = AgentRunner(
        provider=provider,
        model="mock-model",
        tools=[
            make_tool(),
            search_tool,
        ],
        max_steps=3,
    )

    result = runner.run(
        "Where is order 123, and what is "
        "your delivery policy?"
    )

    assert result == (
        "Order 123 is shipped. "
        "Delivery takes 3-5 business days."
    )

    # The LLM was called three times.
    assert len(provider.calls) == 3

    # The final model call knows both tool results.
    final_messages = provider.calls[2]

    assert any(
        "Order 123 is shipped" in msg["content"]
        for msg in final_messages
    )

    assert any(
        "Delivery takes 3-5 business days" in msg["content"]
        for msg in final_messages
    )
