
import json

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.dependencies import TenantContext
from app.models.ticket import Ticket
from app.models.ticket_message import TicketMessage
from app.repositories.tenant import TenantRepository
from app.services.agent.runner import AgentTool
from app.services.agent.db_timeout import apply_agent_statement_timeout


class TicketHistoryArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticket_id: str = Field(min_length=1)


def build_ticket_history_tool(
    *,
    ctx: TenantContext,
    db: Session,
) -> AgentTool:

    def execute(args: BaseModel) -> str:
        validated = TicketHistoryArgs.model_validate(args)

        # First verify that this tenant owns the ticket.
        repo = TenantRepository(db, ctx)

        ticket = repo.get(
            Ticket,
            validated.ticket_id,
        )

        if ticket is None:
            return json.dumps({
                "error": "ticket_not_found"
            })

        apply_agent_statement_timeout(db)
        
        # Read messages only for the authenticated tenant.
        messages = (
            db.query(TicketMessage)
            .filter(
                TicketMessage.tenant_id == ctx.tenant_id,
                TicketMessage.ticket_id == ticket.id,
            )
            .order_by(
                TicketMessage.created_at.asc(),
                TicketMessage.id.asc(),
            )
            .all()
        )

        return json.dumps({
            "ticket_id": ticket.id,
            "subject": ticket.subject,
            "messages": [
                {"body": message.body}
                for message in messages
            ],
        })

    return AgentTool(
        name="get_ticket_history",
        args_schema=TicketHistoryArgs,
        execute=execute,
    )
