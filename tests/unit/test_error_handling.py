"""
Tests for comprehensive error handling
"""

import pytest
import logging
from datetime import datetime
from unittest.mock import Mock, patch

from error_handler import (
    APIError,
    ErrorCode,
    ErrorResponse,
    ValidationError,
    AuthenticationError,
    NotFoundError,
    InternalServerError,
    log_error,
    redact_sensitive_data,
)
from error_context import (
    ErrorContext,
    ErrorSeverity,
    ErrorContextManager,
    error_handler,
    llm_error_handler,
    github_error_handler,
    database_error_handler,
    email_error_handler,
    create_error_response,
    log_operation_start,
    log_operation_complete,
    log_operation_error,
)
from error_tracking import (
    ErrorTracker,
    ErrorCategory,
    ErrorMetric,
    track_error,
    get_error_report,
    get_error_metrics,
    get_top_errors,
    get_error_rate,
)
from error_utils import (
    with_error_handling,
    safe_execute,
    format_error_for_display,
    format_error_for_logging,
    get_error_summary,
    should_retry,
    get_retry_delay,
)


class TestErrorHandler:
    """Tests for error_handler module"""
    
    def test_error_code_enum(self):
        """Test ErrorCode enum"""
        assert ErrorCode.VALIDATION_ERROR.value == "VALIDATION_ERROR"
        assert ErrorCode.LLM_ERROR.value == "LLM_ERROR"
        assert ErrorCode.GITHUB_ERROR.value == "GITHUB_ERROR"
    
    def test_api_error_creation(self):
        """Test APIError creation"""
        error = APIError(
            error_code=ErrorCode.VALIDATION_ERROR,
            message="Test error",
            status_code=400,
            details={"field": "name"},
        )
        
        assert error.error_code == ErrorCode.VALIDATION_ERROR
        assert error.message == "Test error"
        assert error.status_code == 400
        assert error.details == {"field": "name"}
        assert error.error_id is not None
        assert error.timestamp is not None
    
    def test_error_response_conversion(self):
        """Test error to response conversion"""
        error = APIError(
            error_code=ErrorCode.NOT_FOUND,
            message="Resource not found",
            status_code=404,
        )
        
        response = error.to_response()
        assert isinstance(response, ErrorResponse)
        assert response.error_code == "NOT_FOUND"
        assert response.message == "Resource not found"
        assert response.error_id == error.error_id
    
    def test_validation_error(self):
        """Test ValidationError"""
        error = ValidationError(
            message="Invalid input",
            details={"field": "email"},
        )
        
        assert error.status_code == 400
        assert error.error_code == ErrorCode.VALIDATION_ERROR
    
    def test_authentication_error(self):
        """Test AuthenticationError"""
        error = AuthenticationError(message="Invalid token")
        
        assert error.status_code == 401
        assert error.error_code == ErrorCode.UNAUTHORIZED
    
    def test_not_found_error(self):
        """Test NotFoundError"""
        error = NotFoundError(message="Feature not found")
        
        assert error.status_code == 404
        assert error.error_code == ErrorCode.NOT_FOUND
    
    def test_redact_sensitive_data(self):
        """Test sensitive data redaction"""
        data = {
            "username": "john",
            "password": "secret123",
            "api_key": "key123",
            "email": "john@example.com",
        }
        
        redacted = redact_sensitive_data(data)
        
        assert redacted["username"] == "john"
        assert redacted["email"] == "john@example.com"
        assert redacted["password"] == "[REDACTED]"
        assert redacted["api_key"] == "[REDACTED]"


