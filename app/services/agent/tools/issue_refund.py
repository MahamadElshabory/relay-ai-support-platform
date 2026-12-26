
import json
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.dependencies import TenantContext
from app.models.order import Order
from app.models.approval_request import ApprovalRequest
from app.services.agent.runner import AgentTool
from app.services.agent.db_timeout import apply_agent_statement_timeout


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


def build_issue_refund_tool(
    *,
    ctx: TenantContext,
    db: Session,
) -> AgentTool:

    def execute(args: BaseModel) -> str:
        validated = IssueRefundArgs.model_validate(args)

        apply_agent_statement_timeout(db)
        
        # Step 1: Find the order within the
        # authenticated tenant only.
        order = (
            db.query(Order)
            .filter(
                Order.tenant_id == ctx.tenant_id,
                Order.order_number == validated.order_id,
            )
            .first()
        )

        if order is None:
            return json.dumps({
                "error": "order_not_found",
                "refund_issued": False,
                "approval_request_created": False,
            })

        # Step 2: Create a PENDING approval request.
        # This does not issue a refund.
        approval = ApprovalRequest(
            tenant_id=ctx.tenant_id,
            order_id=order.id,
            requested_by_user_id=ctx.user_id,
            amount=validated.amount,
            currency=validated.currency,
            reason=validated.reason,
            status="pending",
        )

        try:
            db.add(approval)
            db.commit()
            db.refresh(approval)
        except Exception:
            db.rollback()
            raise

        # Step 3: Return the approval request ID.
        return json.dumps({
            "status": "requires_human_approval",
            "approval_request_id": approval.id,
            "approval_request_created": True,
            "refund_issued": False,
            "message": (
                "The refund request is pending "
                "human approval. No refund "
                "has been issued."
            ),
        })

    return AgentTool(
        name="issue_refund",
        args_schema=IssueRefundArgs,
        execute=execute,
    )
