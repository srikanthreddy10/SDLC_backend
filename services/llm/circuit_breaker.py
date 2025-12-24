"""Circuit breaker pattern for LLM service resilience."""

import time
from enum import Enum
from typing import Callable, Optional, TypeVar

from log_config import get_logger

logger = get_logger(__name__)

T = TypeVar("T")


class CircuitState(Enum):
    """Circuit breaker states."""

    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if service recovered


class CircuitBreaker:
    """Circuit breaker for handling cascading failures.

    Implements the circuit breaker pattern to prevent cascading failures
    when the LLM service is degraded or unavailable.

    States:
    - CLOSED: Normal operation, requests pass through
    - OPEN: Service failing, requests rejected immediately
    - HALF_OPEN: Testing if service recovered, allow limited requests

    Transitions:
    - CLOSED -> OPEN: When failure_threshold exceeded
    - OPEN -> HALF_OPEN: After recovery_timeout seconds
    - HALF_OPEN -> CLOSED: When test request succeeds
    - HALF_OPEN -> OPEN: When test request fails
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 60,
        expected_exception: type = Exception,
        name: str = "CircuitBreaker",
    ) -> None:
        """Initialize circuit breaker.

        Args:
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Seconds to wait before attempting recovery
            expected_exception: Exception type to catch
            name: Name for logging
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.name = name

        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time: Optional[float] = None
        self.last_state_change_time = time.time()

    def call(self, func: Callable[..., T], *args, **kwargs) -> T:
        """Execute function with circuit breaker protection.

        Args:
            func: Function to execute
            *args: Positional arguments
            **kwargs: Keyword arguments

        Returns:
            Function result

        Raises:
            CircuitBreakerOpen: If circuit is open
            Exception: Original exception from func
        """
        if self.state == CircuitState.OPEN:
            if self._should_attempt_reset():
                self.state = CircuitState.HALF_OPEN
                logger.info(
                    f"{self.name}: Attempting recovery (HALF_OPEN)",
                    extra={"context": {"state": self.state.value}},
                )
            else:
                raise CircuitBreakerOpen(
                    f"{self.name} is OPEN. Service unavailable."
                )

        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except self.expected_exception as e:
            self._on_failure()
            raise

    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt recovery."""
        if self.last_failure_time is None:
            return False

        elapsed = time.time() - self.last_failure_time
        return elapsed >= self.recovery_timeout

    def _on_success(self) -> None:
        """Handle successful call."""
        if self.state == CircuitState.HALF_OPEN:
            logger.info(
                f"{self.name}: Recovery successful (CLOSED)",
                extra={"context": {"state": CircuitState.CLOSED.value}},
            )
            self.state = CircuitState.CLOSED
            self.failure_count = 0
            self.last_failure_time = None

    def _on_failure(self) -> None:
        """Handle failed call."""
        self.failure_count += 1
        self.last_failure_time = time.time()

        logger.warning(
            f"{self.name}: Failure {self.failure_count}/{self.failure_threshold}",
            extra={
                "context": {
                    "failure_count": self.failure_count,
                    "threshold": self.failure_threshold,
                    "state": self.state.value,
                }
            },
        )

        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN
            logger.error(
                f"{self.name}: Circuit OPEN (threshold exceeded)",
                extra={
                    "context": {
                        "failure_count": self.failure_count,
                        "recovery_timeout": self.recovery_timeout,
                    }
                },
            )

    def get_state(self) -> str:
        """Get current circuit state."""
        return self.state.value

    def get_metrics(self) -> dict:
        """Get circuit breaker metrics."""
        return {
            "state": self.state.value,
            "failure_count": self.failure_count,
            "failure_threshold": self.failure_threshold,
            "recovery_timeout": self.recovery_timeout,
            "last_failure_time": self.last_failure_time,
            "time_since_state_change": time.time() - self.last_state_change_time,
        }


class CircuitBreakerOpen(Exception):
    """Exception raised when circuit breaker is open."""

    pass
