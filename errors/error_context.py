"""
Enhanced error context and logging utilities for comprehensive error handling
Provides context managers, error tracking, and sensitive data redaction
"""

import logging
import uuid
from contextlib import contextmanager
from typing import Optional, Dict, Any, Generator
from datetime import datetime
from dataclasses import dataclass, asdict
from enum import Enum

from errors.error_handler import (
    APIError,
    ErrorCode,
    InternalServerError,
    log_error,
    redact_sensitive_data,
)

logger = logging.getLogger(__name__)


class ErrorSeverity(str, Enum):
    """Error severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class ErrorContext:
    """Context information for error logging"""
    error_id: str
    error_code: ErrorCode
    message: str
    severity: ErrorSeverity
    timestamp: str
    context_data: Dict[str, Any]
    stack_trace: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "error_id": self.error_id,
            "error_code": self.error_code.value,
            "message": self.message,
            "severity": self.severity.value,
            "timestamp": self.timestamp,
            "context": redact_sensitive_data(self.context_data),
            "stack_trace": self.stack_trace,
        }


class ErrorContextManager:
    """Manager for error context and logging"""
    
    def __init__(self):
        """Initialize error context manager"""
        self.error_contexts: Dict[str, ErrorContext] = {}
    
    def create_context(
        self,
        error_code: ErrorCode,
        message: str,
        severity: ErrorSeverity = ErrorSeverity.MEDIUM,
        context_data: Optional[Dict[str, Any]] = None,
    ) -> ErrorContext:
        """
        Create error context
        
        Args:
            error_code: Error code
            message: Error message
            severity: Error severity
            context_data: Additional context data
            
        Returns:
            ErrorContext instance
        """
        error_id = str(uuid.uuid4())
        context = ErrorContext(
            error_id=error_id,
            error_code=error_code,
            message=message,
            severity=severity,
            timestamp=datetime.utcnow().isoformat() + "Z",
            context_data=context_data or {},
        )
        
        self.error_contexts[error_id] = context
        return context
    
    def get_context(self, error_id: str) -> Optional[ErrorContext]:
        """Get error context by ID"""
        return self.error_contexts.get(error_id)
    
    def log_context(self, context: ErrorContext) -> None:
        """Log error context"""
        log_error(
            Exception(context.message),
            context.error_id,
            context=context.context_data,
        )


# Global error context manager
_error_context_manager = ErrorContextManager()


def get_error_context_manager() -> ErrorContextManager:
    """Get global error context manager"""
    return _error_context_manager


@contextmanager
def error_handler(
    operation_name: str,
    error_code: ErrorCode = ErrorCode.OPERATION_FAILED,
    severity: ErrorSeverity = ErrorSeverity.MEDIUM,
    context_data: Optional[Dict[str, Any]] = None,
    reraise: bool = True,
) -> Generator[ErrorContext, None, None]:
    """
    Context manager for comprehensive error handling
    
    Args:
        operation_name: Name of operation being performed
        error_code: Default error code if exception occurs
        severity: Error severity level
        context_data: Additional context data
        reraise: Whether to reraise exception as APIError
        
    Yields:
        ErrorContext instance
        
    Raises:
        APIError: If exception occurs and reraise=True
    """
    manager = get_error_context_manager()
    context = manager.create_context(
        error_code=error_code,
        message=f"Operation '{operation_name}' in progress",
        severity=severity,
        context_data={
            "operation": operation_name,
            **(context_data or {}),
        },
    )
    
    try:
        yield context
        
    except APIError as e:
        # Update context with actual error
        context.error_code = e.error_code
        context.message = e.message
        context.context_data.update(e.details or {})
        
        manager.log_context(context)
        
        if reraise:
            raise
            
    except Exception as e:
        # Convert to APIError
        context.error_code = error_code
        context.message = str(e)
        context.stack_trace = logger.exception("Error in operation")
        context.context_data["exception_type"] = type(e).__name__
        
        manager.log_context(context)
        
        if reraise:
            api_error = InternalServerError(
                message=f"Error during {operation_name}: {str(e)}",
                error_code=error_code,
                details=context.context_data,
            )
            api_error.error_id = context.error_id
            raise api_error


@contextmanager
def llm_error_handler(
    provider: str,
    prompt_length: Optional[int] = None,
    max_tokens: Optional[int] = None,
) -> Generator[ErrorContext, None, None]:
    """
    Context manager for LLM operation error handling
    
    Args:
        provider: LLM provider name
        prompt_length: Length of prompt
        max_tokens: Max tokens configured
        
    Yields:
        ErrorContext instance
    """
    context_data = {
        "provider": provider,
        "prompt_length": prompt_length,
        "max_tokens": max_tokens,
    }
    
    with error_handler(
        operation_name=f"LLM call ({provider})",
        error_code=ErrorCode.LLM_ERROR,
        severity=ErrorSeverity.HIGH,
        context_data=context_data,
    ) as context:
        yield context


@contextmanager
def github_error_handler(
    operation: str,
    repo: Optional[str] = None,
    branch: Optional[str] = None,
) -> Generator[ErrorContext, None, None]:
    """
    Context manager for GitHub operation error handling
    
    Args:
        operation: GitHub operation name (e.g., 'create_pr', 'merge_pr')
        repo: Repository name
        branch: Branch name
        
    Yields:
        ErrorContext instance
    """
    context_data = {
        "github_operation": operation,
        "repo": repo,
        "branch": branch,
    }
    
    with error_handler(
        operation_name=f"GitHub {operation}",
        error_code=ErrorCode.GITHUB_ERROR,
        severity=ErrorSeverity.HIGH,
        context_data=context_data,
    ) as context:
        yield context


@contextmanager
def database_error_handler(
    operation: str,
    table: Optional[str] = None,
    query_type: Optional[str] = None,
) -> Generator[ErrorContext, None, None]:
    """
    Context manager for database operation error handling
    
    Args:
        operation: Database operation name
        table: Table name
        query_type: Query type (SELECT, INSERT, UPDATE, DELETE)
        
    Yields:
        ErrorContext instance
    """
    context_data = {
        "db_operation": operation,
        "table": table,
        "query_type": query_type,
    }
    
    with error_handler(
        operation_name=f"Database {operation}",
        error_code=ErrorCode.DATABASE_ERROR,
        severity=ErrorSeverity.HIGH,
        context_data=context_data,
    ) as context:
        yield context


@contextmanager
def email_error_handler(
    recipient: Optional[str] = None,
    subject: Optional[str] = None,
) -> Generator[ErrorContext, None, None]:
    """
    Context manager for email operation error handling
    
    Args:
        recipient: Email recipient
        subject: Email subject
        
    Yields:
        ErrorContext instance
    """
    context_data = {
        "recipient": recipient,
        "subject": subject,
    }
    
    with error_handler(
        operation_name="Email send",
        error_code=ErrorCode.EMAIL_ERROR,
        severity=ErrorSeverity.MEDIUM,
        context_data=context_data,
    ) as context:
        yield context


def create_error_response(
    error: Exception,
    operation_name: str,
    context_data: Optional[Dict[str, Any]] = None,
) -> APIError:
    """
    Create standardized error response from exception
    
    Args:
        error: Exception that occurred
        operation_name: Name of operation
        context_data: Additional context
        
    Returns:
        APIError instance
    """
    error_id = str(uuid.uuid4())
    
    # Determine error code based on exception type
    error_code = ErrorCode.INTERNAL_SERVER_ERROR
    status_code = 500
    
    if isinstance(error, APIError):
        return error
    
    if isinstance(error, ValueError):
        error_code = ErrorCode.VALIDATION_ERROR
        status_code = 400
    elif isinstance(error, KeyError):
        error_code = ErrorCode.NOT_FOUND
        status_code = 404
    elif isinstance(error, PermissionError):
        error_code = ErrorCode.FORBIDDEN
        status_code = 403
    elif isinstance(error, TimeoutError):
        error_code = ErrorCode.LLM_TIMEOUT
        status_code = 504
    
    api_error = APIError(
        error_code=error_code,
        message=f"Error during {operation_name}: {str(error)}",
        status_code=status_code,
        details=context_data or {},
        error_id=error_id,
    )
    
    log_error(
        error,
        error_id,
        context={
            "operation": operation_name,
            **(context_data or {}),
        },
    )
    
    return api_error


def log_operation_start(
    operation_name: str,
    context_data: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Log operation start
    
    Args:
        operation_name: Name of operation
        context_data: Additional context
        
    Returns:
        Operation ID for tracking
    """
    operation_id = str(uuid.uuid4())
    
    logger.info(
        f"Starting operation: {operation_name}",
        extra={
            "operation_id": operation_id,
            "operation_name": operation_name,
            "context": redact_sensitive_data(context_data or {}),
        }
    )
    
    return operation_id


def log_operation_complete(
    operation_id: str,
    operation_name: str,
    duration_ms: float,
    context_data: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Log operation completion
    
    Args:
        operation_id: Operation ID from log_operation_start
        operation_name: Name of operation
        duration_ms: Duration in milliseconds
        context_data: Additional context
    """
    logger.info(
        f"Completed operation: {operation_name}",
        extra={
            "operation_id": operation_id,
            "operation_name": operation_name,
            "duration_ms": duration_ms,
            "context": redact_sensitive_data(context_data or {}),
        }
    )


def log_operation_error(
    operation_id: str,
    operation_name: str,
    error: Exception,
    context_data: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Log operation error
    
    Args:
        operation_id: Operation ID from log_operation_start
        operation_name: Name of operation
        error: Exception that occurred
        context_data: Additional context
    """
    error_id = str(uuid.uuid4())
    
    logger.error(
        f"Error in operation: {operation_name}",
        extra={
            "operation_id": operation_id,
            "error_id": error_id,
            "operation_name": operation_name,
            "error_type": type(error).__name__,
            "error_message": str(error),
            "context": redact_sensitive_data(context_data or {}),
        },
        exc_info=True,
    )
    
    return error_id
