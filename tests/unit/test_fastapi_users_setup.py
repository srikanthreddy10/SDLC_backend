"""Tests for FastAPI-Users setup and configuration."""

import pytest
from fastapi_users import FastAPIUsers

from auth.fastapi_users_config import auth_backend, fastapi_users, jwt_strategy
from core.models import User


def test_fastapi_users_imported():
    """Test FastAPI-Users is imported successfully."""
    assert FastAPIUsers is not None


def test_fastapi_users_configured():
    """Test FastAPI-Users is configured."""
    assert fastapi_users is not None
    assert auth_backend is not None
    assert jwt_strategy is not None


def test_user_model_has_required_fields():
    """Test User model has FastAPI-Users required fields."""
    # Check that User model has required fields
    assert hasattr(User, "id")
    assert hasattr(User, "email")
    assert hasattr(User, "hashed_password")
    assert hasattr(User, "is_active")
    assert hasattr(User, "is_superuser")
    assert hasattr(User, "is_verified")


def test_user_model_preserves_custom_fields():
    """Test User model preserves custom fields."""
    assert hasattr(User, "user_id")
    assert hasattr(User, "github_username")
    assert hasattr(User, "roles")
    assert hasattr(User, "created_at")
    assert hasattr(User, "updated_at")


def test_auth_backend_name():
    """Test authentication backend is named correctly."""
    assert auth_backend.name == "jwt"


def test_jwt_strategy_configured():
    """Test JWT strategy is configured with correct settings."""
    assert jwt_strategy.secret is not None
    assert jwt_strategy.lifetime_seconds > 0
    assert jwt_strategy.algorithm == "HS256"
