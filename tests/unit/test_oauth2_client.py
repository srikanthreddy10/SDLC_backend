"""Unit tests for OAuth2 clients."""

import pytest
from unittest.mock import AsyncMock, patch

from clients.oauth2_client import GitHubOAuth2Client, GoogleOAuth2Client, OAuth2UserInfo


@pytest.fixture
def github_client():
    """Create GitHub OAuth2 client."""
    return GitHubOAuth2Client(
        client_id="test-client-id",
        client_secret="test-client-secret",
        redirect_uri="http://localhost:3000/callback",
    )


@pytest.fixture
def google_client():
    """Create Google OAuth2 client."""
    return GoogleOAuth2Client(
        client_id="test-client-id",
        client_secret="test-client-secret",
        redirect_uri="http://localhost:3000/callback",
    )


@pytest.mark.asyncio
async def test_github_get_authorization_url(github_client):
    """Test getting GitHub authorization URL."""
    url, state = await github_client.get_authorization_url("test-state"), "test-state"

    assert "https://github.com/login/oauth/authorize" in url
    assert "client_id=test-client-id" in url
    assert "redirect_uri=http" in url


@pytest.mark.asyncio
async def test_github_exchange_code_for_token(github_client):
    """Test exchanging GitHub code for token."""
    with patch("clients.oauth2_client.httpx.AsyncClient") as mock_client:
        # Setup mock
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"access_token": "test-token"}

        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client.return_value.__aenter__.return_value = mock_client_instance

        # Exchange code
        token = await github_client.exchange_code_for_token("test-code")

        # Verify
        assert token == "test-token"
        mock_client_instance.post.assert_called_once()


@pytest.mark.asyncio
async def test_github_get_user_info(github_client):
    """Test getting GitHub user info."""
    with patch("clients.oauth2_client.httpx.AsyncClient") as mock_client:
        # Setup mock
        mock_user_response = AsyncMock()
        mock_user_response.status_code = 200
        mock_user_response.json.return_value = {
            "id": 12345,
            "login": "testuser",
            "name": "Test User",
            "email": "test@example.com",
            "avatar_url": "https://example.com/avatar.jpg",
        }

        mock_client_instance = AsyncMock()
        mock_client_instance.get.return_value = mock_user_response
        mock_client.return_value.__aenter__.return_value = mock_client_instance

        # Get user info
        user_info = await github_client.get_user_info("test-token")

        # Verify
        assert user_info.id == "12345"
        assert user_info.email == "test@example.com"
        assert user_info.name == "Test User"
        assert user_info.provider == "github"


@pytest.mark.asyncio
async def test_google_get_authorization_url(google_client):
    """Test getting Google authorization URL."""
    url, state = await google_client.get_authorization_url("test-state"), "test-state"

    assert "https://accounts.google.com/o/oauth2/v2/auth" in url
    assert "client_id=test-client-id" in url
    assert "redirect_uri=http" in url


@pytest.mark.asyncio
async def test_google_exchange_code_for_token(google_client):
    """Test exchanging Google code for token."""
    with patch("clients.oauth2_client.httpx.AsyncClient") as mock_client:
        # Setup mock
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"access_token": "test-token"}

        mock_client_instance = AsyncMock()
        mock_client_instance.post.return_value = mock_response
        mock_client.return_value.__aenter__.return_value = mock_client_instance

        # Exchange code
        token = await google_client.exchange_code_for_token("test-code")

        # Verify
        assert token == "test-token"
        mock_client_instance.post.assert_called_once()


@pytest.mark.asyncio
async def test_google_get_user_info(google_client):
    """Test getting Google user info."""
    with patch("clients.oauth2_client.httpx.AsyncClient") as mock_client:
        # Setup mock
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "id": "google-user-id",
            "email": "test@example.com",
            "name": "Test User",
            "picture": "https://example.com/picture.jpg",
        }

        mock_client_instance = AsyncMock()
        mock_client_instance.get.return_value = mock_response
        mock_client.return_value.__aenter__.return_value = mock_client_instance

        # Get user info
        user_info = await google_client.get_user_info("test-token")

        # Verify
        assert user_info.id == "google-user-id"
        assert user_info.email == "test@example.com"
        assert user_info.name == "Test User"
        assert user_info.provider == "google"


@pytest.mark.asyncio
async def test_oauth2_user_info_model():
    """Test OAuth2UserInfo model."""
    user_info = OAuth2UserInfo(
        id="123",
        email="test@example.com",
        name="Test User",
        avatar_url="https://example.com/avatar.jpg",
        provider="github",
    )

    assert user_info.id == "123"
    assert user_info.email == "test@example.com"
    assert user_info.name == "Test User"
    assert user_info.provider == "github"
