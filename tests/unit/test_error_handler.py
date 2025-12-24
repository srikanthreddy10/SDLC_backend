"""
Tests for error handling and standardized error responses
"""

import pytest
from datetime import datetime
from error_handler import (
    ErrorCode,
    ErrorResponse,
    APIError,
    ValidationError,
    AuthenticationError,
    AuthorizationError,
    NotFoundError,
    ConflictError,
    RateLimitError,
    InternalServerError,
    ServiceUnavailableError,
    log_error,
    redact_sensitive_data,
)


class TestErrorCodes:
    """Test error code enum"""
    
    def test_error_codes_exist(self):
        """Test that all required error codes exist"""
        assert ErrorCode.UNAUTHORIZED.value == "UNAUTHORIZED"
        assert ErrorCode.VALIDATION_ERROR.value == "VALIDATION_ERROR"
        assert ErrorCode.NOT_FOUND.value == "NOT_FOUND"
        assert ErrorCode.CONFLICT.value == "CONFLICT"
        assert ErrorCode.RATE_LIMIT_EXCEEDED.value == "RATE_LIMIT_EXCEEDED"
        assert ErrorCode.INTERNAL_SERVER_ERROR.value == "INTERNAL_SERVER_ERROR"


class TestErrorResponse:
    """Test error response model"""
    
    def test_error_response_creation(self):
        """Test creating error response"""
        response = ErrorResponse(
            error_id="test-id",
            error_code="VALIDATION_ERROR",
            message="Test error",
            timestamp="2024-01-15T10:30:00Z",
        )
        
        assert response.error_id == "test-id"
        assert response.error_code == "VALIDATION_ERROR"
        assert response.message == "Test error"
        assert response.timestamp == "2024-01-15T10:30:00Z"
        assert response.details is None
    
    def test_error_response_with_details(self):
        """Test error response with details"""
        details = {"field": "name", "reason": "required"}
        response = ErrorResponse(
            error_id="test-id",
            error_code="VALIDATION_ERROR",
            message="Test error",
            details=details,
            timestamp="2024-01-15T10:30:00Z",
        )
        
        assert response.details == details
    
    def test_error_response_dict(self):
        """Test converting error response to dict"""
        response = ErrorResponse(
            error_id="test-id",
            error_code="VALIDATION_ERROR",
            message="Test error",
            timestamp="2024-01-15T10:30:00Z",
        )
        
        response_dict = response.dict(exclude_none=True)
        assert response_dict["error_id"] == "test-id"
        assert response_dict["error_code"] == "VALIDATION_ERROR"
        assert "details" not in response_dict  # Should be excluded if None


class TestAPIError:
    """Test base API error"""
    
    def test_api_error_creation(self):
        """Test creating API error"""
        error = APIError(
            error_code=ErrorCode.VALIDATION_ERROR,
            message="Test error",
            status_code=400,
        )
        
        assert error.error_code == ErrorCode.VALIDATION_ERROR
        assert error.message == "Test error"
        assert error.status_code == 400
        assert error.error_id is not None
        assert error.timestamp is not None
    
    def test_api_error_to_response(self):
        """Test converting API error to response"""
        error = APIError(
            error_code=ErrorCode.VALIDATION_ERROR,
            message="Test error",
            status_code=400,
            details={"field": "name"},
        )
        
        response = error.to_response()
        assert isinstance(response, ErrorResponse)
        assert response.error_code == "VALIDATION_ERROR"
        assert response.message == "Test error"
        assert response.details == {"field": "name"}
    
    def test_api_error_to_dict(self):
        """Test converting API error to dict"""
        error = APIError(
            error_code=ErrorCode.VALIDATION_ERROR,
            message="Test error",
            status_code=400,
        )
        
        error_dict = error.to_dict()
        assert error_dict["error_code"] == "VALIDATION_ERROR"
        assert error_dict["message"] == "Test error"
        assert "error_id" in error_dict
        assert "timestamp" in error_dict


class TestValidationError:
    """Test validation error"""
    
    def test_validation_error_creation(self):
        """Test creating validation error"""
        error = ValidationError(
            message="Invalid input",
            details={"field": "name"},
        )
        
        assert error.error_code == ErrorCode.VALIDATION_ERROR
        assert error.message == "Invalid input"
        assert error.status_code == 400
        assert error.details == {"field": "name"}
    
    def test_validation_error_response(self):
        """Test validation error response"""
        error = ValidationError("Invalid input")
        response = error.to_response()
        
        assert response.error_code == "VALIDATION_ERROR"
        assert response.message == "Invalid input"


class TestAuthenticationError:
    """Test authentication error"""
    
    def test_authentication_error_creation(self):
        """Test creating authentication error"""
        error = AuthenticationError(
            message="Invalid credentials",
            error_code=ErrorCode.UNAUTHORIZED,
        )
        
        assert error.error_code == ErrorCode.UNAUTHORIZED
        assert error.message == "Invalid credentials"
        assert error.status_code == 401
    
    def test_authentication_error_with_expired_token(self):
        """Test authentication error with expired token"""
        error = AuthenticationError(
            message="Token expired",
            error_code=ErrorCode.EXPIRED_TOKEN,
        )
        
        assert error.error_code == ErrorCode.EXPIRED_TOKEN


class TestAuthorizationError:
    """Test authorization error"""
    
    def test_authorization_error_creation(self):
        """Test creating authorization error"""
        error = AuthorizationError(
            message="Insufficient permissions",
            error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
        )
        
        assert error.error_code == ErrorCode.INSUFFICIENT_PERMISSIONS
        assert error.message == "Insufficient permissions"
        assert error.status_code == 403


