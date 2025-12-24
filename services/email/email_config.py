"""Email service configuration and setup."""

import logging
from pathlib import Path
from typing import Optional

import aiosmtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from jinja2 import Environment, FileSystemLoader
from pydantic import EmailStr

from core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Template directory
TEMPLATE_DIR = Path(__file__).parent / "templates"


class EmailConfig:
    """Email configuration.

    Manages SMTP configuration for sending emails.
    """

    smtp_host: str = settings.smtp_host or "smtp.gmail.com"
    smtp_port: int = settings.smtp_port or 587
    smtp_user: str = settings.smtp_user or ""
    smtp_password: str = settings.smtp_password or ""
    smtp_from_email: str = settings.smtp_from_email or "noreply@example.com"
    smtp_from_name: str = "AI Feature Generator"
    use_tls: bool = True

    @classmethod
    def get_config(cls):
        """Get email configuration.

        Returns:
            EmailConfig instance
        """
        return cls()


class EmailService:
    """Email service for sending emails.

    Handles sending verification, password reset, and welcome emails.
    """

    def __init__(self):
        """Initialize email service."""
        self.config = EmailConfig.get_config()
        self.env = Environment(loader=FileSystemLoader(TEMPLATE_DIR))

    async def _send_email(
        self,
        to_email: EmailStr,
        subject: str,
        html_content: str,
        text_content: Optional[str] = None,
    ) -> bool:
        """Send email via SMTP.

        Args:
            to_email: Recipient email address
            subject: Email subject
            html_content: HTML email content
            text_content: Plain text email content (optional)

        Returns:
            True if sent successfully, False otherwise
        """
        try:
            # Create message
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = f"{self.config.smtp_from_name} <{self.config.smtp_from_email}>"
            msg["To"] = to_email

            # Add text part
            if text_content:
                msg.attach(MIMEText(text_content, "plain"))

            # Add HTML part
            msg.attach(MIMEText(html_content, "html"))

            # Send email
            async with aiosmtplib.SMTP(
                hostname=self.config.smtp_host,
                port=self.config.smtp_port,
                use_tls=self.config.use_tls,
            ) as smtp:
                await smtp.login(self.config.smtp_user, self.config.smtp_password)
                await smtp.send_message(msg)

            logger.info(f"Email sent successfully to {to_email}", extra={"subject": subject})
            return True

        except Exception as e:
            logger.error(
                f"Failed to send email to {to_email}: {str(e)}",
                extra={"subject": subject, "error": str(e)},
            )
            return False

    def _render_template(self, template_name: str, context: dict) -> str:
        """Render email template.

        Args:
            template_name: Template filename
            context: Template context variables

        Returns:
            Rendered template content
        """
        try:
            template = self.env.get_template(template_name)
            return template.render(**context)
        except Exception as e:
            logger.error(f"Failed to render template {template_name}: {str(e)}")
            raise

    async def send_verification_email(
        self,
        email: EmailStr,
        token: str,
        verification_url: str,
    ) -> bool:
        """Send verification email.

        Args:
            email: User email address
            token: Verification token
            verification_url: URL for email verification

        Returns:
            True if sent successfully, False otherwise
        """
        try:
            context = {
                "verification_url": verification_url,
                "token": token,
                "expiration_hours": 24,
            }

            html_content = self._render_template("verify_email.html", context)
            text_content = (
                f"Please verify your email by clicking this link:\n{verification_url}\n\n"
                f"This link will expire in 24 hours."
            )

            return await self._send_email(
                to_email=email,
                subject="Verify Your Email Address",
                html_content=html_content,
                text_content=text_content,
            )

        except Exception as e:
            logger.error(f"Error sending verification email to {email}: {str(e)}")
            return False

    async def send_password_reset_email(
        self,
        email: EmailStr,
        token: str,
        reset_url: str,
    ) -> bool:
        """Send password reset email.

        Args:
            email: User email address
            token: Password reset token
            reset_url: URL for password reset

        Returns:
            True if sent successfully, False otherwise
        """
        try:
            context = {
                "reset_url": reset_url,
                "token": token,
                "expiration_hours": 1,
            }

            html_content = self._render_template("reset_password.html", context)
            text_content = (
                f"Click this link to reset your password:\n{reset_url}\n\n"
                f"This link will expire in 1 hour.\n\n"
                f"If you didn't request this, please ignore this email."
            )

            return await self._send_email(
                to_email=email,
                subject="Reset Your Password",
                html_content=html_content,
                text_content=text_content,
            )

        except Exception as e:
            logger.error(f"Error sending password reset email to {email}: {str(e)}")
            return False

    async def send_welcome_email(
        self,
        email: EmailStr,
        name: str,
    ) -> bool:
        """Send welcome email.

        Args:
            email: User email address
            name: User name

        Returns:
            True if sent successfully, False otherwise
        """
        try:
            context = {
                "name": name,
                "app_name": "AI Feature Generator",
            }

            html_content = self._render_template("welcome.html", context)
            text_content = (
                f"Welcome to AI Feature Generator, {name}!\n\n"
                f"Your account has been created successfully.\n\n"
                f"You can now start generating features."
            )

            return await self._send_email(
                to_email=email,
                subject="Welcome to AI Feature Generator",
                html_content=html_content,
                text_content=text_content,
            )

        except Exception as e:
            logger.error(f"Error sending welcome email to {email}: {str(e)}")
            return False
