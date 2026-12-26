
from time import monotonic

import httpx
import pytest

from app.services.agent.deadline import (
    AgentRunTimeout,
    set_deadline,
    reset_deadline,
    remaining_seconds,
    bounded_httpx_timeout,
)


def test_operation_timeout_is_capped():
    token = set_deadline(monotonic() + 10)

    try:
        timeout = remaining_seconds(30)

        assert 0 < timeout <= 10
    finally:
        reset_deadline(token)


def test_shorter_operation_timeout_is_preserved():
    token = set_deadline(monotonic() + 10)

    try:
        timeout = remaining_seconds(2)

        assert 0 < timeout <= 2
    finally:
        reset_deadline(token)


def test_expired_deadline_raises():
    token = set_deadline(monotonic() - 1)

    try:
        with pytest.raises(AgentRunTimeout):
            remaining_seconds(30)
    finally:
        reset_deadline(token)


def test_httpx_timeout_respects_budget():
    token = set_deadline(monotonic() + 5)

    try:
        timeout = bounded_httpx_timeout(
            httpx.Timeout(60)
        )

        assert 0 < timeout.connect <= 5
        assert 0 < timeout.read <= 5
        assert 0 < timeout.write <= 5
        assert 0 < timeout.pool <= 5
    finally:
        reset_deadline(token)


def test_deadline_is_reset_after_run():
    token = set_deadline(monotonic() + 5)

    reset_deadline(token)

    # Outside an agent run, use the configured
    # operation timeout unchanged.
    assert remaining_seconds(30) == 30


def test_invalid_timeout_is_rejected():
    with pytest.raises(ValueError):
        remaining_seconds(-1)



def test_httpx_timeout_without_agent_deadline():
    configured = httpx.Timeout(60.0)

    timeout = bounded_httpx_timeout(configured)

    assert timeout.connect == 60.0
    assert timeout.read == 60.0
    assert timeout.write == 60.0
    assert timeout.pool == 60.0
