"""
Prompt Regression Management Service.

This module manages:
- Tracking prompt regressions
- Preventing deployment of regressed prompts
- Logging regression events in state machine
- Managing regression resolution
"""

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from core.models import PromptRegression, PromptVersion, StateEvent, Feature
from errors.error_handler import (
    ValidationError,
    InternalServerError,
    ErrorCode,
    NotFoundError,
)
from services.email.email_service import EmailNotificationService

logger = logging.getLogger(__name__)

# Default regression threshold
DEFAULT_REGRESSION_THRESHOLD = 0.85


class PromptRegressionData(BaseModel):
    """Data for a prompt regression"""

    phase: int = Field(..., ge=1, le=7, description="Phase number")
    prompt_version: int = Field(..., ge=1, description="Prompt version")
    previous_quality_score: float = Field(..., ge=0.0, le=1.0, description="Previous quality score")
    current_quality_score: float = Field(..., ge=0.0, le=1.0, description="Current quality score")
    regression_threshold: float = Field(
        default=DEFAULT_REGRESSION_THRESHOLD, ge=0.0, le=1.0, description="Regression threshold"
    )


class PromptRegressionInfo(BaseModel):
    """Information about a prompt regression"""

    regression_id: str = Field(..., description="Regression ID")
    phase: int = Field(..., ge=1, le=7, description="Phase number")
    prompt_version: int = Field(..., ge=1, description="Prompt version")
    previous_quality_score: float = Field(..., ge=0.0, le=1.0, description="Previous quality score")
    current_quality_score: float = Field(..., ge=0.0, le=1.0, description="Current quality score")
    regression_threshold: float = Field(..., ge=0.0, le=1.0, description="Regression threshold")
    is_deployed: bool = Field(..., description="Whether version was deployed")
    alert_sent: bool = Field(..., description="Whether alert was sent")
    created_at: datetime = Field(..., description="Creation timestamp")
    resolved_at: Optional[datetime] = Field(None, description="Resolution timestamp")
    resolution_notes: Optional[str] = Field(None, description="Resolution notes")


class PromptRegressionService:
    """
    Service for managing prompt regressions.

    Handles:
    - Recording regressions
    - Preventing deployment of regressed prompts
    - Logging regression events
    - Managing regression resolution
    """

    def __init__(self, db: Session, email_service: Optional[EmailNotificationService] = None):
        """
        Initialize prompt regression service.

        Args:
            db: SQLAlchemy database session
            email_service: Email service for sending notifications
        """
        self.db = db
        self.email_service = email_service

    def record_regression(
        self,
        phase: int,
        prompt_version: int,
        previous_quality_score: float,
        current_quality_score: float,
        regression_threshold: float = DEFAULT_REGRESSION_THRESHOLD,
    ) -> PromptRegressionInfo:
        """
        Record a prompt regression.

        Args:
            phase: Phase number (1-7)
            prompt_version: Prompt version that regressed
            previous_quality_score: Previous quality score
            current_quality_score: Current quality score
            regression_threshold: Threshold used for detection

        Returns:
            PromptRegressionInfo with regression details

        Raises:
            ValidationError: If parameters are invalid
        """
        if not 1 <= phase <= 7:
            raise ValidationError(
                message="Invalid phase number",
                details={"phase": phase, "valid_range": "1-7"},
            )

        if not 0.0 <= previous_quality_score <= 1.0:
            raise ValidationError(
                message="Invalid previous quality score",
                details={"score": previous_quality_score, "valid_range": "0.0-1.0"},
            )

        if not 0.0 <= current_quality_score <= 1.0:
            raise ValidationError(
                message="Invalid current quality score",
                details={"score": current_quality_score, "valid_range": "0.0-1.0"},
            )

        # Check if regression already exists for this version
        existing = self.db.query(PromptRegression).filter(
            PromptRegression.phase == phase,
            PromptRegression.prompt_version == prompt_version,
            PromptRegression.resolved_at.is_(None),
        ).first()

        if existing:
            logger.warning(
                f"Regression already exists for phase {phase} version {prompt_version}",
                extra={"phase": phase, "version": prompt_version},
            )
            return self._to_regression_info(existing)

        # Create regression record
        regression = PromptRegression(
            phase=phase,
            prompt_version=prompt_version,
            previous_quality_score=previous_quality_score,
            current_quality_score=current_quality_score,
            regression_threshold=regression_threshold,
            is_deployed=False,
            alert_sent=False,
        )

        self.db.add(regression)
        self.db.commit()

        logger.info(
            f"Recorded prompt regression for phase {phase}",
            extra={
                "phase": phase,
                "version": prompt_version,
                "previous_score": previous_quality_score,
                "current_score": current_quality_score,
                "regression_id": regression.regression_id,
            },
        )

        return self._to_regression_info(regression)

    def can_deploy_prompt_version(self, phase: int, prompt_version: int) -> bool:
        """
        Check if a prompt version can be deployed.

        Args:
            phase: Phase number (1-7)
            prompt_version: Prompt version to check

        Returns:
            True if version can be deployed, False if regression exists

        Raises:
            ValidationError: If parameters are invalid
        """
        if not 1 <= phase <= 7:
            raise ValidationError(
                message="Invalid phase number",
                details={"phase": phase, "valid_range": "1-7"},
            )

        # Check for unresolved regressions
        regression = self.db.query(PromptRegression).filter(
            PromptRegression.phase == phase,
            PromptRegression.prompt_version == prompt_version,
            PromptRegression.resolved_at.is_(None),
        ).first()

        if regression:
            logger.warning(
                f"Cannot deploy prompt version with unresolved regression",
                extra={
                    "phase": phase,
                    "version": prompt_version,
                    "regression_id": regression.regression_id,
                },
            )
            return False

        return True

    def mark_deployed(self, regression_id: str) -> PromptRegressionInfo:
        """
        Mark a regression as deployed (if allowed).

        Args:
            regression_id: Regression ID

        Returns:
            Updated PromptRegressionInfo

        Raises:
            NotFoundError: If regression not found
            ValidationError: If regression is unresolved
        """
        regression = self.db.query(PromptRegression).filter(
            PromptRegression.regression_id == regression_id
        ).first()

        if not regression:
            raise NotFoundError(
                message="Regression not found",
                error_code=ErrorCode.NOT_FOUND,
            )

        if regression.resolved_at is None:
            raise ValidationError(
                message="Cannot deploy unresolved regression",
                details={"regression_id": regression_id},
            )

        regression.is_deployed = True
        self.db.commit()

        logger.info(
            f"Marked regression as deployed",
            extra={
                "regression_id": regression_id,
                "phase": regression.phase,
                "version": regression.prompt_version,
            },
        )

        return self._to_regression_info(regression)

    def resolve_regression(
        self, regression_id: str, resolution_notes: str
    ) -> PromptRegressionInfo:
        """
        Resolve a prompt regression.

        Args:
            regression_id: Regression ID
            resolution_notes: Notes on how regression was resolved

        Returns:
            Updated PromptRegressionInfo

        Raises:
            NotFoundError: If regression not found
        """
        regression = self.db.query(PromptRegression).filter(
            PromptRegression.regression_id == regression_id
        ).first()

        if not regression:
            raise NotFoundError(
                message="Regression not found",
                error_code=ErrorCode.NOT_FOUND,
            )

        regression.resolved_at = datetime.utcnow()
        regression.resolution_notes = resolution_notes
        self.db.commit()

        logger.info(
            f"Resolved prompt regression",
            extra={
                "regression_id": regression_id,
                "phase": regression.phase,
                "version": regression.prompt_version,
            },
        )

        return self._to_regression_info(regression)

    def log_regression_event(
        self,
        feature_id: str,
        phase: int,
        regression_id: str,
        user_id: Optional[str] = None,
    ) -> None:
        """
        Log a regression event in the state machine.

        Args:
            feature_id: Feature ID
            phase: Phase number (1-7)
            regression_id: Regression ID
            user_id: User ID (optional)

        Raises:
            ValidationError: If parameters are invalid
            NotFoundError: If feature not found
        """
        if not 1 <= phase <= 7:
            raise ValidationError(
                message="Invalid phase number",
                details={"phase": phase, "valid_range": "1-7"},
            )

        # Verify feature exists
        feature = self.db.query(Feature).filter(Feature.feature_id == feature_id).first()
        if not feature:
            raise NotFoundError(
                message="Feature not found",
                error_code=ErrorCode.NOT_FOUND,
            )

        # Get regression details
        regression = self.db.query(PromptRegression).filter(
            PromptRegression.regression_id == regression_id
        ).first()

        if not regression:
            raise NotFoundError(
                message="Regression not found",
                error_code=ErrorCode.NOT_FOUND,
            )

        # Create state event
        event = StateEvent(
            feature_id=feature_id,
            phase=phase,
            event_type="prompt_regression_detected",
            user_id=user_id,
            payload={
                "regression_id": regression_id,
                "prompt_version": regression.prompt_version,
                "previous_quality_score": regression.previous_quality_score,
                "current_quality_score": regression.current_quality_score,
                "regression_threshold": regression.regression_threshold,
            },
        )

        self.db.add(event)
        self.db.commit()

        logger.info(
            f"Logged regression event in state machine",
            extra={
                "feature_id": feature_id,
                "phase": phase,
                "regression_id": regression_id,
                "event_id": event.event_id,
            },
        )

    def send_regression_alert(
        self,
        regression_id: str,
        recipient_emails: Optional[List[str]] = None,
    ) -> None:
        """
        Send email alert for a regression.

        Args:
            regression_id: Regression ID
            recipient_emails: List of email addresses to send to (None = admin users)

        Raises:
            NotFoundError: If regression not found
        """
        if not self.email_service:
            logger.warning("Email service not configured, skipping regression alert")
            return

        regression = self.db.query(PromptRegression).filter(
            PromptRegression.regression_id == regression_id
        ).first()

        if not regression:
            raise NotFoundError(
                message="Regression not found",
                error_code=ErrorCode.NOT_FOUND,
            )

        try:
            # Determine recipients
            if recipient_emails is None:
                # Get admin users
                from models import User

                admin_users = self.db.query(User).filter(
                    User.is_active == True,
                ).all()
                recipient_emails = [user.email for user in admin_users if "admin" in user.roles]

            if not recipient_emails:
                logger.warning("No admin users found for regression alert")
                return

            # Build email content
            subject = f"Prompt Regression Alert - Phase {regression.phase}"
            body = f"""
Prompt Regression Detected

Phase: {regression.phase}
Prompt Version: {regression.prompt_version}
Regression ID: {regression.regression_id}

Quality Scores:
- Previous: {regression.previous_quality_score:.2%}
- Current: {regression.current_quality_score:.2%}
- Threshold: {regression.regression_threshold:.2%}

Status:
- Deployed: {'Yes' if regression.is_deployed else 'No'}
- Alert Sent: {'Yes' if regression.alert_sent else 'No'}

Action Required:
1. Review the regression details
2. Investigate the prompt changes
3. Consider rolling back to a previous version
4. Or adjust the prompt to improve quality

Once resolved, mark the regression as resolved in the system.
"""

            # Send email to each recipient
            for email in recipient_emails:
                self.email_service.send_email(
                    to_email=email,
                    subject=subject,
                    body=body,
                )

            # Mark alert as sent
            regression.alert_sent = True
            self.db.commit()

            logger.info(
                f"Sent regression alert",
                extra={
                    "regression_id": regression_id,
                    "phase": regression.phase,
                    "recipients": len(recipient_emails),
                },
            )

        except Exception as e:
            logger.error(f"Failed to send regression alert: {e}", exc_info=True)

    def get_regression(self, regression_id: str) -> PromptRegressionInfo:
        """
        Get regression details.

        Args:
            regression_id: Regression ID

        Returns:
            PromptRegressionInfo

        Raises:
            NotFoundError: If regression not found
        """
        regression = self.db.query(PromptRegression).filter(
            PromptRegression.regression_id == regression_id
        ).first()

        if not regression:
            raise NotFoundError(
                message="Regression not found",
                error_code=ErrorCode.NOT_FOUND,
            )

        return self._to_regression_info(regression)

    def get_regressions_by_phase(
        self, phase: int, unresolved_only: bool = False
    ) -> List[PromptRegressionInfo]:
        """
        Get regressions for a phase.

        Args:
            phase: Phase number (1-7)
            unresolved_only: If True, only return unresolved regressions

        Returns:
            List of PromptRegressionInfo

        Raises:
            ValidationError: If phase is invalid
        """
        if not 1 <= phase <= 7:
            raise ValidationError(
                message="Invalid phase number",
                details={"phase": phase, "valid_range": "1-7"},
            )

        query = self.db.query(PromptRegression).filter(PromptRegression.phase == phase)

        if unresolved_only:
            query = query.filter(PromptRegression.resolved_at.is_(None))

        regressions = query.order_by(PromptRegression.created_at.desc()).all()

        return [self._to_regression_info(r) for r in regressions]

    def get_all_unresolved_regressions(self) -> List[PromptRegressionInfo]:
        """
        Get all unresolved regressions.

        Returns:
            List of PromptRegressionInfo
        """
        regressions = (
            self.db.query(PromptRegression)
            .filter(PromptRegression.resolved_at.is_(None))
            .order_by(PromptRegression.created_at.desc())
            .all()
        )

        return [self._to_regression_info(r) for r in regressions]

    def _to_regression_info(self, regression: PromptRegression) -> PromptRegressionInfo:
        """
        Convert PromptRegression model to PromptRegressionInfo.

        Args:
            regression: PromptRegression model

        Returns:
            PromptRegressionInfo
        """
        return PromptRegressionInfo(
            regression_id=regression.regression_id,
            phase=regression.phase,
            prompt_version=regression.prompt_version,
            previous_quality_score=regression.previous_quality_score,
            current_quality_score=regression.current_quality_score,
            regression_threshold=regression.regression_threshold,
            is_deployed=regression.is_deployed,
            alert_sent=regression.alert_sent,
            created_at=regression.created_at,
            resolved_at=regression.resolved_at,
            resolution_notes=regression.resolution_notes,
        )
