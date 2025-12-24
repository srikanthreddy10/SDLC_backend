"""
Retry utility module for implementing exponential backoff retry logic.

Provides reusable retry decorators and functions for:
- LLM API calls
- GitHub API calls
- Email delivery
- Webhook retries
"""

import asyncio
import logging
import random
from typing import Callable, TypeVar, Any, Optional
from functools import wraps

logger = logging.getLogger(__name__)

T = TypeVar("T")


class RetryConfig:
    """Configuration for retry logic"""

    def __init__(
        self,
        max_retries: int = 3,
        initial_delay: float = 2.0,
        max_delay: float = 8.0,
        backoff_multiplier: float = 2.0,
        jitter: bool = True,
    ):
        """
        Initialize retry configuration.

        Args:
            max_retries: Maximum number of retry attempts (default: 3)
            initial_delay: Initial delay in seconds (default: 2.0)
            max_delay: Maximum delay in seconds (default: 8.0)
            backoff_multiplier: Multiplier for exponential backoff (default: 2.0)
            jitter: Whether to add jitter to delays (default: True)
        """
        self.max_retries = max_retries
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.backoff_multiplier = backoff_multiplier
        self.jitter = jitter

    def calculate_delay(self, attempt: int) -> float:
        """
        Calculate delay for a retry attempt using exponential backoff.

        Args:
            attempt: Attempt number (0-based)

        Returns:
            Delay in seconds
        """
        # Exponential backoff: initial_delay * (multiplier ^ attempt)
        delay = self.initial_delay * (self.backoff_multiplier ** attempt)

        # Cap at max delay
        delay = min(delay, self.max_delay)

        # Add jitter (±10% of delay)
        if self.jitter:
            jitter_amount = delay * 0.1 * (random.random() * 2 - 1)
            delay = max(delay + jitter_amount, self.initial_delay)

        return delay


# Predefined retry configurations
RETRY_CONFIG_LLM = RetryConfig(
    max_retries=3,
    initial_delay=2.0,
    max_delay=8.0,
    backoff_multiplier=2.0,
    jitter=True,
)

RETRY_CONFIG_GITHUB = RetryConfig(
    max_retries=3,
    initial_delay=2.0,
    max_delay=8.0,
    backoff_multiplier=2.0,
    jitter=True,
)

RETRY_CONFIG_EMAIL = RetryConfig(
    max_retries=3,
    initial_delay=2.0,
    max_delay=8.0,
    backoff_multiplier=2.0,
    jitter=True,
)

RETRY_CONFIG_WEBHOOK = RetryConfig(
    max_retries=5,
    initial_delay=2.0,
    max_delay=60.0,
    backoff_multiplier=2.0,
    jitter=True,
)


