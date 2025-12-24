"""User repository - data access layer."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import User, UserStoryFeedback


class UserRepository:
    """User repository - data access layer.

    Handles all database operations for User model.
    Follows repository pattern for data access abstraction.
    """

    def __init__(self, session: AsyncSession):
        """Initialize with database session.

        Args:
            session: Async database session
        """
        self.session = session

    async def get_by_id(self, user_id: UUID) -> Optional[User]:
        """Get user by ID.

        Args:
            user_id: User UUID

        Returns:
            User if found, None otherwise
        """
        result = await self.session.execute(select(User).where(User.id == user_id))
        return result.scalars().first()

    async def get_by_email(self, email: str) -> Optional[User]:
        """Get user by email.

        Args:
            email: User email address

        Returns:
            User if found, None otherwise
        """
        result = await self.session.execute(select(User).where(User.email == email))
        return result.scalars().first()

    async def get_by_github_username(self, username: str) -> Optional[User]:
        """Get user by GitHub username.

        Args:
            username: GitHub username

        Returns:
            User if found, None otherwise
        """
        result = await self.session.execute(
            select(User).where(User.github_username == username)
        )
        return result.scalars().first()

    async def create(self, user: User) -> User:
        """Create new user.

        Args:
            user: User object to create

        Returns:
            Created user with ID
        """
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user

    async def update(self, user: User) -> User:
        """Update user.

        Args:
            user: User object with updated fields

        Returns:
            Updated user
        """
        await self.session.merge(user)
        await self.session.commit()
        return user

    async def delete(self, user_id: UUID) -> bool:
        """Delete user.

        Args:
            user_id: User UUID to delete

        Returns:
            True if deleted, False if not found
        """
        user = await self.get_by_id(user_id)
        if not user:
            return False

        await self.session.delete(user)
        await self.session.commit()
        return True

    async def get_feedback_count(self, user_id: UUID) -> int:
        """Get user feedback count.

        Args:
            user_id: User UUID

        Returns:
            Number of feedback items for user
        """
        result = await self.session.execute(
            select(func.count(UserStoryFeedback.id)).where(
                UserStoryFeedback.user_id == user_id
            )
        )
        return result.scalar() or 0

    async def get_last_activity(self, user_id: UUID) -> Optional[datetime]:
        """Get user last activity timestamp.

        Args:
            user_id: User UUID

        Returns:
            Last activity timestamp or None
        """
        result = await self.session.execute(
            select(func.max(UserStoryFeedback.created_at)).where(
                UserStoryFeedback.user_id == user_id
            )
        )
        return result.scalar()
