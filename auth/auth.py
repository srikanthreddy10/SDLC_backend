"""Authentication utilities for JWT and password management."""

from datetime import datetime, timedelta
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel

from core.config import get_settings

settings = get_settings()

# Password hashing context - use pbkdf2_sha256 (built-in, no external dependencies)
pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


class TokenData(BaseModel):
    """Token data model."""

    user_id: str
    email: str
    roles: list[str]


class TokenResponse(BaseModel):
    """Token response model."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int


def hash_password(password: str) -> str:
    """Hash a password using argon2 or pbkdf2.

    Args:
        password: Plain text password to hash

    Returns:
        Hashed password string
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash.

    Args:
        plain_password: Plain text password to verify
        hashed_password: Hashed password to compare against

    Returns:
        True if password matches, False otherwise
    """
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(
    user_id: str,
    email: str,
    roles: list[str],
    expires_delta: Optional[timedelta] = None,
) -> TokenResponse:
    """Create a JWT access token.

    Args:
        user_id: User ID
        email: User email
        roles: User roles
        expires_delta: Optional expiration delta

    Returns:
        TokenResponse with access token and metadata
    """
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=settings.jwt_expiration_hours)

    to_encode = {
        "user_id": user_id,
        "email": email,
        "roles": roles,
        "exp": expire,
    }

    encoded_jwt = jwt.encode(
        to_encode,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    expires_in = int((expire - datetime.utcnow()).total_seconds())

    return TokenResponse(
        access_token=encoded_jwt,
        token_type="bearer",
        expires_in=expires_in,
    )


def verify_token(token: str) -> Optional[TokenData]:
    """Verify a JWT token and return the token data.

    Args:
        token: JWT token string

    Returns:
        TokenData if valid, None otherwise
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        user_id = payload.get("user_id")
        email = payload.get("email")
        roles = payload.get("roles", [])

        if not user_id or not email:
            return None

        return TokenData(user_id=user_id, email=email, roles=roles)
    except JWTError:
        return None


def extract_token_from_header(authorization: str) -> Optional[str]:
    """Extract JWT token from Authorization header.

    Args:
        authorization: Authorization header value (e.g., "Bearer <token>")

    Returns:
        Token string if valid format, None otherwise
    """
    if not authorization:
        return None

    parts = authorization.split()

    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None

    return parts[1]
