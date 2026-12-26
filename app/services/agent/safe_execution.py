
import logging
from dataclasses import dataclass
from typing import Literal

import httpx
from pydantic import ValidationError

from app.services.agent.runner import (
    AgentRunner,
    AgentRunTimeout,
    AgentStepLimitExceeded,
    AgentArgumentRepairFailed,
)
from app.services.agent.permissions import (
    ToolPermissionDenied,
)


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AgentExecutionResult:
    status: Literal["completed", "failed"]
    answer: str | None = None
    error_code: str | None = None


def run_agent_safely(
    runner: AgentRunner,
    message: str,
) -> AgentExecutionResult:
    try:
        answer = runner.run(message)

        return AgentExecutionResult(
            status="completed",
            answer=answer,
        )

    except ToolPermissionDenied:
        error_code = "permission_denied"

    except AgentRunTimeout:
        error_code = "agent_timeout"

    except AgentStepLimitExceeded:
        error_code = "step_limit_exceeded"

    except AgentArgumentRepairFailed:
        error_code = "invalid_tool_arguments"

    except httpx.TimeoutException:
        error_code = "dependency_timeout"

    except (
        httpx.NetworkError,
        httpx.RemoteProtocolError,
        ConnectionError,
        TimeoutError,
    ):
        error_code = "dependency_unavailable"

    except (ValidationError, ValueError):
        error_code = "invalid_agent_output"

    except Exception as exc:
        # Do not return raw exception messages.
        logger.warning(
            "Unexpected agent failure: %s",
            type(exc).__name__,
        )
        error_code = "internal_failure"

    return AgentExecutionResult(
        status="failed",
        error_code=error_code,
    )