class TestErrorContext:
    """Tests for error_context module"""
    
    def test_error_context_creation(self):
        """Test ErrorContext creation"""
        context = ErrorContext(
            error_id="test-id",
            error_code=ErrorCode.LLM_ERROR,
            message="LLM call failed",
            severity=ErrorSeverity.HIGH,
            timestamp=datetime.utcnow().isoformat(),
            context_data={"provider": "openai"},
        )
        
        assert context.error_id == "test-id"
        assert context.error_code == ErrorCode.LLM_ERROR
        assert context.severity == ErrorSeverity.HIGH
    
    def test_error_context_manager(self):
        """Test ErrorContextManager"""
        manager = ErrorContextManager()
        
        context = manager.create_context(
            error_code=ErrorCode.GITHUB_ERROR,
            message="GitHub API failed",
            severity=ErrorSeverity.HIGH,
            context_data={"operation": "create_pr"},
        )
        
        assert context.error_id is not None
        assert context.error_code == ErrorCode.GITHUB_ERROR
        
        retrieved = manager.get_context(context.error_id)
        assert retrieved is not None
        assert retrieved.error_id == context.error_id
    
    def test_error_handler_context_manager(self):
        """Test error_handler context manager"""
        with pytest.raises(InternalServerError):
            with error_handler(
                operation_name="test_operation",
                error_code=ErrorCode.OPERATION_FAILED,
            ) as context:
                raise ValueError("Test error")
    
    def test_llm_error_handler(self):
        """Test llm_error_handler context manager"""
        with pytest.raises(InternalServerError):
            with llm_error_handler(provider="openai", max_tokens=2000):
                raise TimeoutError("LLM timeout")
    
    def test_github_error_handler(self):
        """Test github_error_handler context manager"""
        with pytest.raises(InternalServerError):
            with github_error_handler(
                operation="create_pr",
                repo="test-repo",
                branch="main",
            ):
                raise Exception("GitHub API error")
    
    def test_database_error_handler(self):
        """Test database_error_handler context manager"""
        with pytest.raises(InternalServerError):
            with database_error_handler(
                operation="insert",
                table="features",
                query_type="INSERT",
            ):
                raise Exception("Database error")
    
    def test_email_error_handler(self):
        """Test email_error_handler context manager"""
        with pytest.raises(InternalServerError):
            with email_error_handler(
                recipient="test@example.com",
                subject="Test email",
            ):
                raise Exception("Email send failed")
    
    def test_operation_logging(self):
        """Test operation logging functions"""
        operation_id = log_operation_start("test_operation")
        assert operation_id is not None
        
        log_operation_complete(operation_id, "test_operation", 100.0)
        
        error_id = log_operation_error(
            operation_id,
            "test_operation",
            ValueError("Test error"),
        )
        assert error_id is not None


class TestErrorTracking:
    """Tests for error_tracking module"""
    
    def test_error_tracker_creation(self):
        """Test ErrorTracker creation"""
        tracker = ErrorTracker()
        assert tracker.window_size_minutes == 60
        assert len(tracker.metrics) == 0
    
    def test_error_categorization(self):
        """Test error categorization"""
        tracker = ErrorTracker()
        
        assert tracker.categorize_error(ErrorCode.LLM_ERROR) == ErrorCategory.LLM
        assert tracker.categorize_error(ErrorCode.GITHUB_ERROR) == ErrorCategory.GITHUB
        assert tracker.categorize_error(ErrorCode.DATABASE_ERROR) == ErrorCategory.DATABASE
        assert tracker.categorize_error(ErrorCode.EMAIL_ERROR) == ErrorCategory.EMAIL
        assert tracker.categorize_error(ErrorCode.VALIDATION_ERROR) == ErrorCategory.VALIDATION
    
    def test_error_tracking(self):
        """Test error tracking"""
        tracker = ErrorTracker()
        
        tracker.track_error(ErrorCode.LLM_ERROR, 100.0)
        tracker.track_error(ErrorCode.LLM_ERROR, 150.0)
        tracker.track_error(ErrorCode.GITHUB_ERROR, 50.0)
        
        metrics = tracker.get_metrics()
        assert len(metrics) == 2
        assert metrics["LLM_ERROR"].count == 2
        assert metrics["LLM_ERROR"].total_duration_ms == 250.0
        assert metrics["GITHUB_ERROR"].count == 1
    
    def test_error_metrics_by_category(self):
        """Test metrics grouped by category"""
        tracker = ErrorTracker()
        
        tracker.track_error(ErrorCode.LLM_ERROR)
        tracker.track_error(ErrorCode.LLM_TIMEOUT)
        tracker.track_error(ErrorCode.GITHUB_ERROR)
        
        by_category = tracker.get_metrics_by_category()
        assert len(by_category[ErrorCategory.LLM]) == 2
        assert len(by_category[ErrorCategory.GITHUB]) == 1
    
    def test_top_errors(self):
        """Test getting top errors"""
        tracker = ErrorTracker()
        
        for _ in range(5):
            tracker.track_error(ErrorCode.LLM_ERROR)
        for _ in range(3):
            tracker.track_error(ErrorCode.GITHUB_ERROR)
        for _ in range(1):
            tracker.track_error(ErrorCode.DATABASE_ERROR)
        
        top = tracker.get_top_errors(limit=2)
        assert len(top) == 2
        assert top[0][0] == "LLM_ERROR"
        assert top[0][1] == 5
        assert top[1][0] == "GITHUB_ERROR"
        assert top[1][1] == 3
    
    def test_error_report(self):
        """Test error report generation"""
        tracker = ErrorTracker()
        
        tracker.track_error(ErrorCode.LLM_ERROR)
        tracker.track_error(ErrorCode.GITHUB_ERROR)
        
        report = tracker.get_report()
        assert report.total_errors == 2
        assert ErrorCategory.LLM in report.errors_by_category
        assert ErrorCategory.GITHUB in report.errors_by_category


