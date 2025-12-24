"""Adaptive timeout detection for LLM services."""

import time
from typing import Optional

from log_config import get_logger

logger = get_logger(__name__)


class TimeoutDetector:
    """Detects appropriate timeout based on LLM provider and hardware.

    Measures response times to determine if the LLM is running on:
    - GPU (fast): 2-5 seconds
    - CPU (slow): 50-60 seconds
    - Cloud (medium): 5-10 seconds

    Automatically adjusts timeout based on detected speed.
    """

    def __init__(
        self,
        provider: str,
        model: str,
        base_timeout: float = 30.0,
        cpu_timeout: float = 120.0,
        cloud_timeout: float = 30.0,
    ) -> None:
        """Initialize timeout detector.

        Args:
            provider: LLM provider (openai, anthropic, ollama)
            model: Model name
            base_timeout: Timeout for fast providers (GPU/Cloud)
            cpu_timeout: Timeout for CPU-based inference
            cloud_timeout: Timeout for cloud providers
        """
        self.provider = provider
        self.model = model
        self.base_timeout = base_timeout
        self.cpu_timeout = cpu_timeout
        self.cloud_timeout = cloud_timeout

        self.detected_timeout: Optional[float] = None
        self.response_times: list[float] = []
        self.max_samples = 10
        self.is_calibrated = False

    def get_timeout(self) -> float:
        """Get appropriate timeout for current provider.

        Returns:
            Timeout in seconds
        """
        if self.detected_timeout is not None:
            return self.detected_timeout

        # Default timeouts by provider
        if self.provider == "openai":
            return self.base_timeout
        elif self.provider == "anthropic":
            return self.base_timeout
        elif self.provider == "ollama":
            # Ollama needs detection (could be GPU or CPU)
            return self.cpu_timeout  # Conservative default
        else:
            return self.base_timeout

    def record_response_time(self, elapsed_time: float) -> None:
        """Record a response time for calibration.

        Args:
            elapsed_time: Time taken for LLM response in seconds
        """
        self.response_times.append(elapsed_time)

        logger.debug(
            f"Recorded response time: {elapsed_time:.2f}s",
            extra={
                "context": {
                    "provider": self.provider,
                    "model": self.model,
                    "samples": len(self.response_times),
                }
            },
        )

        # Calibrate after collecting enough samples
        if len(self.response_times) >= self.max_samples and not self.is_calibrated:
            self._calibrate()

    def _calibrate(self) -> None:
        """Calibrate timeout based on collected response times."""
        if not self.response_times:
            return

        avg_time = sum(self.response_times) / len(self.response_times)
        max_time = max(self.response_times)
        min_time = min(self.response_times)

        # Detect hardware based on response time
        if avg_time < 10:  # Fast (GPU or Cloud)
            self.detected_timeout = self.base_timeout
            hardware = "GPU/Cloud"
        elif avg_time < 30:  # Medium (Cloud or fast CPU)
            self.detected_timeout = self.cloud_timeout
            hardware = "Cloud/Fast CPU"
        else:  # Slow (CPU)
            self.detected_timeout = self.cpu_timeout
            hardware = "CPU"

        self.is_calibrated = True

        logger.info(
            f"Timeout calibrated for {hardware}",
            extra={
                "context": {
                    "provider": self.provider,
                    "model": self.model,
                    "avg_time": f"{avg_time:.2f}s",
                    "min_time": f"{min_time:.2f}s",
                    "max_time": f"{max_time:.2f}s",
                    "detected_timeout": f"{self.detected_timeout:.2f}s",
                    "hardware": hardware,
                }
            },
        )

    def get_metrics(self) -> dict:
        """Get timeout detection metrics.

        Returns:
            Dictionary with metrics
        """
        avg_time = (
            sum(self.response_times) / len(self.response_times)
            if self.response_times
            else 0
        )

        return {
            "provider": self.provider,
            "model": self.model,
            "detected_timeout": self.detected_timeout,
            "is_calibrated": self.is_calibrated,
            "samples_collected": len(self.response_times),
            "avg_response_time": f"{avg_time:.2f}s",
            "min_response_time": f"{min(self.response_times):.2f}s" if self.response_times else "N/A",
            "max_response_time": f"{max(self.response_times):.2f}s" if self.response_times else "N/A",
        }
