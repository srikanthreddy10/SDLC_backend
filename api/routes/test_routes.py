"""Test routes to verify authentication is working."""

from fastapi import APIRouter, Depends
from auth.fastapi_users_config import current_active_user
from core.models import User

router = APIRouter(prefix="/api/test", tags=["test"])


@router.get("/health")
async def health_check() -> dict:
    """Health check endpoint without authentication."""
    print("[DEBUG] Test health check endpoint called")
    return {"status": "ok", "message": "Test routes are working"}


@router.get("/auth-test")
async def auth_test(user: User = Depends(current_active_user)) -> dict:
    """Test endpoint with authentication."""
    print(f"[DEBUG] Auth test endpoint called for user: {user.id} ({user.email})")
    return {
        "status": "ok", 
        "message": "Authentication is working",
        "user_id": str(user.id),
        "user_email": user.email,
        "is_active": user.is_active
    }


@router.get("/custom-domains")
async def get_custom_domains_test(user: User = Depends(current_active_user)) -> dict:
    """Test custom domains endpoint."""
    print(f"[DEBUG] Custom domains test endpoint called for user: {user.id} ({user.email})")
    return {"custom_domains": user.custom_domains or []}