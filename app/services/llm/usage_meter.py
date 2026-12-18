
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.usage_event import UsageEvent
from collections.abc import Callable
from app.db.session import SessionLocal



def record_usage(
    db: Session,
    tenant_id: str,
    model: str,
    status: str,
    latency_ms: int,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    estimated_cost_usd: Decimal | None = None,
    prompt_version: str | None = None,
) -> UsageEvent:

    event = UsageEvent(
        tenant_id=tenant_id,
        model=model,
        status=status,
        latency_ms=latency_ms,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        estimated_cost_usd=estimated_cost_usd,
        prompt_version=prompt_version,
    )

    db.add(event)
    db.commit()
    db.refresh(event)

    return event


def build_usage_recorder(
    session_factory: Callable[[], Session],
) -> Callable[..., None]:

    def recorder(**usage):

        with session_factory() as db:
            record_usage(
                db=db,
                **usage,
            )

    return recorder


def get_usage_recorder():
    return build_usage_recorder(SessionLocal)
