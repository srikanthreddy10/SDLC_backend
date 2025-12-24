"""
Comprehensive error handling utilities
Provides helper functions for error handling, logging, and recovery
"""

import logging
import time
from typing import Optional, Dict, Any, Callable, TypeVar, cast
from functools import wraps
from datetime import datetime

from errors.error_handler import (
    APIError,
    ErrorCode,
    InternalServerError,
    log_error,
    redact_sensitive_data,
)
from errors.error_context import (
    error_handler,
    ErrorSeverity,
    ErrorContext,
    log_operation_start,
    log_operation_complete,
    log_operation_error,
)
from error_tracking import track_error, get_error_tracker

logger = logging.getLogger(__name__)

T = TypeVar('T')


def with_error_handling(
    operation_name: str,
    error_code: ErrorCode = ErrorCode.OPERATION_FAILED,
    severity: ErrorSeverity = ErrorSeverity.MEDIUM,
    reraise: bool = True,
    track_metrics: bool = True,
) -> Callable:
    """
    Decorator for comprehensive error handling
    
    Args:
        operation_name: Name of operation
        error_code: Default error code
        severity: Error severity
        reraise: Whether to reraise as APIError
        track_metrics: Whether to track error metrics
        
    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            operation_id = log_operation_start(
                operation_name,
                context_data={"args": str(args)[:100], "kwargs": str(kwargs)[:100]},
            )
            
            start_time = time.time()
            
            try:
                result = func(*args, **kwargs)
                
                duration_ms = (time.time() - start_time) * 1000
                log_operation_complete(
                    operation_id,
                    operation_name,
                    duration_ms,
                )
                
                return result
                
            except APIError as e:
                duration_ms = (time.time() - start_time) * 1000
                
                if track_metrics:
                    track_error(e.error_code, duration_ms)
                
                log_operation_error(
                    operation_id,
                    operation_name,
                    e,
                    context_data={"error_code": e.error_code.value},
                )
                
                if reraise:
                    raise
                else:
                    return None
                    
            except Exception as e:
                duration_ms = (time.time() - start_time) * 1000
                
                if track_metrics:
                    track_error(error_code, duration_ms)
                
                error_id = log_operation_error(
                    operation_id,
                    operation_name,
                    e,
                )
                
                if reraise:
                    api_error = InternalServerError(
                        message=f"Error during {operation_name}: {str(e)}",
                        error_code=error_code,
                        details={"operation_id": operation_id},
                    )
                    api_error.error_id = error_id
                    raise api_error
                else:
                    return None
        
        return wrapper
    
    return decorator


async def with_async_error_handling(
    operation_name: str,
    error_code: ErrorCode = ErrorCode.OPERATION_FAILED,
    severity: ErrorSeverity = ErrorSeverity.MEDIUM,
    reraise: bool = True,
    track_metrics: bool = True,
) -> Callable:
    """
    Decorator for async function error handling
    
    Args:
        operation_name: Name of operation
        error_code: Default error code
        severity: Error severity
        reraise: Whether to reraise as APIError
        track_metrics: Whether to track error metrics
        
    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            operation_id = log_operation_start(
                operation_name,
                context_data={"args": str(args)[:100], "kwargs": str(kwargs)[:100]},
            )
            
            start_time = time.time()
            
            try:
                result = await func(*args, **kwargs)
                
                duration_ms = (time.time() - start_time) * 1000
                log_operation_complete(
                    operation_id,
                    operation_name,
                    duration_ms,
                )
                
                return result
                
            except APIError as e:
                duration_ms = (time.time() - start_time) * 1000
                
                if track_metrics:
                    track_error(e.error_code, duration_ms)
                
                log_operation_error(
                    operation_id,
                    operation_name,
                    e,
                    context_data={"error_code": e.error_code.value},
                )
                
                if reraise:
                    raise
                else:
                    return None
                    
            except Exception as e:
                duration_ms = (time.time() - start_time) * 1000
                
                if track_metrics:
                    track_error(error_code, duration_ms)
                
                error_id = log_operation_error(
                    operation_id,
                    operation_name,
                    e,
                )
                
                if reraise:
                    api_error = InternalServerError(
                        message=f"Error during {operation_name}: {str(e)}",
                        error_code=error_code,
                        details={"operation_id": operation_id},
                    )
                    api_error.error_id = error_id
                    raise api_error
                else:
                    return None
        
        return wrapper
    
    return decorator


