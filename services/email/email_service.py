"""
Centralized email notification service
Supports multiple providers (SendGrid, AWS SES, SMTP)
Implements async delivery via Redis queue with retry logic
"""

import logging
import json
import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime
from abc import ABC, abstractmethod
from core.config import get_settings
from clients.redis_client import get_queue, RedisQueue
import time

logger = logging.getLogger(__name__)
settings = get_settings()

# Email event types
EMAIL_EVENT_TYPES = {
    "pr_created": "PR Created - Review Required",
    "phase_approved": "Phase Approved - Next Phase Starting",
    "phase_rejected": "Changes Requested - Regeneration Available",
    "phase_failed": "Phase Generation Failed - Manual Intervention Required",
    "phase_regenerated": "Artifact Regenerated - Review Required",
    "drift_alert": "Artifact Drift Detected - Review Recommended",
    "policy_violation": "Policy Violation Detected - Review Required",
    "merge_failed": "PR Merge Failed - Manual Intervention Required",
}


class EmailTemplate:
    """Email template with variable substitution"""

    def __init__(self, subject: str, body: str, html_body: Optional[str] = None):
        """
        Initialize email template

        Args:
            subject: Email subject line
            body: Plain text body
            html_body: Optional HTML body
        """
        self.subject = subject
        self.body = body
        self.html_body = html_body or self._text_to_html(body)

    def _text_to_html(self, text: str) -> str:
        """Convert plain text to basic HTML"""
        html = text.replace("\n", "<br>")
        return f"<html><body>{html}</body></html>"

    def render(self, variables: Dict[str, str]) -> tuple:
        """
        Render template with variables

        Args:
            variables: Dictionary of variable names and values

        Returns:
            Tuple of (subject, body, html_body)
        """
        subject = self.subject
        body = self.body
        html_body = self.html_body

        for key, value in variables.items():
            placeholder = f"{{{{{key}}}}}"
            subject = subject.replace(placeholder, str(value))
            body = body.replace(placeholder, str(value))
            html_body = html_body.replace(placeholder, str(value))

        return subject, body, html_body


