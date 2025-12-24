"""
Error tracking and monitoring for comprehensive error handling
Tracks errors, generates error reports, and monitors error patterns
"""

import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum

from errors.error_handler import ErrorCode

logger = logging.getLogger(__name__)


class ErrorCategory(str, Enum):
    """Error categories for tracking"""
    LLM = "llm"
    GITHUB = "github"
    DATABASE = "database"
    EMAIL = "email"
    REDIS = "redis"
    VALIDATION = "validation"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    RATE_LIMIT = "rate_limit"
    UNKNOWN = "unknown"


@dataclass
class ErrorMetric:
    """Metric for tracking error occurrences"""
    error_code: str
    category: ErrorCategory
    count: int = 0
    last_occurrence: Optional[datetime] = None
    first_occurrence: Optional[datetime] = None
    total_duration_ms: float = 0.0
    
    @property
    def average_duration_ms(self) -> float:
        """Calculate average duration"""
        if self.count == 0:
            return 0.0
        return self.total_duration_ms / self.count


@dataclass
class ErrorReport:
    """Report of error metrics"""
    timestamp: datetime
    total_errors: int
    errors_by_category: Dict[ErrorCategory, int] = field(default_factory=dict)
    errors_by_code: Dict[str, int] = field(default_factory=dict)
    top_errors: List[tuple] = field(default_factory=list)
    error_rate_per_minute: float = 0.0


