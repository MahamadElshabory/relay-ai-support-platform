
from contextvars import ContextVar, Token
from math import isfinite
from time import monotonic
import httpx



class AgentRunTimeout(TimeoutError):
    pass


_current_deadline: ContextVar[float | None] = (
    ContextVar("agent_deadline", default=None)
)


def set_deadline(deadline: float) -> Token:
    return _current_deadline.set(deadline)


def reset_deadline(token: Token) -> None:
    _current_deadline.reset(token)


def remaining_seconds(
    configured_timeout: float | None = None,
) -> float:
    """
    Return the smaller of:
    - the configured operation timeout
    - the remaining agent run budget
    """

    if configured_timeout is not None:
        if (
            not isfinite(configured_timeout)
            or configured_timeout <= 0
        ):
            raise ValueError(
                "configured_timeout must be positive"
            )

    deadline = _current_deadline.get()

    if deadline is None:
        if configured_timeout is None:
            raise RuntimeError(
                "No active deadline or configured timeout"
            )
        return configured_timeout

    remaining = deadline - monotonic()

    if remaining <= 0:
        raise AgentRunTimeout(
            "Agent run deadline exceeded"
        )

    if configured_timeout is None:
        return remaining

    return min(remaining, configured_timeout)





def bounded_httpx_timeout(
    configured: httpx.Timeout,
) -> httpx.Timeout:

    # Requests outside AgentRunner keep
    # their normal configured timeouts.
    if not has_active_deadline():
        return configured

    remaining = remaining_seconds()

    def bound(value: float | None) -> float:
        if value is None:
            return remaining
        return min(value, remaining)

    return httpx.Timeout(
        connect=bound(configured.connect),
        read=bound(configured.read),
        write=bound(configured.write),
        pool=bound(configured.pool),
    )



def has_active_deadline() -> bool:
    return _current_deadline.get() is not None