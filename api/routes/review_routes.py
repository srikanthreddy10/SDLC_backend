"""
Review & Approval API routes
Handles phase artifact retrieval, approval, and change requests
"""

from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session
from typing import Optional
from pydantic import BaseModel
from datetime import datetime
import logging
import os

from core.database import get_db
from core.models import Feature, User, StateEvent, ArtifactVersion
from auth.fastapi_users_config import current_active_user
from utils.state_machine import (
    StateEventRecorder,
    PhaseTransitionManager,
    PHASE_NAMES,
)
from errors.error_handler import (
    NotFoundError,
    ForbiddenError,
    ValidationError,
    InternalServerError,
    ErrorCode,
    ConflictError,
)
from services.email.email_service import get_email_service
from utils.phase_locking import PhaseLockManager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/features", tags=["review"])


# Request/Response Models
class PhaseArtifactResponse(BaseModel):
    """Phase artifact response model"""
    feature_id: str
    phase: int
    phase_name: str
    artifact_content: str
    artifact_type: str
    version_number: int
    created_at: str
    status: str

    class Config:
        from_attributes = True


class ApprovalRequest(BaseModel):
    """Phase approval request"""
    pass


class ChangeRequestRequest(BaseModel):
    """Change request with feedback"""
    feedback: str


class ApprovalResponse(BaseModel):
    """Approval response"""
    feature_id: str
    phase: int
    phase_name: str
    status: str
    message: str
    next_phase: Optional[int] = None
    next_phase_name: Optional[str] = None


class ChangeRequestResponse(BaseModel):
    """Change request response"""
    feature_id: str
    phase: int
    phase_name: str
    status: str
    message: str
    feedback: str


class LockStatusResponse(BaseModel):
    """Lock status response"""
    feature_id: str
    phase: Optional[int] = None
    locked: bool
    lock_type: str  # "transition" or "approval"
    ttl_seconds: Optional[int] = None
    timestamp: str


# Helper functions
def _check_feature_access(feature: Feature, user: User) -> None:
    """
    Check if user has access to feature
    
    Args:
        feature: Feature to check
        user: Current user
        
    Raises:
        ForbiddenError: If user doesn't have access
    """
    if feature.owner_id != user.user_id and "Admin" not in user.roles:
        raise ForbiddenError(
            message="You do not have permission to access this feature",
            error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
        )


def _get_latest_artifact(
    db: Session,
    feature_id: str,
    phase: int,
) -> Optional[ArtifactVersion]:
    """
    Get the latest artifact version for a phase
    
    Args:
        db: Database session
        feature_id: Feature ID
        phase: Phase number
        
    Returns:
        Latest ArtifactVersion or None if not found
    """
    return db.query(ArtifactVersion).filter(
        ArtifactVersion.feature_id == feature_id,
        ArtifactVersion.phase == phase,
    ).order_by(ArtifactVersion.version_number.desc()).first()


async def _send_approval_notification(
    feature: Feature,
    phase: int,
    user: User,
    next_phase: Optional[int] = None,
) -> None:
    """
    Send email notification when phase is approved
    
    Args:
        feature: Feature being approved
        phase: Phase number
        user: User who approved
        next_phase: Next phase number (if applicable)
    """
    try:
        email_service = get_email_service()
        
        # Get feature owner email
        owner_email = feature.owner.email if feature.owner else user.email
        
        # Construct frontend URL
        frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000")
        
        next_phase_name = PHASE_NAMES.get(next_phase, "Unknown") if next_phase else "N/A"
        
        await email_service.send_notification(
            to_address=owner_email,
            event_type="phase_approved",
            variables={
                "feature_name": feature.name,
                "phase_name": PHASE_NAMES.get(phase, "Unknown"),
                "approved_by": user.email.split("@")[0],
                "approval_time": datetime.utcnow().isoformat(),
                "next_phase_name": next_phase_name,
                "feature_link": f"{frontend_url}/features/{feature.feature_id}",
            },
            priority=1,
        )
        logger.info(f"Approval notification queued for {owner_email}")
    except Exception as e:
        logger.error(f"Failed to send approval notification: {e}")


async def _trigger_n8n_phase_orchestration(
    feature: Feature,
    phase: int,
) -> None:
    """
    Trigger n8n workflow for next phase orchestration
    
    When a phase is approved, notify n8n to start the next phase's LLM generation.
    This implements the orchestration engine pattern where n8n coordinates the workflow.
    
    Args:
        feature: Feature being approved
        phase: Phase number that was approved
    """
    try:
        from n8n_client import get_n8n_client

        # Only trigger if not at final phase
        if phase >= 7:
            logger.info(f"Feature {feature.feature_id} at final phase - no next phase to trigger")
            return

        n8n_client = get_n8n_client()

        # Trigger n8n webhook for phase approval
        result = n8n_client.trigger_phase_approval_webhook(
            feature_id=feature.feature_id,
            phase=phase,
            approved_by=feature.owner_id,
            notes=f"Phase {phase} approved. Ready for next phase orchestration.",
        )

        logger.info(
            f"n8n phase approval webhook triggered for feature {feature.feature_id}, "
            f"phase {phase}: {result}"
        )

    except Exception as e:
        logger.error(
            f"Failed to trigger n8n phase orchestration: {e}",
            exc_info=True,
        )
        # Don't raise - log and continue. The phase is already approved.


