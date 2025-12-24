"""Custom login routes with simplified request format."""

from typing import Annotated, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr

from auth.fastapi_users_config import auth_backend, get_user_manager
from auth.github_oauth import get_github_oauth_client
from fastapi_users import BaseUserManager
from fastapi_users.authentication import Strategy
from core.models import User
from core.database import get_async_session
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


class LoginRequest(BaseModel):
    """Simplified login request - only email and password."""
    
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    """Login response with access token."""
    
    access_token: str
    token_type: str = "bearer"


@router.post("/login", response_model=LoginResponse)
async def login(
    credentials: LoginRequest,
    user_manager: BaseUserManager[User, UUID] = Depends(get_user_manager),
    strategy: Strategy = Depends(auth_backend.get_strategy),
):
    """Login with email and password.
    
    Args:
        credentials: Login credentials (email and password)
        user_manager: User manager instance
        strategy: Authentication strategy
        
    Returns:
        LoginResponse with access token
        
    Raises:
        HTTPException: If credentials are invalid
    """
    # Get user by email
    user = await user_manager.get_by_email(credentials.email)
    
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="LOGIN_BAD_CREDENTIALS"
        )
    
    # Verify password
    verified, updated_password_hash = user_manager.password_helper.verify_and_update(
        credentials.password, user.hashed_password
    )
    
    if not verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="LOGIN_BAD_CREDENTIALS"
        )
    
    # Check if user is active
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="LOGIN_USER_NOT_ACTIVE"
        )
    
    # Update password hash if needed (e.g., algorithm changed)
    if updated_password_hash is not None:
        user.hashed_password = updated_password_hash
        await user_manager.user_db.update(user, {"hashed_password": updated_password_hash})
    
    # Generate token
    token = await strategy.write_token(user)
    
    return LoginResponse(
        access_token=token,
        token_type="bearer"
    )


@router.post("/logout")
async def logout(
    token: str = Depends(auth_backend.get_strategy),
):
    """Logout endpoint.
    
    Note: With JWT, logout is typically handled client-side by removing the token.
    This endpoint is provided for consistency but doesn't invalidate the token.
    """
    return {"detail": "Successfully logged out"}