class EmailTemplateManager:
    """Manages email templates for different event types"""

    def __init__(self):
        """Initialize template manager with default templates"""
        self.templates = self._create_default_templates()

    def _create_default_templates(self) -> Dict[str, EmailTemplate]:
        """Create default email templates for all event types"""
        return {
            "pr_created": EmailTemplate(
                subject="[{{feature_name}}] Phase {{phase_name}} - PR Ready for Review",
                body="""Hello {{reviewer_name}},

A new pull request has been created for review:

Feature: {{feature_name}}
Phase: {{phase_name}}
PR Link: {{pr_link}}

Description:
{{artifact_summary}}

Please review the artifact and either approve or request changes.

Review Instructions:
1. Click the PR link above to view the artifact
2. Provide feedback in the comment thread
3. Click "Approve" to advance to the next phase or "Request Change" to regenerate

Best regards,
AI Feature Generator System""",
            ),
            "phase_approved": EmailTemplate(
                subject="[{{feature_name}}] Phase {{phase_name}} Approved - Next Phase Starting",
                body="""Hello {{reviewer_name}},

Phase {{phase_name}} has been approved!

Feature: {{feature_name}}
Approved By: {{approved_by}}
Approval Time: {{approval_time}}

The next phase ({{next_phase_name}}) will now begin. You will receive a notification when it's ready for review.

Feature Link: {{feature_link}}

Best regards,
AI Feature Generator System""",
            ),
            "phase_rejected": EmailTemplate(
                subject="[{{feature_name}}] Phase {{phase_name}} - Changes Requested",
                body="""Hello {{reviewer_name}},

Changes have been requested for Phase {{phase_name}}:

Feature: {{feature_name}}
Feedback:
{{feedback}}

You can now regenerate the artifact with the feedback incorporated. Click the link below to view and regenerate:

Feature Link: {{feature_link}}

Best regards,
AI Feature Generator System""",
            ),
            "phase_failed": EmailTemplate(
                subject="[{{feature_name}}] Phase {{phase_name}} Generation Failed",
                body="""Hello {{reviewer_name}},

An error occurred while generating Phase {{phase_name}}:

Feature: {{feature_name}}
Error: {{error_message}}
Error ID: {{error_id}}

Please review the error and take manual action if needed.

Feature Link: {{feature_link}}

Best regards,
AI Feature Generator System""",
            ),
            "phase_regenerated": EmailTemplate(
                subject="[{{feature_name}}] Phase {{phase_name}} Regenerated - Review Required",
                body="""Hello {{reviewer_name}},

The artifact for Phase {{phase_name}} has been regenerated with your feedback:

Feature: {{feature_name}}
Regeneration Reason: {{regeneration_reason}}

Please review the updated artifact and provide feedback or approval.

Feature Link: {{feature_link}}

Best regards,
AI Feature Generator System""",
            ),
            "drift_alert": EmailTemplate(
                subject="[{{feature_name}}] Artifact Drift Detected - Phase {{phase_name}}",
                body="""Hello {{reviewer_name}},

An artifact drift has been detected:

Feature: {{feature_name}}
Phase: {{phase_name}}
Similarity Score: {{similarity_score}}

The generated artifact has low semantic similarity to historical patterns. This may indicate:
- Unusual feature requirements
- Potential quality issues
- Need for manual review

Feature Link: {{feature_link}}

Best regards,
AI Feature Generator System""",
            ),
            "policy_violation": EmailTemplate(
                subject="[{{feature_name}}] Policy Violation Detected - Phase {{phase_name}}",
                body="""Hello {{reviewer_name}},

A policy violation has been detected:

Feature: {{feature_name}}
Phase: {{phase_name}}
Policy: {{policy_name}}
Violation Type: {{violation_type}}
Severity: {{severity}}

Artifact Section:
{{artifact_section}}

Please review and address the violation before approval.

Feature Link: {{feature_link}}

Best regards,
AI Feature Generator System""",
            ),
            "merge_failed": EmailTemplate(
                subject="[{{feature_name}}] PR Merge Failed - Phase {{phase_name}}",
                body="""Hello {{reviewer_name}},

The PR merge failed for Phase {{phase_name}}:

Feature: {{feature_name}}
Error: {{error_message}}
Error ID: {{error_id}}

Please investigate and retry the merge manually if needed.

Feature Link: {{feature_link}}

Best regards,
AI Feature Generator System""",
            ),
        }

    def get_template(self, event_type: str) -> Optional[EmailTemplate]:
        """Get template for event type"""
        return self.templates.get(event_type)

    def add_template(self, event_type: str, template: EmailTemplate) -> None:
        """Add or update a template"""
        self.templates[event_type] = template


# Global template manager
template_manager = EmailTemplateManager()


class EmailProvider(ABC):
    """Abstract base class for email providers"""

    @abstractmethod
    async def send(
        self,
        to_address: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> bool:
        """
        Send email

        Args:
            to_address: Recipient email address
            subject: Email subject
            body: Plain text body
            html_body: Optional HTML body

        Returns:
            True if sent successfully, False otherwise
        """
        pass


class SendGridProvider(EmailProvider):
    """SendGrid email provider"""

    def __init__(self, api_key: str, from_address: str):
        """
        Initialize SendGrid provider

        Args:
            api_key: SendGrid API key
            from_address: From email address
        """
        self.api_key = api_key
        self.from_address = from_address
        try:
            from sendgrid import SendGridAPIClient
            from sendgrid.helpers.mail import Mail, Email, To, Content
            self.SendGridAPIClient = SendGridAPIClient
            self.Mail = Mail
            self.Email = Email
            self.To = To
            self.Content = Content
        except ImportError:
            logger.error("sendgrid package not installed")
            raise

    async def send(
        self,
        to_address: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> bool:
        """Send email via SendGrid"""
        try:
            message = self.Mail(
                from_email=self.from_address,
                to_emails=to_address,
                subject=subject,
                plain_text_content=body,
                html_content=html_body or body,
            )
            sg = self.SendGridAPIClient(self.api_key)
            response = sg.send(message)
            if response.status_code in [200, 201, 202]:
                logger.info(f"Email sent successfully to {to_address}")
                return True
            else:
                logger.error(f"SendGrid error: {response.status_code} - {response.body}")
                return False
        except Exception as e:
            logger.error(f"Failed to send email via SendGrid: {e}")
            return False


class AWSSESProvider(EmailProvider):
    """AWS SES email provider"""

    def __init__(
        self,
        access_key_id: str,
        secret_access_key: str,
        region: str,
        from_address: str,
    ):
        """
        Initialize AWS SES provider

        Args:
            access_key_id: AWS access key ID
            secret_access_key: AWS secret access key
            region: AWS region
            from_address: From email address
        """
        self.access_key_id = access_key_id
        self.secret_access_key = secret_access_key
        self.region = region
        self.from_address = from_address
        try:
            import boto3
            self.ses_client = boto3.client(
                "ses",
                region_name=region,
                aws_access_key_id=access_key_id,
                aws_secret_access_key=secret_access_key,
            )
        except ImportError:
            logger.error("boto3 package not installed")
            raise

    async def send(
        self,
        to_address: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> bool:
        """Send email via AWS SES"""
        try:
            self.ses_client.send_email(
                Source=self.from_address,
                Destination={"ToAddresses": [to_address]},
                Message={
                    "Subject": {"Data": subject},
                    "Body": {
                        "Text": {"Data": body},
                        "Html": {"Data": html_body or body},
                    },
                },
            )
            logger.info(f"Email sent successfully to {to_address} via AWS SES")
            return True
        except Exception as e:
            logger.error(f"Failed to send email via AWS SES: {e}")
            return False


class SMTPProvider(EmailProvider):
    """SMTP email provider"""

    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        from_address: str,
    ):
        """
        Initialize SMTP provider

        Args:
            host: SMTP host
            port: SMTP port
            username: SMTP username
            password: SMTP password
            from_address: From email address
        """
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.from_address = from_address

    async def send(
        self,
        to_address: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> bool:
        """Send email via SMTP"""
        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart

            message = MIMEMultipart("alternative")
            message["Subject"] = subject
            message["From"] = self.from_address
            message["To"] = to_address

            # Attach plain text
            message.attach(MIMEText(body, "plain"))

            # Attach HTML if provided
            if html_body:
                message.attach(MIMEText(html_body, "html"))

            # Send via SMTP
            with smtplib.SMTP(self.host, self.port) as server:
                server.starttls()
                server.login(self.username, self.password)
                server.send_message(message)

            logger.info(f"Email sent successfully to {to_address} via SMTP")
            return True
        except Exception as e:
            logger.error(f"Failed to send email via SMTP: {e}")
            return False


class EmailNotificationService:
    """
    Centralized email notification service
    Handles email sending with retry logic and async delivery via Redis queue
    """

    def __init__(self):
        """Initialize email service with configured provider"""
        self.provider = self._init_provider()
        self.queue: RedisQueue = get_queue("email")
        self.max_retries = 3
        self.retry_delays = [2, 4, 8]  # Exponential backoff: 2s, 4s, 8s

    def _init_provider(self) -> Optional[EmailProvider]:
        """Initialize email provider based on configuration"""
        try:
            if settings.email.provider == "sendgrid":
                if not settings.email.sendgrid_api_key:
                    logger.warning("SendGrid API key not configured")
                    return None
                return SendGridProvider(
                    api_key=settings.email.sendgrid_api_key,
                    from_address=settings.email.from_address,
                )
            elif settings.email.provider == "aws_ses":
                if not settings.email.aws_access_key_id or not settings.email.aws_secret_access_key:
                    logger.warning("AWS credentials not configured")
                    return None
                return AWSSESProvider(
                    access_key_id=settings.email.aws_access_key_id,
                    secret_access_key=settings.email.aws_secret_access_key,
                    region=settings.email.aws_region,
                    from_address=settings.email.from_address,
                )
            elif settings.email.provider == "smtp":
                if not settings.email.smtp_host or not settings.email.smtp_username:
                    logger.warning("SMTP configuration incomplete")
                    return None
                return SMTPProvider(
                    host=settings.email.smtp_host,
                    port=settings.email.smtp_port,
                    username=settings.email.smtp_username,
                    password=settings.email.smtp_password,
                    from_address=settings.email.from_address,
                )
            else:
                logger.error(f"Unknown email provider: {settings.email.provider}")
                return None
        except Exception as e:
            logger.error(f"Failed to initialize email provider: {e}")
            return None

    async def send_notification(
        self,
        to_address: str,
        event_type: str,
        variables: Dict[str, str],
        priority: int = 0,
    ) -> str:
        """
        Send email notification asynchronously via Redis queue

        Args:
            to_address: Recipient email address
            event_type: Type of event (pr_created, phase_approved, etc.)
            variables: Template variables for substitution
            priority: Queue priority (higher = more important)

        Returns:
            Task ID for tracking
        """
        try:
            template = template_manager.get_template(event_type)
            if not template:
                logger.error(f"Unknown event type: {event_type}")
                raise ValueError(f"Unknown event type: {event_type}")

            # Render template
            subject, body, html_body = template.render(variables)

            # Enqueue task
            task_data = {
                "to_address": to_address,
                "subject": subject,
                "body": body,
                "html_body": html_body,
                "event_type": event_type,
                "timestamp": datetime.utcnow().isoformat(),
            }

            task_id = self.queue.enqueue(task_data, priority=priority)
            logger.info(f"Email notification queued: {task_id} (event: {event_type}, to: {to_address})")
            return task_id
        except Exception as e:
            logger.error(f"Failed to queue email notification: {e}")
            raise

    async def send_immediate(
        self,
        to_address: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> bool:
        """
        Send email immediately without queueing

        Args:
            to_address: Recipient email address
            subject: Email subject
            body: Plain text body
            html_body: Optional HTML body

        Returns:
            True if sent successfully, False otherwise
        """
        if not self.provider:
            logger.error("Email provider not configured")
            return False

        try:
            result = await self.provider.send(to_address, subject, body, html_body)
            return result
        except Exception as e:
            logger.error(f"Failed to send immediate email: {e}")
            return False

    async def process_queue(self, max_tasks: Optional[int] = None) -> int:
        """
        Process email queue with retry logic

        Args:
            max_tasks: Maximum number of tasks to process (None = all)

        Returns:
            Number of tasks processed
        """
        if not self.provider:
            logger.error("Email provider not configured - cannot process queue")
            return 0

        processed = 0
        while max_tasks is None or processed < max_tasks:
            task = self.queue.dequeue()
            if not task:
                break

            task_id = task["id"]
            task_data = task["data"]

            # Retry logic
            success = False
            for attempt in range(self.max_retries):
                try:
                    result = await self.provider.send(
                        to_address=task_data["to_address"],
                        subject=task_data["subject"],
                        body=task_data["body"],
                        html_body=task_data.get("html_body"),
                    )

                    if result:
                        self.queue.mark_completed(task_id)
                        logger.info(f"Email sent successfully: {task_id}")
                        success = True
                        break
                    else:
                        # Provider returned False, retry
                        if attempt < self.max_retries - 1:
                            delay = self.retry_delays[attempt]
                            logger.warning(
                                f"Email send failed (attempt {attempt + 1}/{self.max_retries}), "
                                f"retrying in {delay}s: {task_id}"
                            )
                            await asyncio.sleep(delay)
                        else:
                            logger.error(f"Email send failed after {self.max_retries} attempts: {task_id}")
                except Exception as e:
                    if attempt < self.max_retries - 1:
                        delay = self.retry_delays[attempt]
                        logger.warning(
                            f"Email send error (attempt {attempt + 1}/{self.max_retries}), "
                            f"retrying in {delay}s: {e}"
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.error(f"Email send failed after {self.max_retries} attempts: {e}")

            if not success:
                self.queue.mark_failed(task_id, "Max retries exceeded")

            processed += 1

        return processed

    def get_queue_stats(self) -> Dict[str, int]:
        """Get email queue statistics"""
        return {
            "queued": self.queue.get_queue_size(),
            "processing": self.queue.get_processing_size(),
            "completed": self.queue.get_completed_size(),
        }


# Global email service instance
_email_service: Optional[EmailNotificationService] = None


def get_email_service() -> EmailNotificationService:
    """Get or create the global email service instance"""
    global _email_service
    if _email_service is None:
        _email_service = EmailNotificationService()
    return _email_service


def init_email_service() -> bool:
    """Initialize email service"""
    try:
        service = get_email_service()
        if service.provider:
            logger.info(f"Email service initialized with provider: {settings.email.provider}")
            return True
        else:
            logger.warning("Email service initialized but no provider configured")
            return False
    except Exception as e:
        logger.error(f"Failed to initialize email service: {e}")
        return False
