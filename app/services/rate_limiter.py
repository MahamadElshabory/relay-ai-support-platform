
import time
from functools import lru_cache

from redis import Redis

from app.core.config import get_settings


class TenantRateLimiter:
    MAX_REQUESTS = 60
    WINDOW_SECONDS = 60

    # Atomically increment the counter and set its expiry.
    INCREMENT_SCRIPT = """
    local count = redis.call('INCR', KEYS[1])

    if count == 1 then
        redis.call('EXPIRE', KEYS[1], ARGV[1])
    end

    return count
    """

    def __init__(
        self,
        client: Redis,
        max_requests: int = MAX_REQUESTS,
        window_seconds: int = WINDOW_SECONDS,
    ):
        if max_requests < 1 or window_seconds < 1:
            raise ValueError("Rate limits must be positive")

        self.client = client
        self.max_requests = max_requests
        self.window_seconds = window_seconds

    def check(self, tenant_id: str):
        now = int(time.time())

        window_id = now // self.window_seconds

        key = f"relay:rate:{tenant_id}:{window_id}"

        count = self.client.eval(
            self.INCREMENT_SCRIPT,
            1,
            key,
            self.window_seconds * 2,
        )

        allowed = count <= self.max_requests
        remaining = max(0, self.max_requests - count)

        retry_after = (
            0 if allowed
            else self.window_seconds
            - (now % self.window_seconds)
        )

        return {
            "allowed": allowed,
            "remaining": remaining,
            "retry_after": retry_after,
        }


@lru_cache(maxsize=1)
def get_rate_limiter():
    client = Redis.from_url(
        get_settings().redis_url,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
    )

    return TenantRateLimiter(client)
