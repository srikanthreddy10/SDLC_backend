"""OAuth2 authentication routes."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from auth.fastapi_users_config import fastapi_users
from core.database import get_async_session
from services.oauth2.oauth2_service import OAuth2Service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth/oauth2", tags=["oauth2"])


@router.options("/github/callback")
async def github_callback_options():
    """Handle OPTIONS preflight for GitHub callback."""
    return {}


@router.options("/google/callback")
async def google_callback_options():
    """Handle OPTIONS preflight for Google callback."""
    return {}


@router.get("/github/authorize")
async def github_authorize():
    """Get GitHub authorization URL.

    Returns:
        Authorization URL and state
    """
    try:
        db = AsyncSession()
        service = OAuth2Service(db)
        url, state = await service.get_github_authorization_url()

        return {
            "authorization_url": url,
            "state": state,
        }

    except Exception as e:
        logger.error(f"Error getting GitHub authorization URL: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get authorization URL")


@router.get("/github/callback")
async def github_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_async_session),
):
    """Handle GitHub OAuth2 callback.

    Args:
        code: Authorization code from GitHub
        state: State parameter for CSRF protection
        db: Database session

    Returns:
        User information and access token
    """
    
    try:
        service = OAuth2Service(db)
        user = await service.handle_github_callback(code)

        if not user:
            logger.error("Failed to authenticate with GitHub")
            raise HTTPException(status_code=401, detail="Failed to authenticate with GitHub")

        # Generate JWT token
        from auth.fastapi_users_config import jwt_strategy

        token = jwt_strategy.write_token(user)

        return {
            "user": {
                "id": str(user.id),
                "email": user.email,
                "is_active": user.is_active,
                "is_verified": user.is_verified,
            },
            "access_token": token,
            "token_type": "bearer",
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error handling GitHub callback: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to process GitHub callback")


@router.get("/google/authorize")
async def google_authorize():
    """Get Google authorization URL.

    Returns:
        Authorization URL and state
    """
    try:
        db = AsyncSession()
        service = OAuth2Service(db)
        url, state = await service.get_google_authorization_url()

        return {
            "authorization_url": url,
            "state": state,
        }

    except Exception as e:
        logger.error(f"Error getting Google authorization URL: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get authorization URL")


@router.get("/google/callback")
async def google_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_async_session),
):
    """Handle Google OAuth2 callback.

    Args:
        code: Authorization code from Google
        state: State parameter for CSRF protection
        db: Database session

    Returns:
        User information and access token
    """
    
    try:
        service = OAuth2Service(db)
        user = await service.handle_google_callback(code)

        if not user:
            logger.error("Failed to authenticate with Google")
            raise HTTPException(status_code=401, detail="Failed to authenticate with Google")

        # Generate JWT token
        from auth.fastapi_users_config import jwt_strategy

        token = jwt_strategy.write_token(user)

        return {
            "user": {
                "id": str(user.id),
                "email": user.email,
                "is_active": user.is_active,
                "is_verified": user.is_verified,
            },
            "access_token": token,
            "token_type": "bearer",
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error handling Google callback: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to process Google callback")
