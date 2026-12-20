
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator


class AgentDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["tool_call", "final_answer"]

    tool: str | None = None
    arguments: dict[str, Any] | None = None
    answer: str | None = None

    @model_validator(mode="after")
    def validate_decision(self):

        if self.action == "tool_call":
            if not self.tool or self.arguments is None:
                raise ValueError(
                    "Tool calls require a tool name and arguments"
                )

            if self.answer is not None:
                raise ValueError(
                    "Tool calls cannot include a final answer"
                )

        elif self.action == "final_answer":
            if not self.answer or not self.answer.strip():
                raise ValueError(
                    "Final answers require an answer"
                )

            if self.tool is not None or self.arguments is not None:
                raise ValueError(
                    "Final answers cannot include tool calls"
                )

        return self
