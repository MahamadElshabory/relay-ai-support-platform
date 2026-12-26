
import json

from app.api.dependencies import TenantContext
from app.db.session import get_db
from app.models.order import Order
from app.models.ticket import Ticket
from app.services.agent.runner import AgentRunner
from app.services.agent.tools.lookup_order import (
    build_lookup_order_tool,
)
from app.services.llm.provider import LLMResponse

from tests.conftest import user
from tests.helpers import ticket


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


def test_agent_looks_up_real_order(client):
    headers = user(client, "agent-order")
    ticket_id = ticket(client, headers)

    db_generator = client.app.dependency_overrides[get_db]()
    db = next(db_generator)

    try:
        tenant_id = db.get(Ticket, ticket_id).tenant_id

        # Insert an order into the test database.
        db.add(
            Order(
                tenant_id=tenant_id,
                order_number="123",
                status="shipped",
            )
        )
        db.commit()

        # The tool uses authenticated tenant context.
        ctx = TenantContext(
            tenant_id=tenant_id,
            user_id="test-user",
        )

        order_tool = build_lookup_order_tool(
            ctx=ctx,
            db=db,
        )

        # Simulate the LLM's decisions.
        provider = ScriptedProvider([
            json.dumps({
                "action": "tool_call",
                "tool": "lookup_order",
                "arguments": {"order_id": "123"},
            }),
            json.dumps({
                "action": "final_answer",
                "answer": "Your order 123 is shipped.",
            }),
        ])

        runner = AgentRunner(
            provider=provider,
            model="mock-model",
            tools=[order_tool],
            max_steps=3,
        )

        answer = runner.run("Where is order 123?")

        assert answer == "Your order 123 is shipped."
        assert len(provider.calls) == 2

        
        # Verify the model received the real database result.
        second_call_messages = provider.calls[1]

        # The last message contains the wrapped tool result.
        tool_message = second_call_messages[-1]["content"]

        # Extract the JSON payload from the untrusted wrapper.
        payload_text = tool_message.split("\n", 1)[1]
        payload = json.loads(payload_text)

        assert payload["source"] == "untrusted_tool_result"
        assert payload["tool"] == "lookup_order"

        # The tool's content is itself a JSON string.
        order_result = json.loads(payload["content"])

        assert order_result["order_id"] == "123"
        assert order_result["status"] == "shipped"

    finally:
        db_generator.close()
