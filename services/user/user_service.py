"""User service - business logic layer."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from core.models import User
from services.user.user_repository import UserRepository


class UserService:
    """User service - business logic layer.

    Handles user-related business logic.
    Depends on UserRepository for data access.
    Follows Single Responsibility Principle.
    """

    def __init__(self, repository: UserRepository):
        """Initialize with injected repository.

        Args:
            repository: UserRepository instance
        """
        self.repository = repository

    async def get_user_profile(self, user_id: UUID) -> dict:
        """Get user profile with stats.

        Args:
            user_id: User UUID

        Returns:
            User profile dictionary with stats

        Raises:
            ValueError: If user not found
        """
        user = await self.repository.get_by_id(user_id)
        if not user:
            raise ValueError(f"User {user_id} not found")

        feedback_count = await self.repository.get_feedback_count(user_id)
        last_activity = await self.repository.get_last_activity(user_id)

        return {
            "id": user.id,
            "email": user.email,
            "github_username": user.github_username,
            "roles": user.roles,
            "is_verified": user.is_verified,
            "created_at": user.created_at,
            "feedback_count": feedback_count,
            "last_activity": last_activity,
        }

    async def update_user_profile(
        self,
        user_id: UUID,
        github_username: Optional[str] = None,
    ) -> User:
        """Update user profile.

        Args:
            user_id: User UUID
            github_username: New GitHub username (optional)

        Returns:
            Updated user

        Raises:
            ValueError: If user not found or username already taken
        """
        user = await self.repository.get_by_id(user_id)
        if not user:
            raise ValueError(f"User {user_id} not found")

        if github_username:
            # Check if username is already taken
            existing = await self.repository.get_by_github_username(github_username)
            if existing and existing.id != user_id:
                raise ValueError(f"GitHub username {github_username} already taken")

            user.github_username = github_username

        user.updated_at = datetime.utcnow()
        return await self.repository.update(user)

    async def verify_email(self, user_id: UUID) -> User:
        """Mark email as verified.

        Args:
            user_id: User UUID

        Returns:
            Updated user

        Raises:
            ValueError: If user not found
        """
        user = await self.repository.get_by_id(user_id)
        if not user:
            raise ValueError(f"User {user_id} not found")

        user.is_verified = True
        user.updated_at = datetime.utcnow()
        return await self.repository.update(user)

    async def deactivate_account(self, user_id: UUID) -> User:
        """Deactivate user account.

        Args:
            user_id: User UUID

        Returns:
            Updated user

        Raises:
            ValueError: If user not found
        """
        user = await self.repository.get_by_id(user_id)
        if not user:
            raise ValueError(f"User {user_id} not found")

        user.is_active = False
        user.updated_at = datetime.utcnow()
        return await self.repository.update(user)
