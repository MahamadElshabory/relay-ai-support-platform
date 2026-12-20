
import pytest
from pydantic import ValidationError

from app.schemas.agent.schemas import AgentDecision

def test_valid_tool_call():
    decision = AgentDecision(
        action="tool_call",
        tool="lookup_order",
        arguments={"order_id": "123"},
    )

    assert decision.tool == "lookup_order"


def test_valid_final_answer():
    decision = AgentDecision(
        action="final_answer",
        answer="Your order has shipped.",
    )

    assert decision.answer == "Your order has shipped."


def test_tool_call_requires_tool():
    with pytest.raises(ValidationError):
        AgentDecision(
            action="tool_call",
            arguments={"order_id": "123"},
        )


def test_final_answer_requires_answer():
    with pytest.raises(ValidationError):
        AgentDecision(action="final_answer")


def test_invalid_action():
    with pytest.raises(ValidationError):
        AgentDecision(action="delete_everything")


def test_unexpected_field_is_rejected():
    with pytest.raises(ValidationError):
        AgentDecision(
            action="final_answer",
            answer="Done",
            unrestricted_access=True,
        )