def retry_sync(
    config: RetryConfig,
    operation_name: str = "operation",
    retryable_exceptions: tuple = (Exception,),
) -> Callable:
    """
    Decorator for synchronous functions with retry logic.

    Args:
        config: RetryConfig instance
        operation_name: Name of operation for logging
        retryable_exceptions: Tuple of exceptions to retry on

    Returns:
        Decorated function
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            last_error = None

            for attempt in range(config.max_retries + 1):
                try:
                    logger.debug(
                        f"Executing {operation_name}",
                        extra={
                            "attempt": attempt + 1,
                            "max_retries": config.max_retries,
                        },
                    )

                    result = func(*args, **kwargs)
                    return result

                except retryable_exceptions as e:
                    last_error = e

                    if attempt < config.max_retries:
                        delay = config.calculate_delay(attempt)
                        logger.warning(
                            f"{operation_name} failed (attempt {attempt + 1}/{config.max_retries + 1}), "
                            f"retrying in {delay:.1f}s: {str(e)}",
                            extra={
                                "attempt": attempt + 1,
                                "delay": delay,
                                "error": str(e),
                            },
                        )
                        asyncio.run(asyncio.sleep(delay))
                    else:
                        logger.error(
                            f"{operation_name} failed after {config.max_retries + 1} attempts: {str(e)}",
                            extra={
                                "attempts": config.max_retries + 1,
                                "error": str(e),
                            },
                            exc_info=True,
                        )

            raise last_error

        return wrapper

    return decorator


def retry_async(
    config: RetryConfig,
    operation_name: str = "operation",
    retryable_exceptions: tuple = (Exception,),
) -> Callable:
    """
    Decorator for asynchronous functions with retry logic.

    Args:
        config: RetryConfig instance
        operation_name: Name of operation for logging
        retryable_exceptions: Tuple of exceptions to retry on

    Returns:
        Decorated function
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_error = None

            for attempt in range(config.max_retries + 1):
                try:
                    logger.debug(
                        f"Executing {operation_name}",
                        extra={
                            "attempt": attempt + 1,
                            "max_retries": config.max_retries,
                        },
                    )

                    result = await func(*args, **kwargs)
                    return result

                except retryable_exceptions as e:
                    last_error = e

                    if attempt < config.max_retries:
                        delay = config.calculate_delay(attempt)
                        logger.warning(
                            f"{operation_name} failed (attempt {attempt + 1}/{config.max_retries + 1}), "
                            f"retrying in {delay:.1f}s: {str(e)}",
                            extra={
                                "attempt": attempt + 1,
                                "delay": delay,
                                "error": str(e),
                            },
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.error(
                            f"{operation_name} failed after {config.max_retries + 1} attempts: {str(e)}",
                            extra={
                                "attempts": config.max_retries + 1,
                                "error": str(e),
                            },
                            exc_info=True,
                        )

            raise last_error

        return wrapper

    return decorator


async def execute_with_retry_async(
    func: Callable[..., Any],
    config: RetryConfig,
    operation_name: str = "operation",
    retryable_exceptions: tuple = (Exception,),
    *args: Any,
    **kwargs: Any,
) -> Any:
    """
    Execute an async function with retry logic.

    Args:
        func: Async function to execute
        config: RetryConfig instance
        operation_name: Name of operation for logging
        retryable_exceptions: Tuple of exceptions to retry on
        *args: Positional arguments for func
        **kwargs: Keyword arguments for func

    Returns:
        Result from func

    Raises:
        Exception: If all retries fail
    """
    last_error = None

    for attempt in range(config.max_retries + 1):
        try:
            logger.debug(
                f"Executing {operation_name}",
                extra={
                    "attempt": attempt + 1,
                    "max_retries": config.max_retries,
                },
            )

            result = await func(*args, **kwargs)
            return result

        except retryable_exceptions as e:
            last_error = e

            if attempt < config.max_retries:
                delay = config.calculate_delay(attempt)
                logger.warning(
                    f"{operation_name} failed (attempt {attempt + 1}/{config.max_retries + 1}), "
                    f"retrying in {delay:.1f}s: {str(e)}",
                    extra={
                        "attempt": attempt + 1,
                        "delay": delay,
                        "error": str(e),
                    },
                )
                await asyncio.sleep(delay)
            else:
                logger.error(
                    f"{operation_name} failed after {config.max_retries + 1} attempts: {str(e)}",
                    extra={
                        "attempts": config.max_retries + 1,
                        "error": str(e),
                    },
                    exc_info=True,
                )

    raise last_error


def execute_with_retry_sync(
    func: Callable[..., T],
    config: RetryConfig,
    operation_name: str = "operation",
    retryable_exceptions: tuple = (Exception,),
    *args: Any,
    **kwargs: Any,
) -> T:
    """
    Execute a sync function with retry logic.

    Args:
        func: Sync function to execute
        config: RetryConfig instance
        operation_name: Name of operation for logging
        retryable_exceptions: Tuple of exceptions to retry on
        *args: Positional arguments for func
        **kwargs: Keyword arguments for func

    Returns:
        Result from func

    Raises:
        Exception: If all retries fail
    """
    last_error = None

    for attempt in range(config.max_retries + 1):
        try:
            logger.debug(
                f"Executing {operation_name}",
                extra={
                    "attempt": attempt + 1,
                    "max_retries": config.max_retries,
                },
            )

            result = func(*args, **kwargs)
            return result

        except retryable_exceptions as e:
            last_error = e

            if attempt < config.max_retries:
                delay = config.calculate_delay(attempt)
                logger.warning(
                    f"{operation_name} failed (attempt {attempt + 1}/{config.max_retries + 1}), "
                    f"retrying in {delay:.1f}s: {str(e)}",
                    extra={
                        "attempt": attempt + 1,
                        "delay": delay,
                        "error": str(e),
                    },
                )
                import time

                time.sleep(delay)
            else:
                logger.error(
                    f"{operation_name} failed after {config.max_retries + 1} attempts: {str(e)}",
                    extra={
                        "attempts": config.max_retries + 1,
                        "error": str(e),
                    },
                    exc_info=True,
                )

    raise last_error
