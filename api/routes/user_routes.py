"""User management API routes."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from auth.fastapi_users_config import current_active_user
from auth.schemas import UserProfile, UserRead
from core.database import get_async_session
from core.models import User
from services.user.user_repository import UserRepository
from services.user.user_service import UserService


class CustomDomainRequest(BaseModel):
    """Request model for adding a custom domain."""
    domain: str = Field(..., min_length=1, max_length=100, description="Custom domain name")

router = APIRouter(prefix="/api/user-custom", tags=["user-custom"])


# Dependency injection
async def get_user_service(
    session=Depends(get_async_session),
) -> UserService:
    """Get user service with injected repository.

    Args:
        session: Async database session

    Returns:
        UserService instance
    """
    repository = UserRepository(session)
    return UserService(repository)


@router.get("/profile", response_model=UserProfile)
async def get_current_user_profile(
    user: User = Depends(current_active_user),
    service: UserService = Depends(get_user_service),
) -> dict:
    """Get current user profile with stats.

    Args:
        user: Current authenticated user
        service: User service (injected)

    Returns:
        User profile with statistics

    Raises:
        HTTPException: If user not found
    """
    try:
        return await service.get_user_profile(user.id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.patch("/profile", response_model=UserRead)
async def update_current_user_profile(
    github_username: str | None = None,
    user: User = Depends(current_active_user),
    service: UserService = Depends(get_user_service),
) -> User:
    """Update current user profile.

    Args:
        github_username: New GitHub username (optional)
        user: Current authenticated user
        service: User service (injected)

    Returns:
        Updated user

    Raises:
        HTTPException: If update fails
    """
    try:
        return await service.update_user_profile(user.id, github_username)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post("/verify-email", response_model=UserRead)
async def verify_email(
    user: User = Depends(current_active_user),
    service: UserService = Depends(get_user_service),
) -> User:
    """Verify current user email.

    Args:
        user: Current authenticated user
        service: User service (injected)

    Returns:
        Updated user

    Raises:
        HTTPException: If user not found
    """
    try:
        return await service.verify_email(user.id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.post("/deactivate", response_model=UserRead)
async def deactivate_account(
    user: User = Depends(current_active_user),
    service: UserService = Depends(get_user_service),
) -> User:
    """Deactivate current user account.

    Args:
        user: Current authenticated user
        service: User service (injected)

    Returns:
        Updated user

    Raises:
        HTTPException: If user not found
    """
    try:
        return await service.deactivate_account(user.id)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )


@router.get("/test-endpoint")
async def test_endpoint() -> dict:
    """Test endpoint without authentication."""
    print("[DEBUG] Test endpoint called - no auth required")
    return {"message": "Test endpoint working", "custom_domains": []}


@router.get("/health")
async def health_check() -> dict:
    """Health check endpoint without authentication."""
    print("[DEBUG] Health check endpoint called")
    return {"status": "ok", "message": "User routes are working"}


@router.get("/custom-domains")
async def get_custom_domains() -> dict:
    """Get user's custom domains for user story generation - TEMP: No auth for testing."""
    print(f"[DEBUG] get_custom_domains called WITHOUT authentication")
    return {"custom_domains": [], "message": "Test endpoint working without auth"}


@router.post("/custom-domains")
async def add_custom_domain(
    request: CustomDomainRequest,
    session=Depends(get_async_session),
    user: User = Depends(current_active_user),
) -> dict:
    """Add a custom domain for user story generation.

    Args:
        request: Request containing domain
        session: Database session
        user: Current authenticated user

    Returns:
        Updated list of custom domains

    Raises:
        HTTPException: If domain is invalid or already exists
    """
    domain = request.domain.strip()

    # Get current domains
    custom_domains = user.custom_domains or []
    
    # Check if domain already exists
    if domain in custom_domains:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Domain already exists",
        )

    # Add new domain
    custom_domains.append(domain)
    user.custom_domains = custom_domains

    # Save to database
    session.add(user)
    await session.commit()
    await session.refresh(user)

    return {"custom_domains": user.custom_domains}