class TestNotFoundError:
    """Test not found error"""
    
    def test_not_found_error_creation(self):
        """Test creating not found error"""
        error = NotFoundError(
            message="Feature not found",
            error_code=ErrorCode.FEATURE_NOT_FOUND,
        )
        
        assert error.error_code == ErrorCode.FEATURE_NOT_FOUND
        assert error.message == "Feature not found"
        assert error.status_code == 404


class TestConflictError:
    """Test conflict error"""
    
    def test_conflict_error_creation(self):
        """Test creating conflict error"""
        error = ConflictError(
            message="Phase already approved",
            error_code=ErrorCode.PHASE_ALREADY_APPROVED,
        )
        
        assert error.error_code == ErrorCode.PHASE_ALREADY_APPROVED
        assert error.message == "Phase already approved"
        assert error.status_code == 409


class TestRateLimitError:
    """Test rate limit error"""
    
    def test_rate_limit_error_creation(self):
        """Test creating rate limit error"""
        error = RateLimitError(
            message="Too many requests",
            details={"limit": 5, "window": "1 minute"},
        )
        
        assert error.error_code == ErrorCode.RATE_LIMIT_EXCEEDED
        assert error.message == "Too many requests"
        assert error.status_code == 429
        assert error.details["limit"] == 5


class TestInternalServerError:
    """Test internal server error"""
    
    def test_internal_server_error_creation(self):
        """Test creating internal server error"""
        error = InternalServerError(
            message="Database connection failed",
            error_code=ErrorCode.DATABASE_CONNECTION_ERROR,
        )
        
        assert error.error_code == ErrorCode.DATABASE_CONNECTION_ERROR
        assert error.message == "Database connection failed"
        assert error.status_code == 500


class TestServiceUnavailableError:
    """Test service unavailable error"""
    
    def test_service_unavailable_error_creation(self):
        """Test creating service unavailable error"""
        error = ServiceUnavailableError(
            message="GitHub OAuth service unavailable",
        )
        
        assert error.error_code == ErrorCode.SERVICE_UNAVAILABLE
        assert error.message == "GitHub OAuth service unavailable"
        assert error.status_code == 503


class TestRedactSensitiveData:
    """Test sensitive data redaction"""
    
    def test_redact_password(self):
        """Test redacting password"""
        data = {"username": "user", "password": "secret123"}
        redacted = redact_sensitive_data(data)
        
        assert redacted["username"] == "user"
        assert redacted["password"] == "[REDACTED]"
    
    def test_redact_api_key(self):
        """Test redacting API key"""
        data = {"service": "openai", "api_key": "sk-1234567890"}
        redacted = redact_sensitive_data(data)
        
        assert redacted["service"] == "openai"
        assert redacted["api_key"] == "[REDACTED]"
    
    def test_redact_token(self):
        """Test redacting token"""
        data = {"token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"}
        redacted = redact_sensitive_data(data)
        
        assert redacted["token"] == "[REDACTED]"
    
    def test_redact_multiple_sensitive_fields(self):
        """Test redacting multiple sensitive fields"""
        data = {
            "username": "user",
            "password": "secret",
            "api_key": "key123",
            "token": "token123",
            "github_token": "ghp_123",
        }
        redacted = redact_sensitive_data(data)
        
        assert redacted["username"] == "user"
        assert redacted["password"] == "[REDACTED]"
        assert redacted["api_key"] == "[REDACTED]"
        assert redacted["token"] == "[REDACTED]"
        assert redacted["github_token"] == "[REDACTED]"
    
    def test_redact_preserves_non_sensitive_data(self):
        """Test that redaction preserves non-sensitive data"""
        data = {
            "id": "123",
            "name": "Test",
            "email": "test@example.com",
            "password": "secret",
        }
        redacted = redact_sensitive_data(data)
        
        assert redacted["id"] == "123"
        assert redacted["name"] == "Test"
        assert redacted["email"] == "test@example.com"
        assert redacted["password"] == "[REDACTED]"


class TestErrorIdGeneration:
    """Test error ID generation"""
    
    def test_error_id_is_uuid(self):
        """Test that error ID is a valid UUID"""
        error = APIError(
            error_code=ErrorCode.VALIDATION_ERROR,
            message="Test",
            status_code=400,
        )
        
        # UUID format: 8-4-4-4-12 hex digits
        import re
        uuid_pattern = r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
        assert re.match(uuid_pattern, error.error_id)
    
    def test_error_id_is_unique(self):
        """Test that each error gets a unique ID"""
        error1 = APIError(
            error_code=ErrorCode.VALIDATION_ERROR,
            message="Test",
            status_code=400,
        )
        error2 = APIError(
            error_code=ErrorCode.VALIDATION_ERROR,
            message="Test",
            status_code=400,
        )
        
        assert error1.error_id != error2.error_id
    
    def test_custom_error_id(self):
        """Test providing custom error ID"""
        custom_id = "custom-error-id-123"
        error = APIError(
            error_code=ErrorCode.VALIDATION_ERROR,
            message="Test",
            status_code=400,
            error_id=custom_id,
        )
        
        assert error.error_id == custom_id


class TestErrorTimestamp:
    """Test error timestamp"""
    
    def test_timestamp_is_iso_format(self):
        """Test that timestamp is in ISO format"""
        error = APIError(
            error_code=ErrorCode.VALIDATION_ERROR,
            message="Test",
            status_code=400,
        )
        
        # Should be ISO format with Z suffix
        assert error.timestamp.endswith("Z")
        # Should be parseable as ISO format
        datetime.fromisoformat(error.timestamp.replace("Z", "+00:00"))


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