class ErrorTracker:
    """Tracks and monitors errors"""
    
    def __init__(self, window_size_minutes: int = 60):
        """
        Initialize error tracker
        
        Args:
            window_size_minutes: Time window for tracking (default 60 minutes)
        """
        self.window_size_minutes = window_size_minutes
        self.metrics: Dict[str, ErrorMetric] = {}
        self.error_history: List[Dict[str, Any]] = []
        self.max_history_size = 10000
    
    def categorize_error(self, error_code: ErrorCode) -> ErrorCategory:
        """
        Categorize error based on error code
        
        Args:
            error_code: Error code
            
        Returns:
            ErrorCategory
        """
        code_value = error_code.value
        
        if "LLM" in code_value:
            return ErrorCategory.LLM
        elif "GITHUB" in code_value or "PR" in code_value:
            return ErrorCategory.GITHUB
        elif "DATABASE" in code_value or "TRANSACTION" in code_value:
            return ErrorCategory.DATABASE
        elif "EMAIL" in code_value:
            return ErrorCategory.EMAIL
        elif "REDIS" in code_value:
            return ErrorCategory.REDIS
        elif "VALIDATION" in code_value or "INVALID" in code_value:
            return ErrorCategory.VALIDATION
        elif "UNAUTHORIZED" in code_value or "TOKEN" in code_value:
            return ErrorCategory.AUTHENTICATION
        elif "FORBIDDEN" in code_value or "PERMISSION" in code_value:
            return ErrorCategory.AUTHORIZATION
        elif "RATE_LIMIT" in code_value or "TOO_MANY" in code_value:
            return ErrorCategory.RATE_LIMIT
        else:
            return ErrorCategory.UNKNOWN
    
    def track_error(
        self,
        error_code: ErrorCode,
        duration_ms: float = 0.0,
    ) -> None:
        """
        Track error occurrence
        
        Args:
            error_code: Error code
            duration_ms: Duration of operation that failed
        """
        code_value = error_code.value
        category = self.categorize_error(error_code)
        now = datetime.utcnow()
        
        # Update or create metric
        if code_value not in self.metrics:
            self.metrics[code_value] = ErrorMetric(
                error_code=code_value,
                category=category,
                first_occurrence=now,
            )
        
        metric = self.metrics[code_value]
        metric.count += 1
        metric.last_occurrence = now
        metric.total_duration_ms += duration_ms
        
        # Add to history
        self.error_history.append({
            "error_code": code_value,
            "category": category.value,
            "timestamp": now.isoformat(),
            "duration_ms": duration_ms,
        })
        
        # Trim history if too large
        if len(self.error_history) > self.max_history_size:
            self.error_history = self.error_history[-self.max_history_size:]
    
    def get_metrics(self) -> Dict[str, ErrorMetric]:
        """Get all error metrics"""
        return self.metrics.copy()
    
    def get_metrics_by_category(self) -> Dict[ErrorCategory, List[ErrorMetric]]:
        """Get metrics grouped by category"""
        by_category: Dict[ErrorCategory, List[ErrorMetric]] = defaultdict(list)
        
        for metric in self.metrics.values():
            by_category[metric.category].append(metric)
        
        return dict(by_category)
    
    def get_top_errors(self, limit: int = 10) -> List[tuple]:
        """
        Get top errors by occurrence count
        
        Args:
            limit: Maximum number of errors to return
            
        Returns:
            List of (error_code, count) tuples
        """
        sorted_metrics = sorted(
            self.metrics.items(),
            key=lambda x: x[1].count,
            reverse=True,
        )
        
        return [(code, metric.count) for code, metric in sorted_metrics[:limit]]
    
    def get_error_rate(self) -> float:
        """
        Get error rate (errors per minute)
        
        Returns:
            Error rate
        """
        if not self.error_history:
            return 0.0
        
        now = datetime.utcnow()
        window_start = now - timedelta(minutes=self.window_size_minutes)
        
        recent_errors = [
            e for e in self.error_history
            if datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")) > window_start
        ]
        
        if not recent_errors:
            return 0.0
        
        return len(recent_errors) / self.window_size_minutes
    
    def get_report(self) -> ErrorReport:
        """
        Generate error report
        
        Returns:
            ErrorReport instance
        """
        metrics_by_category = self.get_metrics_by_category()
        errors_by_category = {
            cat: sum(m.count for m in metrics)
            for cat, metrics in metrics_by_category.items()
        }
        
        errors_by_code = {
            code: metric.count
            for code, metric in self.metrics.items()
        }
        
        total_errors = sum(errors_by_code.values())
        
        return ErrorReport(
            timestamp=datetime.utcnow(),
            total_errors=total_errors,
            errors_by_category=errors_by_category,
            errors_by_code=errors_by_code,
            top_errors=self.get_top_errors(),
            error_rate_per_minute=self.get_error_rate(),
        )
    
    def reset(self) -> None:
        """Reset all metrics"""
        self.metrics.clear()
        self.error_history.clear()
    
    def reset_category(self, category: ErrorCategory) -> None:
        """Reset metrics for a specific category"""
        codes_to_remove = [
            code for code, metric in self.metrics.items()
            if metric.category == category
        ]
        
        for code in codes_to_remove:
            del self.metrics[code]
        
        self.error_history = [
            e for e in self.error_history
            if e["category"] != category.value
        ]


# Global error tracker
_error_tracker = ErrorTracker()


def get_error_tracker() -> ErrorTracker:
    """Get global error tracker"""
    return _error_tracker


def track_error(error_code: ErrorCode, duration_ms: float = 0.0) -> None:
    """
    Track error occurrence
    
    Args:
        error_code: Error code
        duration_ms: Duration of operation that failed
    """
    tracker = get_error_tracker()
    tracker.track_error(error_code, duration_ms)


def get_error_report() -> ErrorReport:
    """Get error report"""
    tracker = get_error_tracker()
    return tracker.get_report()


def get_error_metrics() -> Dict[str, ErrorMetric]:
    """Get all error metrics"""
    tracker = get_error_tracker()
    return tracker.get_metrics()


def get_top_errors(limit: int = 10) -> List[tuple]:
    """Get top errors"""
    tracker = get_error_tracker()
    return tracker.get_top_errors(limit)


def get_error_rate() -> float:
    """Get error rate (errors per minute)"""
    tracker = get_error_tracker()
    return tracker.get_error_rate()


def reset_error_tracking() -> None:
    """Reset all error tracking"""
    tracker = get_error_tracker()
    tracker.reset()
