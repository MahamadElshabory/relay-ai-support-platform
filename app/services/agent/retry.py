
import time
from collections.abc import Callable
from typing import TypeVar

import httpx


T = TypeVar("T")

RETRYABLE_STATUS_CODES = {
    408, 429, 500, 502, 503, 504
}


def is_transient_error(exc: Exception) -> bool:
    if isinstance(
        exc,
        (
            httpx.TimeoutException,
            httpx.NetworkError,
            httpx.RemoteProtocolError,
            TimeoutError,
            ConnectionError,
        ),
    ):
        return True

    if isinstance(exc, httpx.HTTPStatusError):
        return (
            exc.response.status_code
            in RETRYABLE_STATUS_CODES
        )

    return False


def retry_transient(
    operation: Callable[[], T],
    *,
    max_retries: int,
    check_deadline: Callable[[], None],
) -> T:
    if not 0 <= max_retries <= 3:
        raise ValueError(
            "max_retries must be between 0 and 3"
        )

    for attempt in range(max_retries + 1):
        # Keep the run's total time budget enforced.
        check_deadline()

        try:
            result = operation()

        except Exception as exc:
            if (
                not is_transient_error(exc)
                or attempt >= max_retries
            ):
                raise

            check_deadline()

            # Small exponential backoff.
            time.sleep(0.1 * (2 ** attempt))
            continue

        # Deliberately outside the except block:
        # never retry a successful operation just
        # because its deadline check subsequently fails.
        check_deadline()
        return result

    raise RuntimeError("Unexpected retry state")
