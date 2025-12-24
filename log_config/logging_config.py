"""Structured logging configuration."""

import json
import logging
from datetime import datetime
from typing import Any, Dict

from core.config import get_settings

settings = get_settings()


class JSONFormatter(logging.Formatter):
    """JSON formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON."""
        log_data: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "component": record.name,
            "message": record.getMessage(),
        }

        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        # Add extra fields if present
        if hasattr(record, "context"):
            log_data["context"] = record.context

        return json.dumps(log_data)


def setup_logging() -> None:
    """Set up structured logging for the application."""
    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, settings.app_log_level))

    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Create console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, settings.app_log_level))

    # Set formatter
    if settings.log_format == "json":
        formatter = JSONFormatter()
    else:
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )

    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)


def get_logger(name: str) -> logging.LoggerAdapter:
    """Get a logger instance."""
    logger = logging.getLogger(name)
    return logging.LoggerAdapter(logger, {})


class LoggerContext:
    """Context manager for adding context to logs."""

    def __init__(self, logger: logging.LoggerAdapter, context: Dict[str, Any]) -> None:
        """Initialize logger context."""
        self.logger = logger
        self.context = context

    def __enter__(self) -> "LoggerContext":
        """Enter context."""
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Exit context."""
        pass

    def info(self, message: str) -> None:
        """Log info message with context."""
        self.logger.info(message, extra={"context": self.context})

    def error(self, message: str) -> None:
        """Log error message with context."""
        self.logger.error(message, extra={"context": self.context})

    def warning(self, message: str) -> None:
        """Log warning message with context."""
        self.logger.warning(message, extra={"context": self.context})

    def debug(self, message: str) -> None:
        """Log debug message with context."""
        self.logger.debug(message, extra={"context": self.context})