def safe_execute(
    func: Callable,
    *args: Any,
    operation_name: str = "Operation",
    error_code: ErrorCode = ErrorCode.OPERATION_FAILED,
    default_return: Any = None,
    **kwargs: Any,
) -> Any:
    """
    Safely execute function with error handling
    
    Args:
        func: Function to execute
        operation_name: Name of operation
        error_code: Error code if operation fails
        default_return: Default return value if operation fails
        *args: Function arguments
        **kwargs: Function keyword arguments
        
    Returns:
        Function result or default_return
    """
    try:
        return func(*args, **kwargs)
    except Exception as e:
        logger.error(
            f"Error in {operation_name}: {str(e)}",
            extra={
                "operation": operation_name,
                "error_type": type(e).__name__,
            },
            exc_info=True,
        )
        track_error(error_code)
        return default_return


def format_error_for_display(error: APIError) -> Dict[str, Any]:
    """
    Format error for display to user
    
    Args:
        error: APIError instance
        
    Returns:
        Formatted error dictionary
    """
    return {
        "error_id": error.error_id,
        "message": error.message,
        "error_code": error.error_code.value,
        "timestamp": error.timestamp,
    }


def format_error_for_logging(
    error: Exception,
    error_id: str,
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Format error for logging
    
    Args:
        error: Exception
        error_id: Error ID
        context: Additional context
        
    Returns:
        Formatted error dictionary
    """
    return {
        "error_id": error_id,
        "error_type": type(error).__name__,
        "error_message": str(error),
        "timestamp": datetime.utcnow().isoformat(),
        "context": redact_sensitive_data(context or {}),
    }


def get_error_summary() -> Dict[str, Any]:
    """
    Get summary of recent errors
    
    Returns:
        Error summary dictionary
    """
    tracker = get_error_tracker()
    report = tracker.get_report()
    
    return {
        "total_errors": report.total_errors,
        "error_rate_per_minute": report.error_rate_per_minute,
        "errors_by_category": {
            cat.value: count
            for cat, count in report.errors_by_category.items()
        },
        "top_errors": [
            {"error_code": code, "count": count}
            for code, count in report.top_errors
        ],
        "timestamp": report.timestamp.isoformat(),
    }


def should_retry(error: Exception, attempt: int, max_attempts: int = 3) -> bool:
    """
    Determine if operation should be retried
    
    Args:
        error: Exception that occurred
        attempt: Current attempt number
        max_attempts: Maximum number of attempts
        
    Returns:
        True if should retry, False otherwise
    """
    if attempt >= max_attempts:
        return False
    
    # Retry on specific error types
    retryable_errors = [
        ErrorCode.LLM_TIMEOUT,
        ErrorCode.LLM_RATE_LIMIT,
        ErrorCode.GITHUB_API_ERROR,
        ErrorCode.DATABASE_CONNECTION_ERROR,
        ErrorCode.REDIS_CONNECTION_ERROR,
        ErrorCode.SERVICE_UNAVAILABLE,
    ]
    
    if isinstance(error, APIError):
        return error.error_code in retryable_errors
    
    # Retry on timeout and connection errors
    error_str = str(error).lower()
    return any(
        keyword in error_str
        for keyword in ["timeout", "connection", "temporarily unavailable"]
    )


def get_retry_delay(attempt: int, base_delay: float = 1.0, max_delay: float = 60.0) -> float:
    """
    Calculate exponential backoff delay
    
    Args:
        attempt: Current attempt number (0-indexed)
        base_delay: Base delay in seconds
        max_delay: Maximum delay in seconds
        
    Returns:
        Delay in seconds
    """
    delay = base_delay * (2 ** attempt)
    return min(delay, max_delay)


def create_error_context_from_exception(
    error: Exception,
    operation_name: str,
    context_data: Optional[Dict[str, Any]] = None,
) -> ErrorContext:
    """
    Create error context from exception
    
    Args:
        error: Exception
        operation_name: Operation name
        context_data: Additional context
        
    Returns:
        ErrorContext instance
    """
    from error_context import get_error_context_manager
    
    manager = get_error_context_manager()
    
    # Determine error code
    error_code = ErrorCode.INTERNAL_SERVER_ERROR
    if isinstance(error, APIError):
        error_code = error.error_code
    
    return manager.create_context(
        error_code=error_code,
        message=str(error),
        severity=ErrorSeverity.HIGH,
        context_data={
            "operation": operation_name,
            "exception_type": type(error).__name__,
            **(context_data or {}),
        },
    )
