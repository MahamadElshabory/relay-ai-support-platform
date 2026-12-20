
import json
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.services.agent.runner import AgentTool


class IssueRefundArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str = Field(
        min_length=1,
        max_length=50,
    )

    amount: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2,
    )

    currency: str = Field(
        pattern=r"^[A-Z]{3}$",
    )

    reason: str = Field(
        min_length=3,
        max_length=500,
    )


def build_issue_refund_tool() -> AgentTool:

    def execute(args: BaseModel) -> str:
        # Validate the requested refund.
        IssueRefundArgs.model_validate(args)

        # No database mutation or payment API call.
        # Human approval has not been implemented yet.
        return json.dumps({
            "status": "requires_human_approval",
            "refund_issued": False,
            "approval_request_created": False,
            "message": (
                "No refund has been issued. "
                "Human approval is required."
            ),
        })

    return AgentTool(
        name="issue_refund",
        args_schema=IssueRefundArgs,
        execute=execute,
    )