async def _send_change_request_notification(
    feature: Feature,
    phase: int,
    user: User,
    feedback: str,
) -> None:
    """
    Send email notification when changes are requested
    
    Args:
        feature: Feature with requested changes
        phase: Phase number
        user: User who requested changes
        feedback: Feedback text
    """
    try:
        email_service = get_email_service()
        
        # Get feature owner email
        owner_email = feature.owner.email if feature.owner else user.email
        
        # Construct frontend URL
        frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000")
        
        await email_service.send_notification(
            to_address=owner_email,
            event_type="phase_rejected",
            variables={
                "feature_name": feature.name,
                "phase_name": PHASE_NAMES.get(phase, "Unknown"),
                "feedback": feedback[:500],  # Truncate for email
                "feature_link": f"{frontend_url}/features/{feature.feature_id}",
            },
            priority=1,
        )
        logger.info(f"Change request notification queued for {owner_email}")
    except Exception as e:
        logger.error(f"Failed to send change request notification: {e}")


@router.get("/{feature_id}/phases/{phase}", response_model=PhaseArtifactResponse)
async def get_phase_artifact(
    feature_id: str,
    phase: int,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get phase artifact for review
    
    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Phase artifact details
        
    Raises:
        NotFoundError: If feature or artifact not found
        ForbiddenError: If user doesn't have access
        ValidationError: If phase is invalid
    """
    try:
        # Get feature
        feature = db.query(Feature).filter(
            Feature.feature_id == feature_id,
            Feature.is_deleted == False,
        ).first()

        if not feature:
            raise NotFoundError(
                message="Feature not found",
                error_code=ErrorCode.FEATURE_NOT_FOUND,
            )

        # Check access
        _check_feature_access(feature, current_user)

        # Validate phase
        if phase < 1 or phase > 7:
            raise ValidationError(
                message="Invalid phase number",
                error_code=ErrorCode.VALIDATION_ERROR,
            )

        # Get latest artifact for phase
        artifact = _get_latest_artifact(db, feature_id, phase)

        if not artifact:
            raise NotFoundError(
                message=f"Artifact not found for phase {phase}",
                error_code=ErrorCode.FEATURE_NOT_FOUND,
            )

        return PhaseArtifactResponse(
            feature_id=feature.feature_id,
            phase=artifact.phase,
            phase_name=PHASE_NAMES.get(artifact.phase, "Unknown"),
            artifact_content=artifact.artifact_content,
            artifact_type=artifact.artifact_type,
            version_number=artifact.version_number,
            created_at=artifact.created_at.isoformat(),
            status=feature.status,
        )

    except (NotFoundError, ForbiddenError, ValidationError):
        raise
    except Exception as e:
        logger.error(f"Failed to get phase artifact: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to retrieve phase artifact",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.post("/{feature_id}/phases/{phase}/approve", response_model=ApprovalResponse)
async def approve_phase(
    feature_id: str,
    phase: int,
    request: ApprovalRequest = None,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Approve current phase and prepare for next phase
    
    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        request: Approval request (empty body)
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Approval response
        
    Raises:
        NotFoundError: If feature not found
        ForbiddenError: If user doesn't have access
        ValidationError: If phase cannot be approved
        ConflictError: If approval is already in progress
    """
    try:
        # Get feature
        feature = db.query(Feature).filter(
            Feature.feature_id == feature_id,
            Feature.is_deleted == False,
        ).first()

        if not feature:
            raise NotFoundError(
                message="Feature not found",
                error_code=ErrorCode.FEATURE_NOT_FOUND,
            )

        # Check access
        _check_feature_access(feature, current_user)

        # Validate phase matches
        if feature.current_phase != phase:
            raise ValidationError(
                message=f"Feature is at phase {feature.current_phase}, not phase {phase}",
                error_code=ErrorCode.VALIDATION_ERROR,
            )

        # Approve phase
        PhaseTransitionManager.approve_phase(
            db=db,
            feature=feature,
            user_id=current_user.user_id,
        )

        # Refresh feature from DB
        db.refresh(feature)

        logger.info(f"Phase {phase} approved for feature {feature_id}")

        # Determine next phase
        next_phase = phase + 1 if phase < 7 else None
        next_phase_name = PHASE_NAMES.get(next_phase) if next_phase else None

        # Send approval notification
        await _send_approval_notification(feature, phase, current_user, next_phase)

        # Trigger n8n orchestration for next phase (Requirement 1.2, 4.1)
        await _trigger_n8n_phase_orchestration(feature, phase)

        return ApprovalResponse(
            feature_id=feature.feature_id,
            phase=phase,
            phase_name=PHASE_NAMES.get(phase, "Unknown"),
            status=feature.status,
            message=f"Phase {phase} ({PHASE_NAMES.get(phase, 'Unknown')}) approved successfully",
            next_phase=next_phase,
            next_phase_name=next_phase_name,
        )

    except (NotFoundError, ForbiddenError, ValidationError, ConflictError):
        raise
    except Exception as e:
        logger.error(f"Failed to approve phase: {e}", exc_info=True)
        db.rollback()
        raise InternalServerError(
            message="Failed to approve phase",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.post("/{feature_id}/phases/{phase}/request-change", response_model=ChangeRequestResponse)
async def request_change(
    feature_id: str,
    phase: int,
    request: ChangeRequestRequest = None,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Request changes to current phase artifact
    
    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        request: Change request with feedback
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Change request response
        
    Raises:
        NotFoundError: If feature not found
        ForbiddenError: If user doesn't have access
        ValidationError: If phase cannot be changed or feedback is invalid
    """
    try:
        # Get feature
        feature = db.query(Feature).filter(
            Feature.feature_id == feature_id,
            Feature.is_deleted == False,
        ).first()

        if not feature:
            raise NotFoundError(
                message="Feature not found",
                error_code=ErrorCode.FEATURE_NOT_FOUND,
            )

        # Check access
        _check_feature_access(feature, current_user)

        # Validate phase matches
        if feature.current_phase != phase:
            raise ValidationError(
                message=f"Feature is at phase {feature.current_phase}, not phase {phase}",
                error_code=ErrorCode.VALIDATION_ERROR,
            )

        # Validate feedback
        feedback = request.feedback if request else ""
        if not feedback or len(feedback.strip()) == 0:
            raise ValidationError(
                message="Feedback is required",
                error_code=ErrorCode.VALIDATION_ERROR,
            )

        if len(feedback) > 5000:
            raise ValidationError(
                message="Feedback must be 5000 characters or less",
                error_code=ErrorCode.VALIDATION_ERROR,
            )

        # Record rejection event with feedback
        StateEventRecorder.record_event(
            db=db,
            feature_id=feature.feature_id,
            phase=feature.current_phase,
            event_type="rejected",
            user_id=current_user.user_id,
            payload={
                "phase": feature.current_phase,
                "phase_name": PHASE_NAMES.get(feature.current_phase, "Unknown"),
                "feedback": feedback,
                "requested_at": datetime.utcnow().isoformat(),
            },
        )

        db.commit()

        logger.info(
            f"Changes requested for phase {phase} of feature {feature_id}: {feedback[:100]}..."
        )

        # Send change request notification
        await _send_change_request_notification(feature, phase, current_user, feedback)

        return ChangeRequestResponse(
            feature_id=feature.feature_id,
            phase=phase,
            phase_name=PHASE_NAMES.get(phase, "Unknown"),
            status=feature.status,
            message=f"Changes requested for Phase {phase}. Artifact can be regenerated with feedback.",
            feedback=feedback,
        )

    except (NotFoundError, ForbiddenError, ValidationError):
        raise
    except Exception as e:
        logger.error(f"Failed to request changes: {e}", exc_info=True)
        db.rollback()
        raise InternalServerError(
            message="Failed to request changes",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.get("/{feature_id}/lock-status", response_model=LockStatusResponse)
async def get_lock_status(
    feature_id: str,
    phase: Optional[int] = Query(None),
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Check if a phase transition or approval lock is currently held
    
    Useful for UI to show "Processing..." indicators and disable buttons
    during phase transitions or approvals.
    
    Args:
        feature_id: Feature ID
        phase: Phase number (optional, for approval lock check)
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Lock status information
        
    Raises:
        NotFoundError: If feature not found
        ForbiddenError: If user doesn't have access
    """
    try:
        # Get feature
        feature = db.query(Feature).filter(
            Feature.feature_id == feature_id,
            Feature.is_deleted == False,
        ).first()

        if not feature:
            raise NotFoundError(
                message="Feature not found",
                error_code=ErrorCode.FEATURE_NOT_FOUND,
            )

        # Check access
        _check_feature_access(feature, current_user)

        # Check lock status
        if phase is not None:
            # Check approval lock
            lock_status = PhaseLockManager.check_lock_status(feature_id, phase)
            lock_type = "approval"
        else:
            # Check transition lock
            lock_status = PhaseLockManager.check_lock_status(feature_id)
            lock_type = "transition"

        return LockStatusResponse(
            feature_id=feature_id,
            phase=phase,
            locked=lock_status.get("locked", False),
            lock_type=lock_type,
            ttl_seconds=lock_status.get("ttl_seconds"),
            timestamp=lock_status.get("timestamp", datetime.utcnow().isoformat()),
        )

    except (NotFoundError, ForbiddenError):
        raise
    except Exception as e:
        logger.error(f"Failed to get lock status: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to get lock status",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )
