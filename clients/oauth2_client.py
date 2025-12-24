"""OAuth2 client implementations for GitHub and Google authentication."""

import logging
from abc import ABC, abstractmethod
from typing import Optional

import httpx
from pydantic import BaseModel, EmailStr

from core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class OAuth2UserInfo(BaseModel):
    """OAuth2 user information."""

    id: str
    email: EmailStr
    name: str
    avatar_url: Optional[str] = None
    provider: str


class OAuth2Client(ABC):
    """Abstract base class for OAuth2 clients."""

    @abstractmethod
    async def get_authorization_url(self, state: str) -> str:
        """Get authorization URL.

        Args:
            state: State parameter for CSRF protection

        Returns:
            Authorization URL
        """
        pass

    @abstractmethod
    async def exchange_code_for_token(self, code: str) -> str:
        """Exchange authorization code for access token.

        Args:
            code: Authorization code

        Returns:
            Access token
        """
        pass

    @abstractmethod
    async def get_user_info(self, access_token: str) -> OAuth2UserInfo:
        """Get user information from OAuth2 provider.

        Args:
            access_token: Access token

        Returns:
            OAuth2UserInfo instance
        """
        pass


class GitHubOAuth2Client(OAuth2Client):
    """GitHub OAuth2 client.

    Implements OAuth2 authentication flow for GitHub.
    """

    AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
    TOKEN_URL = "https://github.com/login/oauth/access_token"
    USER_URL = "https://api.github.com/user"
    USER_EMAILS_URL = "https://api.github.com/user/emails"

    def __init__(
        self,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        redirect_uri: Optional[str] = None,
    ):
        """Initialize GitHub OAuth2 client.

        Args:
            client_id: GitHub OAuth2 client ID
            client_secret: GitHub OAuth2 client secret
            redirect_uri: Redirect URI after authorization
        """
        self.client_id = client_id or settings.github_client_id
        self.client_secret = client_secret or settings.github_client_secret
        self.redirect_uri = redirect_uri or settings.github_redirect_uri

        if not self.client_id or not self.client_secret:
            logger.warning("GitHub OAuth2 credentials not configured")

    async def get_authorization_url(self, state: str) -> str:
        """Get GitHub authorization URL.

        Args:
            state: State parameter for CSRF protection

        Returns:
            Authorization URL
        """
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": "user:email",
            "state": state,
        }
        query_string = "&".join(f"{k}={v}" for k, v in params.items())
        return f"{self.AUTHORIZE_URL}?{query_string}"

    async def exchange_code_for_token(self, code: str) -> str:
        """Exchange authorization code for access token.

        Args:
            code: Authorization code from GitHub

        Returns:
            Access token

        Raises:
            ValueError: If token exchange fails
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.TOKEN_URL,
                    data={
                        "client_id": self.client_id,
                        "client_secret": self.client_secret,
                        "code": code,
                        "redirect_uri": self.redirect_uri,
                    },
                    headers={"Accept": "application/json"},
                )

                if response.status_code != 200:
                    logger.error(
                        f"GitHub token exchange failed: {response.status_code}",
                        extra={"response": response.text},
                    )
                    raise ValueError("Failed to exchange code for token")

                data = response.json()
                if "error" in data:
                    logger.error(
                        f"GitHub token exchange error: {data.get('error_description')}",
                        extra={"error": data.get("error")},
                    )
                    raise ValueError(data.get("error_description", "Unknown error"))

                return data["access_token"]

        except Exception as e:
            logger.error(f"Error exchanging GitHub code for token: {str(e)}")
            raise

    async def get_user_info(self, access_token: str) -> OAuth2UserInfo:
        """Get user information from GitHub.

        Args:
            access_token: GitHub access token

        Returns:
            OAuth2UserInfo instance

        Raises:
            ValueError: If user info retrieval fails
        """
        try:
            async with httpx.AsyncClient() as client:
                # Get user profile
                user_response = await client.get(
                    self.USER_URL,
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Accept": "application/vnd.github.v3+json",
                    },
                )

                if user_response.status_code != 200:
                    logger.error(
                        f"GitHub user info retrieval failed: {user_response.status_code}",
                        extra={"response": user_response.text},
                    )
                    raise ValueError("Failed to get user info")

                user_data = user_response.json()

                # Get primary email if not in profile
                email = user_data.get("email")
                if not email:
                    emails_response = await client.get(
                        self.USER_EMAILS_URL,
                        headers={
                            "Authorization": f"Bearer {access_token}",
                            "Accept": "application/vnd.github.v3+json",
                        },
                    )

                    if emails_response.status_code == 200:
                        emails = emails_response.json()
                        primary_email = next(
                            (e for e in emails if e.get("primary")), None
                        )
                        email = primary_email.get("email") if primary_email else None

                if not email:
                    logger.error("No email found in GitHub profile")
                    raise ValueError("No email found in GitHub profile")

                return OAuth2UserInfo(
                    id=str(user_data["id"]),
                    email=email,
                    name=user_data.get("name") or user_data.get("login", "GitHub User"),
                    avatar_url=user_data.get("avatar_url"),
                    provider="github",
                )

        except Exception as e:
            logger.error(f"Error getting GitHub user info: {str(e)}")
            raise


class GoogleOAuth2Client(OAuth2Client):
    """Google OAuth2 client.

    Implements OAuth2 authentication flow for Google.
    """

    AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    USER_URL = "https://www.googleapis.com/oauth2/v2/userinfo"

    def __init__(
        self,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        redirect_uri: Optional[str] = None,
    ):
        """Initialize Google OAuth2 client.

        Args:
            client_id: Google OAuth2 client ID
            client_secret: Google OAuth2 client secret
            redirect_uri: Redirect URI after authorization
        """
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri

        if not self.client_id or not self.client_secret:
            logger.warning("Google OAuth2 credentials not configured")

    async def get_authorization_url(self, state: str) -> str:
        """Get Google authorization URL.

        Args:
            state: State parameter for CSRF protection

        Returns:
            Authorization URL
        """
        params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
        }
        query_string = "&".join(f"{k}={v}" for k, v in params.items())
        return f"{self.AUTHORIZE_URL}?{query_string}"

    async def exchange_code_for_token(self, code: str) -> str:
        """Exchange authorization code for access token.

        Args:
            code: Authorization code from Google

        Returns:
            Access token

        Raises:
            ValueError: If token exchange fails
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.TOKEN_URL,
                    data={
                        "client_id": self.client_id,
                        "client_secret": self.client_secret,
                        "code": code,
                        "grant_type": "authorization_code",
                        "redirect_uri": self.redirect_uri,
                    },
                )

                if response.status_code != 200:
                    logger.error(
                        f"Google token exchange failed: {response.status_code}",
                        extra={"response": response.text},
                    )
                    raise ValueError("Failed to exchange code for token")

                data = response.json()
                if "error" in data:
                    logger.error(
                        f"Google token exchange error: {data.get('error_description')}",
                        extra={"error": data.get("error")},
                    )
                    raise ValueError(data.get("error_description", "Unknown error"))

                return data["access_token"]

        except Exception as e:
            logger.error(f"Error exchanging Google code for token: {str(e)}")
            raise

    async def get_user_info(self, access_token: str) -> OAuth2UserInfo:
        """Get user information from Google.

        Args:
            access_token: Google access token

        Returns:
            OAuth2UserInfo instance

        Raises:
            ValueError: If user info retrieval fails
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    self.USER_URL,
                    headers={"Authorization": f"Bearer {access_token}"},
                )

                if response.status_code != 200:
                    logger.error(
                        f"Google user info retrieval failed: {response.status_code}",
                        extra={"response": response.text},
                    )
                    raise ValueError("Failed to get user info")

                user_data = response.json()

                return OAuth2UserInfo(
                    id=user_data["id"],
                    email=user_data["email"],
                    name=user_data.get("name", "Google User"),
                    avatar_url=user_data.get("picture"),
                    provider="google",
                )

        except Exception as e:
            logger.error(f"Error getting Google user info: {str(e)}")
            raise
