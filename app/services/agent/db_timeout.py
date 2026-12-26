
from math import floor

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.agent.deadline import (
    has_active_deadline,
    remaining_seconds,
)


def apply_agent_statement_timeout(
    db: Session,
) -> None:

    # No active agent run means there is
    # no agent deadline to enforce.
    if not has_active_deadline():
        return

    # PostgreSQL supports statement_timeout.
    # SQLite does not.
    if db.get_bind().dialect.name != "postgresql":
        return

    timeout_ms = max(
        1,
        floor(remaining_seconds() * 1000),
    )

    db.execute(
        text(
            "SELECT set_config("
            "'statement_timeout', "
            ":timeout_value, "
            "true)"
        ),
        {
            "timeout_value": f"{timeout_ms}ms",
        },
    )
