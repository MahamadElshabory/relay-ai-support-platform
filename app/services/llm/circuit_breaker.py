
import time
from enum import Enum
from threading import Lock
from collections.abc import Callable


class CircuitState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:

    def __init__(
        self,
        failure_threshold: int = 3,
        recovery_timeout: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be positive")

        if recovery_timeout <= 0:
            raise ValueError("recovery_timeout must be positive")

        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.clock = clock

        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.opened_at = None

        self.lock = Lock()

    def allow_request(self) -> bool:

        with self.lock:

            if self.state == CircuitState.CLOSED:
                return True

            if self.state == CircuitState.OPEN:

                elapsed = self.clock() - self.opened_at

                if elapsed >= self.recovery_timeout:
                    self.state = CircuitState.HALF_OPEN
                    return True

                return False

            # Only one request is allowed during HALF_OPEN.
            return False

    def record_success(self):

        with self.lock:
            self.state = CircuitState.CLOSED
            self.failure_count = 0
            self.opened_at = None

    def record_failure(self):

        with self.lock:

            if self.state == CircuitState.HALF_OPEN:
                self._open()
                return

            if self.state == CircuitState.CLOSED:

                self.failure_count += 1

                if self.failure_count >= self.failure_threshold:
                    self._open()

    def record_neutral(self):

        # Release a half-open probe if a request is cancelled
        # or ends without a completed success/failure result.
        with self.lock:

            if self.state == CircuitState.HALF_OPEN:
                self._open()

    def _open(self):

        self.state = CircuitState.OPEN
        self.opened_at = self.clock()