class TestErrorUtils:
    """Tests for error_utils module"""
    
    def test_with_error_handling_decorator(self):
        """Test with_error_handling decorator"""
        @with_error_handling("test_operation")
        def test_func():
            return "success"
        
        result = test_func()
        assert result == "success"
    
    def test_with_error_handling_decorator_error(self):
        """Test with_error_handling decorator with error"""
        @with_error_handling("test_operation")
        def test_func():
            raise ValueError("Test error")
        
        with pytest.raises(InternalServerError):
            test_func()
    
    def test_safe_execute(self):
        """Test safe_execute function"""
        def test_func(x, y):
            return x + y
        
        result = safe_execute(test_func, 1, 2, operation_name="add")
        assert result == 3
    
    def test_safe_execute_with_error(self):
        """Test safe_execute with error"""
        def test_func():
            raise ValueError("Test error")
        
        result = safe_execute(
            test_func,
            operation_name="test",
            default_return="default",
        )
        assert result == "default"
    
    def test_format_error_for_display(self):
        """Test format_error_for_display"""
        error = APIError(
            error_code=ErrorCode.VALIDATION_ERROR,
            message="Invalid input",
            status_code=400,
        )
        
        formatted = format_error_for_display(error)
        assert formatted["error_id"] == error.error_id
        assert formatted["message"] == "Invalid input"
        assert formatted["error_code"] == "VALIDATION_ERROR"
    
    def test_format_error_for_logging(self):
        """Test format_error_for_logging"""
        error = ValueError("Test error")
        error_id = "test-id"
        
        formatted = format_error_for_logging(
            error,
            error_id,
            context={"operation": "test"},
        )
        
        assert formatted["error_id"] == error_id
        assert formatted["error_type"] == "ValueError"
        assert formatted["error_message"] == "Test error"
    
    def test_should_retry(self):
        """Test should_retry function"""
        # Should retry on timeout
        error = APIError(
            error_code=ErrorCode.LLM_TIMEOUT,
            message="Timeout",
            status_code=504,
        )
        assert should_retry(error, 0, max_attempts=3) is True
        assert should_retry(error, 3, max_attempts=3) is False
        
        # Should not retry on validation error
        error = ValidationError("Invalid input")
        assert should_retry(error, 0, max_attempts=3) is False
    
    def test_get_retry_delay(self):
        """Test get_retry_delay function"""
        delay0 = get_retry_delay(0, base_delay=1.0)
        delay1 = get_retry_delay(1, base_delay=1.0)
        delay2 = get_retry_delay(2, base_delay=1.0)
        
        assert delay0 == 1.0
        assert delay1 == 2.0
        assert delay2 == 4.0
        
        # Test max delay
        delay_max = get_retry_delay(10, base_delay=1.0, max_delay=60.0)
        assert delay_max == 60.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
