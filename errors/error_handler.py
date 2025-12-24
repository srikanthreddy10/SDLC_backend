"""Error handling utilities and custom exceptions."""

import uuid
from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional

from pydantic import BaseModel


class ErrorCode(str, Enum):
    """Error codes for the application."""

    # Validation errors
    INVALID_INPUT = "INVALID_INPUT"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    MISSING_REQUIRED_FIELD = "MISSING_REQUIRED_FIELD"

    # Authentication errors
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    INVALID_TOKEN = "INVALID_TOKEN"
    TOKEN_EXPIRED = "TOKEN_EXPIRED"
    EXPIRED_TOKEN = "EXPIRED_TOKEN"
    USER_NOT_FOUND = "USER_NOT_FOUND"
    INSUFFICIENT_PERMISSIONS = "INSUFFICIENT_PERMISSIONS"
    GITHUB_ERROR = "GITHUB_ERROR"
    GITHUB_AUTHENTICATION_ERROR = "GITHUB_AUTHENTICATION_ERROR"
    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"

    # Resource errors
    NOT_FOUND = "NOT_FOUND"
    RESOURCE_NOT_FOUND = "RESOURCE_NOT_FOUND"
    CONFLICT = "CONFLICT"

    # Server errors
    INTERNAL_SERVER_ERROR = "INTERNAL_SERVER_ERROR"
    DATABASE_ERROR = "DATABASE_ERROR"
    EXTERNAL_SERVICE_ERROR = "EXTERNAL_SERVICE_ERROR"
    LLM_ERROR = "LLM_ERROR"
    TIMEOUT_ERROR = "TIMEOUT_ERROR"

    # Business logic errors
    GENERATION_FAILED = "GENERATION_FAILED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    REFINEMENT_FAILED = "REFINEMENT_FAILED"


class ErrorResponse(BaseModel):
    """Standardized error response model."""

    error_id: str
    error_code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: str


class AppError(Exception):
    """Base application error."""

    def __init__(
        self,
        error_code: ErrorCode,
        message: str,
        details: Optional[Dict[str, Any]] = None,
        status_code: int = 500,
    ) -> None:
        """Initialize application error."""
        self.error_id = str(uuid.uuid4())
        self.error_code = error_code.value
        self.message = message
        self.details = details or {}
        self.status_code = status_code
        self.timestamp = datetime.utcnow().isoformat()
        super().__init__(self.message)

    def to_response(self) -> ErrorResponse:
        """Convert error to response model."""
        return ErrorResponse(
            error_id=self.error_id,
            error_code=self.error_code,
            message=self.message,
            details=self.details if self.details else None,
            timestamp=self.timestamp,
        )


class ValidationError(AppError):
    """Validation error."""

    def __init__(
        self,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Initialize validation error."""
        super().__init__(
            error_code=ErrorCode.VALIDATION_ERROR,
            message=message,
            details=details,
            status_code=400,
        )


class UnauthorizedError(AppError):
    """Unauthorized error."""

    def __init__(
        self,
        message: str = "Unauthorized",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Initialize unauthorized error."""
        super().__init__(
            error_code=ErrorCode.UNAUTHORIZED,
            message=message,
            details=details,
            status_code=401,
        )


class ForbiddenError(AppError):
    """Forbidden error."""

    def __init__(
        self,
        message: str = "Forbidden",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Initialize forbidden error."""
        super().__init__(
            error_code=ErrorCode.FORBIDDEN,
            message=message,
            details=details,
            status_code=403,
        )


class NotFoundError(AppError):
    """Not found error."""

    def __init__(
        self,
        message: str = "Resource not found",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Initialize not found error."""
        super().__init__(
            error_code=ErrorCode.NOT_FOUND,
            message=message,
            details=details,
            status_code=404,
        )


class ConflictError(AppError):
    """Conflict error."""

    def __init__(
        self,
        message: str = "Resource conflict",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Initialize conflict error."""
        super().__init__(
            error_code=ErrorCode.CONFLICT,
            message=message,
            details=details,
            status_code=409,
        )


class DatabaseError(AppError):
    """Database error."""

    def __init__(
        self,
        message: str = "Database operation failed",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Initialize database error."""
        super().__init__(
            error_code=ErrorCode.DATABASE_ERROR,
            message=message,
            details=details,
            status_code=500,
        )


class LLMError(AppError):
    """LLM service error."""

    def __init__(
        self,
        message: str = "LLM service error",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Initialize LLM error."""
        super().__init__(
            error_code=ErrorCode.LLM_ERROR,
            message=message,
            details=details,
            status_code=503,
        )


class TimeoutError(AppError):
    """Timeout error."""

    def __init__(
        self,
        message: str = "Operation timed out",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Initialize timeout error."""
        super().__init__(
            error_code=ErrorCode.TIMEOUT_ERROR,
            message=message,
            details=details,
            status_code=504,
        )


class GenerationError(AppError):
    """User story generation error."""

    def __init__(
        self,
        message: str = "Failed to generate user story",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Initialize generation error."""
        super().__init__(
            error_code=ErrorCode.GENERATION_FAILED,
            message=message,
            details=details,
            status_code=422,
        )


class AuthenticationError(AppError):
    """Authentication error."""

    def __init__(
        self,
        message: str = "Authentication failed",
        error_code: ErrorCode = ErrorCode.UNAUTHORIZED,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Initialize authentication error."""
        super().__init__(
            error_code=error_code,
            message=message,
            details=details,
            status_code=401,
        )


class AuthorizationError(AppError):
    """Authorization error."""

    def __init__(
        self,
        message: str = "Authorization failed",
        error_code: ErrorCode = ErrorCode.FORBIDDEN,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Initialize authorization error."""
        super().__init__(
            error_code=error_code,
            message=message,
            details=details,
            status_code=403,
        )


class InternalServerError(AppError):
    """Internal server error."""

    def __init__(
        self,
        message: str = "Internal server error",
        error_code: ErrorCode = ErrorCode.INTERNAL_SERVER_ERROR,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Initialize internal server error."""
        super().__init__(
            error_code=error_code,
            message=message,
            details=details,
            status_code=500,
        )
