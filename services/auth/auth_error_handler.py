"""Authentication error handling service."""

from typing import Dict, Any, Optional

from fastapi import HTTPException, status
from fastapi.security import HTTPBearer
from starlette.requests import Request

from errors.error_handler import (
    AuthenticationError,
    AuthorizationError,
    ErrorCode,
)


class AuthenticationErrorHandler:
    """Service for handling authentication errors and converting to HTTP responses."""

    @staticmethod
    def handle_authentication_error(error: AuthenticationError) -> Dict[str, Any]:
        """Convert AuthenticationError to HTTP response.

        Args:
            error: AuthenticationError instance

        Returns:
            Dictionary with error details for HTTP response
        """
        return {
            "error_code": error.error_code,
            "message": error.message,
            "details": error.details if hasattr(error, "details") else None,
        }

    @staticmethod
    def handle_authorization_error(error: AuthorizationError) -> Dict[str, Any]:
        """Convert AuthorizationError to HTTP response.

        Args:
            error: AuthorizationError instance

        Returns:
            Dictionary with error details for HTTP response
        """
        return {
            "error_code": error.error_code,
            "message": error.message,
            "details": error.details if hasattr(error, "details") else None,
        }

    @staticmethod
    def get_http_status_code(error_code: str) -> int:
        """Get HTTP status code for error code.

        Args:
            error_code: Error code string

        Returns:
            HTTP status code
        """
        status_code_map = {
            ErrorCode.UNAUTHORIZED: 401,
            ErrorCode.INVALID_TOKEN: 401,
            ErrorCode.EXPIRED_TOKEN: 401,
            ErrorCode.USER_NOT_FOUND: 401,
            ErrorCode.INSUFFICIENT_PERMISSIONS: 403,
            ErrorCode.FORBIDDEN: 403,
        }
        return status_code_map.get(error_code, 401)


class CustomHTTPBearer(HTTPBearer):
    """Custom HTTPBearer that returns proper error responses.

    Extends FastAPI's HTTPBearer to return 401 Unauthorized with proper
    error format when authentication fails.
    """

    async def __call__(self, request: Request) -> Optional[Any]:
        """Handle HTTP Bearer authentication.

        Args:
            request: Starlette request object

        Returns:
            HTTPAuthorizationCredentials if valid, raises HTTPException otherwise

        Raises:
            HTTPException: If authentication fails
        """
        try:
            return await super().__call__(request)
        except HTTPException as e:
            # Convert HTTPBearer's 403 to 401 with proper error format
            error_response = {
                "error_code": ErrorCode.UNAUTHORIZED,
                "message": "Missing or invalid authorization header",
                "details": None,
            }
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=error_response,
            )
