"""Repository layer for data access.

This module provides repository classes that abstract database operations
and provide a clean interface for services to interact with data.
"""

from repositories.base_repository import BaseRepository
from repositories.user_story_repository import UserStoryRepository

__all__ = [
    "BaseRepository",
    "UserStoryRepository",
]
