"""OAuth2 service for handling OAuth2 authentication flows."""

import logging
import secrets
from typing import Optional
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from clients.oauth2_client import GitHubOAuth2Client, GoogleOAuth2Client, OAuth2UserInfo
from core.models import User
from services.user.user_repository import UserRepository

logger = logging.getLogger(__name__)


class OAuth2Service:
    """OAuth2 service for handling OAuth2 authentication.

    Manages OAuth2 flows including authorization, token exchange,
    and user creation/linking.
    """

    def __init__(self, db: AsyncSession):
        """Initialize OAuth2 service.

        Args:
            db: Async database session
        """
        self.db = db
        self.user_repo = UserRepository(db)
        self.github_client = GitHubOAuth2Client()
        self.google_client = GoogleOAuth2Client()

    async def get_github_authorization_url(self) -> tuple[str, str]:
        """Get GitHub authorization URL.

        Returns:
            Tuple of (authorization_url, state)
        """
        state = secrets.token_urlsafe(32)
        url = await self.github_client.get_authorization_url(state)
        return url, state

    async def get_google_authorization_url(self) -> tuple[str, str]:
        """Get Google authorization URL.

        Returns:
            Tuple of (authorization_url, state)
        """
        state = secrets.token_urlsafe(32)
        url = await self.google_client.get_authorization_url(state)
        return url, state

    async def handle_github_callback(self, code: str) -> Optional[User]:
        """Handle GitHub OAuth2 callback.

        Args:
            code: Authorization code from GitHub

        Returns:
            User instance if successful, None otherwise
        """
        try:
            # Exchange code for token
            access_token = await self.github_client.exchange_code_for_token(code)

            # Get user info
            user_info = await self.github_client.get_user_info(access_token)

            # Create or link user
            user = await self._create_or_link_user(user_info)
            return user

        except Exception as e:
            logger.error(f"Error handling GitHub callback: {str(e)}")
            return None

    async def handle_google_callback(self, code: str) -> Optional[User]:
        """Handle Google OAuth2 callback.

        Args:
            code: Authorization code from Google

        Returns:
            User instance if successful, None otherwise
        """
        try:
            # Exchange code for token
            access_token = await self.google_client.exchange_code_for_token(code)

            # Get user info
            user_info = await self.google_client.get_user_info(access_token)

            # Create or link user
            user = await self._create_or_link_user(user_info)
            return user

        except Exception as e:
            logger.error(f"Error handling Google callback: {str(e)}")
            return None

    async def _create_or_link_user(self, user_info: OAuth2UserInfo) -> Optional[User]:
        """Create new user or link existing user to OAuth2 provider.

        Args:
            user_info: OAuth2 user information

        Returns:
            User instance if successful, None otherwise
        """
        try:
            # Check if user exists by email
            stmt = select(User).where(User.email == user_info.email)
            result = await self.db.execute(stmt)
            existing_user = result.scalars().first()

            if existing_user:
                # Link OAuth2 provider to existing user
                if user_info.provider == "github":
                    existing_user.github_id = user_info.id
                    existing_user.github_username = user_info.name
                # Add Google linking if needed
                await self.db.commit()
                logger.info(
                    f"Linked {user_info.provider} to existing user",
                    extra={"user_id": existing_user.id, "provider": user_info.provider},
                )
                return existing_user

            # Create new user
            new_user = User(
                id=uuid4(),
                email=user_info.email,
                hashed_password="",  # OAuth2 users don't have passwords
                is_active=True,
                is_verified=True,  # OAuth2 emails are verified by provider
                is_superuser=False,
            )

            # Set provider-specific fields
            if user_info.provider == "github":
                new_user.github_id = user_info.id
                new_user.github_username = user_info.name

            self.db.add(new_user)
            await self.db.commit()
            await self.db.refresh(new_user)

            logger.info(
                f"Created new user via {user_info.provider}",
                extra={"user_id": new_user.id, "provider": user_info.provider},
            )
            return new_user

        except Exception as e:
            logger.error(f"Error creating or linking user: {str(e)}")
            await self.db.rollback()
            return None
