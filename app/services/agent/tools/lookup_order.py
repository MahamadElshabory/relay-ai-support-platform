
import json

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.dependencies import TenantContext
from app.models.order import Order
from app.services.agent.runner import AgentTool
from app.services.agent.db_timeout import (
    apply_agent_statement_timeout,
)


class LookupOrderArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: str = Field(
        min_length=1,
        max_length=50,
        strict=True,
    )


def build_lookup_order_tool(
    *,
    ctx: TenantContext,
    db: Session,
) -> AgentTool:

    def execute(args: BaseModel) -> str:
        validated = LookupOrderArgs.model_validate(args)
        
        
        # to PostgreSQL queries.
        apply_agent_statement_timeout(db)
        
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
                "error": "order_not_found"
            })

        return json.dumps({
            "order_id": order.order_number,
            "status": order.status,
        })

    return AgentTool(
        name="lookup_order",
        args_schema=LookupOrderArgs,
        execute=execute,
    )
