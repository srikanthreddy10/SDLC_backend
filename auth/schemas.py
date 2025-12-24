"""User schemas for FastAPI-Users integration."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field
from fastapi_users import schemas


class UserRead(schemas.BaseUser[UUID]):
    """User read schema - for API responses."""

    id: UUID
    email: EmailStr
    is_active: bool
    is_verified: bool
    is_superuser: bool
    github_username: Optional[str] = None
    roles: str = "user"
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True
        from_attributes = True  # Pydantic v2 compatibility


class UserCreate(schemas.BaseUserCreate):
    """User create schema - for registration.
    
    Only email and password are required for registration.
    github_username is set via OAuth or profile update.
    """

    email: EmailStr
    password: str = Field(..., min_length=8, max_length=255)


class UserUpdate(schemas.BaseUserUpdate):
    """User update schema - for profile updates."""

    password: Optional[str] = Field(None, min_length=8, max_length=255)
    email: Optional[EmailStr] = None
    github_username: Optional[str] = None
    is_active: Optional[bool] = None


class UserProfile(BaseModel):
    """Extended user profile with stats."""

    id: UUID
    email: EmailStr
    github_username: Optional[str] = None
    roles: str
    is_verified: bool
    created_at: datetime
    feedback_count: int = 0
    last_activity: Optional[datetime] = None

    class Config:
        orm_mode = True
        from_attributes = True  # Pydantic v2 compatibility
