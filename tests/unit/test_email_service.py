"""Unit tests for email service."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from services.email.email_config import EmailService


@pytest.fixture
def email_service():
    """Create email service instance."""
    return EmailService()


@pytest.mark.asyncio
async def test_send_verification_email(email_service):
    """Test sending verification email."""
    with patch("services.email.email_config.aiosmtplib.SMTP") as mock_smtp:
        # Setup mock
        mock_smtp_instance = AsyncMock()
        mock_smtp.return_value.__aenter__.return_value = mock_smtp_instance

        # Send email
        result = await email_service.send_verification_email(
            email="test@example.com",
            token="test-token",
            verification_url="http://localhost:3000/verify?token=test-token",
        )

        # Verify
        assert result is True
        mock_smtp_instance.login.assert_called_once()
        mock_smtp_instance.send_message.assert_called_once()


@pytest.mark.asyncio
async def test_send_password_reset_email(email_service):
    """Test sending password reset email."""
    with patch("services.email.email_config.aiosmtplib.SMTP") as mock_smtp:
        # Setup mock
        mock_smtp_instance = AsyncMock()
        mock_smtp.return_value.__aenter__.return_value = mock_smtp_instance

        # Send email
        result = await email_service.send_password_reset_email(
            email="test@example.com",
            token="reset-token",
            reset_url="http://localhost:3000/reset?token=reset-token",
        )

        # Verify
        assert result is True
        mock_smtp_instance.login.assert_called_once()
        mock_smtp_instance.send_message.assert_called_once()


@pytest.mark.asyncio
async def test_send_welcome_email(email_service):
    """Test sending welcome email."""
    with patch("services.email.email_config.aiosmtplib.SMTP") as mock_smtp:
        # Setup mock
        mock_smtp_instance = AsyncMock()
        mock_smtp.return_value.__aenter__.return_value = mock_smtp_instance

        # Send email
        result = await email_service.send_welcome_email(
            email="test@example.com",
            name="Test User",
        )

        # Verify
        assert result is True
        mock_smtp_instance.login.assert_called_once()
        mock_smtp_instance.send_message.assert_called_once()


@pytest.mark.asyncio
async def test_send_email_smtp_error(email_service):
    """Test email sending with SMTP error."""
    with patch("services.email.email_config.aiosmtplib.SMTP") as mock_smtp:
        # Setup mock to raise error
        mock_smtp.return_value.__aenter__.side_effect = Exception("SMTP error")

        # Send email
        result = await email_service.send_verification_email(
            email="test@example.com",
            token="test-token",
            verification_url="http://localhost:3000/verify?token=test-token",
        )

        # Verify
        assert result is False


def test_render_template(email_service):
    """Test template rendering."""
    context = {
        "verification_url": "http://localhost:3000/verify",
        "token": "test-token",
        "expiration_hours": 24,
    }

    html = email_service._render_template("verify_email.html", context)

    assert "http://localhost:3000/verify" in html
    assert "24" in html
