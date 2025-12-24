"""Unit tests for CompatibleSQLAlchemyUserDatabase."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from auth.fastapi_users_config import CompatibleSQLAlchemyUserDatabase
from core.models import User


@pytest.fixture
def mock_session():
    """Create a mock async session."""
    session = AsyncMock()
    session.add = MagicMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    return session


@pytest.fixture
def user_database(mock_session):
    """Create a CompatibleSQLAlchemyUserDatabase instance."""
    return CompatibleSQLAlchemyUserDatabase(mock_session, User)


@pytest.mark.asyncio
async def test_create_with_dict_only(user_database, mock_session):
    """Test create method with only required dict parameter."""
    # Arrange
    user_id = uuid4()
    create_dict = {
        "email": "test@example.com",
        "hashed_password": "hashed_password_123",
        "is_active": True,
        "is_superuser": False,
        "is_verified": False,
    }
    
    expected_user = User(
        id=user_id,
        email="test@example.com",
        hashed_password="hashed_password_123",
        is_active=True,
        is_superuser=False,
        is_verified=False,
    )
    
    # Mock the parent create method
    with patch.object(
        CompatibleSQLAlchemyUserDatabase.__bases__[0],
        'create',
        new_callable=AsyncMock,
        return_value=expected_user
    ) as mock_parent_create:
        # Act
        result = await user_database.create(create_dict)
        
        # Assert
        mock_parent_create.assert_called_once_with(create_dict)
        assert result == expected_user
        assert result.email == "test@example.com"


@pytest.mark.asyncio
async def test_create_with_safe_parameter(user_database, mock_session):
    """Test create method with safe parameter (should be ignored)."""
    # Arrange
    user_id = uuid4()
    create_dict = {
        "email": "test@example.com",
        "hashed_password": "hashed_password_123",
        "is_active": True,
        "is_superuser": False,
        "is_verified": False,
    }
    
    expected_user = User(
        id=user_id,
        email="test@example.com",
        hashed_password="hashed_password_123",
        is_active=True,
        is_superuser=False,
        is_verified=False,
    )
    
    # Mock the parent create method
    with patch.object(
        CompatibleSQLAlchemyUserDatabase.__bases__[0],
        'create',
        new_callable=AsyncMock,
        return_value=expected_user
    ) as mock_parent_create:
        # Act
        result = await user_database.create(create_dict, safe=True)
        
        # Assert
        mock_parent_create.assert_called_once_with(create_dict)
        assert result == expected_user


@pytest.mark.asyncio
async def test_create_with_request_parameter(user_database, mock_session):
    """Test create method with request parameter (should be ignored)."""
    # Arrange
    user_id = uuid4()
    create_dict = {
        "email": "test@example.com",
        "hashed_password": "hashed_password_123",
        "is_active": True,
        "is_superuser": False,
        "is_verified": False,
    }
    
    expected_user = User(
        id=user_id,
        email="test@example.com",
        hashed_password="hashed_password_123",
        is_active=True,
        is_superuser=False,
        is_verified=False,
    )
    
    mock_request = MagicMock()
    
    # Mock the parent create method
    with patch.object(
        CompatibleSQLAlchemyUserDatabase.__bases__[0],
        'create',
        new_callable=AsyncMock,
        return_value=expected_user
    ) as mock_parent_create:
        # Act
        result = await user_database.create(create_dict, request=mock_request)
        
        # Assert
        mock_parent_create.assert_called_once_with(create_dict)
        assert result == expected_user


@pytest.mark.asyncio
async def test_create_with_all_parameters(user_database, mock_session):
    """Test create method with all parameters (safe and request should be ignored)."""
    # Arrange
    user_id = uuid4()
    create_dict = {
        "email": "test@example.com",
        "hashed_password": "hashed_password_123",
        "is_active": True,
        "is_superuser": False,
        "is_verified": False,
    }
    
    expected_user = User(
        id=user_id,
        email="test@example.com",
        hashed_password="hashed_password_123",
        is_active=True,
        is_superuser=False,
        is_verified=False,
    )
    
    mock_request = MagicMock()
    
    # Mock the parent create method
    with patch.object(
        CompatibleSQLAlchemyUserDatabase.__bases__[0],
        'create',
        new_callable=AsyncMock,
        return_value=expected_user
    ) as mock_parent_create:
        # Act
        result = await user_database.create(create_dict, safe=True, request=mock_request)
        
        # Assert
        mock_parent_create.assert_called_once_with(create_dict)
        assert result == expected_user
        assert result.email == "test@example.com"
        assert result.hashed_password == "hashed_password_123"


@pytest.mark.asyncio
async def test_create_preserves_all_user_fields(user_database, mock_session):
    """Test that create method preserves all user fields including custom ones."""
    # Arrange
    user_id = uuid4()
    create_dict = {
        "email": "test@example.com",
        "hashed_password": "hashed_password_123",
        "is_active": True,
        "is_superuser": False,
        "is_verified": False,
        "github_username": "testuser",
        "roles": "user",
    }
    
    expected_user = User(
        id=user_id,
        email="test@example.com",
        hashed_password="hashed_password_123",
        is_active=True,
        is_superuser=False,
        is_verified=False,
        github_username="testuser",
        roles="user",
    )
    
    # Mock the parent create method
    with patch.object(
        CompatibleSQLAlchemyUserDatabase.__bases__[0],
        'create',
        new_callable=AsyncMock,
        return_value=expected_user
    ) as mock_parent_create:
        # Act
        result = await user_database.create(create_dict)
        
        # Assert
        mock_parent_create.assert_called_once_with(create_dict)
        assert result.github_username == "testuser"
        assert result.roles == "user"
