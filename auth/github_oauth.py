"""GitHub OAuth integration."""

from typing import Optional

import httpx

from core.config import get_settings

settings = get_settings()

# Singleton instance
_github_oauth_client: Optional["GitHubOAuthClient"] = None


def get_github_oauth_client() -> Optional["GitHubOAuthClient"]:
    """Get GitHub OAuth client instance.
    
    Returns:
        GitHubOAuthClient instance if configured, None otherwise
    """
    global _github_oauth_client
    
    # Check if GitHub OAuth is configured
    if not settings.github_client_id or not settings.github_client_secret:
        return None
    
    # Create singleton instance if not exists
    if _github_oauth_client is None:
        _github_oauth_client = GitHubOAuthClient()
    
    return _github_oauth_client


class GitHubOAuthClient:
    """GitHub OAuth client."""

    def __init__(self) -> None:
        """Initialize GitHub OAuth client."""
        self.client_id = settings.github_client_id
        self.client_secret = settings.github_client_secret
        self.redirect_uri = settings.github_redirect_uri
        self.base_url = "https://github.com"
        self.api_url = "https://api.github.com"

    def get_authorization_url(self, state: str) -> str:
        """Get GitHub authorization URL.
        
        Args:
            state: State parameter for CSRF protection
            
        Returns:
            Authorization URL with state parameter
        """
        return (
            f"{self.base_url}/login/oauth/authorize?"
            f"client_id={self.client_id}&"
            f"redirect_uri={self.redirect_uri}&"
            f"scope=user:email&"
            f"state={state}"
        )

    async def exchange_code_for_token(self, code: str) -> Optional[str]:
        """Exchange authorization code for access token."""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/login/oauth/access_token",
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "code": code,
                    "redirect_uri": self.redirect_uri,
                },
                headers={"Accept": "application/json"},
            )

            if response.status_code == 200:
                data = response.json()
                return data.get("access_token")

        return None

    async def get_user_info(self, access_token: str) -> Optional[dict]:
        """Get user information from GitHub."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.api_url}/user",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/vnd.github.v3+json",
                },
            )

            if response.status_code == 200:
                return response.json()

        return None

    async def get_user_email(self, access_token: str) -> Optional[str]:
        """Get user email from GitHub."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.api_url}/user/emails",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/vnd.github.v3+json",
                },
            )

            if response.status_code == 200:
                emails = response.json()
                # Get primary email
                for email in emails:
                    if email.get("primary"):
                        return email.get("email")
                # Fallback to first email
                if emails:
                    return emails[0].get("email")

        return None

    async def get_primary_email(self, access_token: str) -> Optional[str]:
        """Get primary user email from GitHub.
        
        Alias for get_user_email for consistency with auth_routes.py.
        
        Args:
            access_token: GitHub access token
            
        Returns:
            Primary email address or None
        """
        return await self.get_user_email(access_token)
