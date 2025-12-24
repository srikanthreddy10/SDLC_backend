"""Authentication service for handling authentication business logic."""

from sqlalchemy.orm import Session

from auth.auth import verify_token
from core.models import User
from errors.error_handler import AuthenticationError, ErrorCode
from services.user.user_service import UserService


class AuthenticationService:
    """Service for authentication operations.

    Handles JWT token verification and user authentication.
    Header validation is handled by FastAPI's HTTPBearer security scheme.
    """

    @staticmethod
    def authenticate_token(token: str, db: Session) -> User:
        """Authenticate a user from a JWT token.

        Args:
            token: JWT token string
            db: Database session

        Returns:
            Authenticated user

        Raises:
            AuthenticationError: If token is invalid or user not found
        """
        # Verify token validity
        token_data = verify_token(token)
        if not token_data:
            raise AuthenticationError(
                message="Invalid or expired token",
                error_code=ErrorCode.EXPIRED_TOKEN,
            )

        # Get user from database
        user = UserService.get_user_by_id(db, token_data.user_id)
        if not user:
            raise AuthenticationError(
                message="User not found",
                error_code=ErrorCode.USER_NOT_FOUND,
            )

        return user
