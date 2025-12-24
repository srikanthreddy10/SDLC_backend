"""Metrics collection for LLM service monitoring."""

import time
from dataclasses import dataclass, field
from typing import Optional

from log_config import get_logger

logger = get_logger(__name__)


@dataclass
class LLMMetrics:
    """Metrics for LLM generation requests."""

    provider: str
    model: str
    start_time: float = field(default_factory=time.time)
    end_time: Optional[float] = None
    success: bool = False
    error: Optional[str] = None
    tokens_used: int = 0
    retries: int = 0
    timeout_used: float = 0.0

    @property
    def elapsed_time(self) -> float:
        """Get elapsed time in seconds."""
        end = self.end_time or time.time()
        return end - self.start_time

    def to_dict(self) -> dict:
        """Convert metrics to dictionary."""
        return {
            "provider": self.provider,
            "model": self.model,
            "elapsed_time": f"{self.elapsed_time:.2f}s",
            "success": self.success,
            "error": self.error,
            "tokens_used": self.tokens_used,
            "retries": self.retries,
            "timeout_used": f"{self.timeout_used:.2f}s",
        }


class LLMMetricsCollector:
    """Collects and aggregates LLM metrics."""

    def __init__(self, max_history: int = 100) -> None:
        """Initialize metrics collector.

        Args:
            max_history: Maximum number of metrics to keep in history
        """
        self.max_history = max_history
        self.metrics_history: list[LLMMetrics] = []
        self.total_requests = 0
        self.total_successes = 0
        self.total_failures = 0
        self.total_retries = 0

    def record_metric(self, metric: LLMMetrics) -> None:
        """Record a metric.

        Args:
            metric: LLMMetrics instance
        """
        self.metrics_history.append(metric)

        # Keep only recent metrics
        if len(self.metrics_history) > self.max_history:
            self.metrics_history = self.metrics_history[-self.max_history :]

        # Update aggregates
        self.total_requests += 1
        if metric.success:
            self.total_successes += 1
        else:
            self.total_failures += 1
        self.total_retries += metric.retries

        # Log metric
        logger.info(
            f"LLM request completed",
            extra={
                "context": {
                    "provider": metric.provider,
                    "model": metric.model,
                    "elapsed_time": f"{metric.elapsed_time:.2f}s",
                    "success": metric.success,
                    "retries": metric.retries,
                    "error": metric.error,
                }
            },
        )

    def get_success_rate(self) -> float:
        """Get success rate as percentage.

        Returns:
            Success rate (0-100)
        """
        if self.total_requests == 0:
            return 0.0
        return (self.total_successes / self.total_requests) * 100

    def get_average_response_time(self) -> float:
        """Get average response time in seconds.

        Returns:
            Average response time
        """
        if not self.metrics_history:
            return 0.0
        return sum(m.elapsed_time for m in self.metrics_history) / len(
            self.metrics_history
        )

    def get_average_retries(self) -> float:
        """Get average number of retries per request.

        Returns:
            Average retries
        """
        if self.total_requests == 0:
            return 0.0
        return self.total_retries / self.total_requests

    def get_metrics_by_provider(self, provider: str) -> dict:
        """Get metrics for specific provider.

        Args:
            provider: Provider name

        Returns:
            Dictionary with provider metrics
        """
        provider_metrics = [m for m in self.metrics_history if m.provider == provider]

        if not provider_metrics:
            return {}

        successes = sum(1 for m in provider_metrics if m.success)
        avg_time = sum(m.elapsed_time for m in provider_metrics) / len(
            provider_metrics
        )

        return {
            "provider": provider,
            "total_requests": len(provider_metrics),
            "successes": successes,
            "failures": len(provider_metrics) - successes,
            "success_rate": f"{(successes / len(provider_metrics) * 100):.1f}%",
            "avg_response_time": f"{avg_time:.2f}s",
        }

    def get_summary(self) -> dict:
        """Get summary of all metrics.

        Returns:
            Dictionary with summary metrics
        """
        return {
            "total_requests": self.total_requests,
            "total_successes": self.total_successes,
            "total_failures": self.total_failures,
            "success_rate": f"{self.get_success_rate():.1f}%",
            "avg_response_time": f"{self.get_average_response_time():.2f}s",
            "avg_retries": f"{self.get_average_retries():.2f}",
            "total_retries": self.total_retries,
        }

    def reset(self) -> None:
        """Reset all metrics."""
        self.metrics_history = []
        self.total_requests = 0
        self.total_successes = 0
        self.total_failures = 0
        self.total_retries = 0
        logger.info("LLM metrics reset")
