
import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.api.dependencies import TenantContext
from app.models.agent_audit import AgentRun, AgentStep


class AgentAuditRecorder:

    def __init__(self, db: Session, ctx: TenantContext):
        self.db = db
        self.ctx = ctx
        self.run_id: str | None = None
        self.next_step = 1

    def start(self, request_text: str) -> str:
        if self.run_id is not None:
            raise RuntimeError("Audit run already started")

        run = AgentRun(
            tenant_id=self.ctx.tenant_id,
            user_id=self.ctx.user_id,
            request_text=request_text,
            status="running",
        )

        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)

        self.run_id = run.id
        return run.id

    def record(
        self,
        event_type: str,
        details: dict,
        tool_name: str | None = None,
    ) -> None:
        if self.run_id is None:
            raise RuntimeError("Audit run not started")

        step = AgentStep(
            run_id=self.run_id,
            tenant_id=self.ctx.tenant_id,
            step_number=self.next_step,
            event_type=event_type,
            tool_name=tool_name,
            details=json.dumps(
                details,
                ensure_ascii=False,
                default=str,
            ),
        )

        self.db.add(step)
        self.db.commit()
        self.next_step += 1

    def finish(
        self,
        status: str,
        final_answer: str | None = None,
    ) -> None:
        if self.run_id is None:
            raise RuntimeError("Audit run not started")

        if status not in {"completed", "failed"}:
            raise ValueError("Invalid agent run status")

        run = (
            self.db.query(AgentRun)
            .filter(
                AgentRun.id == self.run_id,
                AgentRun.tenant_id == self.ctx.tenant_id,
            )
            .one()
        )

        run.status = status
        run.final_answer = final_answer
        run.finished_at = datetime.now(timezone.utc)

        self.db.commit()
