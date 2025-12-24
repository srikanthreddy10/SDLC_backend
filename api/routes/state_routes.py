"""
State Machine & Event Recording API routes
Handles phase transitions, approvals, rejections, and event history
"""

from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session
from typing import Optional, List
from pydantic import BaseModel
from datetime import datetime
import logging

from core.database import get_db
from core.models import Feature, User, StateEvent
from auth.fastapi_users_config import current_active_user
from utils.state_machine import (
    StateEventRecorder,
    PhaseTransitionManager,
    IdempotencyManager,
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

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/features", tags=["state-machine"])


# Request/Response Models
class StateEventResponse(BaseModel):
    """State event response model"""
    event_id: str
    feature_id: str
    phase: int
    event_type: str
    timestamp: str
    user_id: Optional[str] = None
    payload: dict

    class Config:
        from_attributes = True


class EventHistoryResponse(BaseModel):
    """Event history response with pagination"""
    events: List[StateEventResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ApprovalRequest(BaseModel):
    """Phase approval request"""
    pass


class RejectionRequest(BaseModel):
    """Phase rejection request"""
    reason: str


class PhaseTransitionResponse(BaseModel):
    """Phase transition response"""
    feature_id: str
    from_phase: int
    to_phase: int
    status: str
    message: str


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


@router.get("/{feature_id}/history", response_model=EventHistoryResponse)
async def get_event_history(
    feature_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    phase: Optional[int] = Query(None, ge=1, le=7),
    event_type: Optional[str] = Query(None),
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get event history for a feature
    
    Args:
        feature_id: Feature ID
        page: Page number (1-indexed)
        page_size: Number of items per page
        phase: Optional phase filter
        event_type: Optional event type filter
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Paginated list of state events
        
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

        # Get events
        query = db.query(StateEvent).filter(
            StateEvent.feature_id == feature_id
        )

        if phase is not None:
            query = query.filter(StateEvent.phase == phase)

        if event_type is not None:
            query = query.filter(StateEvent.event_type == event_type)

        # Get total count
        total = query.count()

        # Apply pagination
        offset = (page - 1) * page_size
        events = query.order_by(StateEvent.timestamp.desc()).offset(offset).limit(page_size).all()

        # Calculate total pages
        total_pages = (total + page_size - 1) // page_size

        return EventHistoryResponse(
            events=[
                StateEventResponse(
                    event_id=e.event_id,
                    feature_id=e.feature_id,
                    phase=e.phase,
                    event_type=e.event_type,
                    timestamp=e.timestamp.isoformat(),
                    user_id=e.user_id,
                    payload=e.payload,
                )
                for e in events
            ],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    except (NotFoundError, ForbiddenError):
        raise
    except Exception as e:
        logger.error(f"Failed to get event history: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to retrieve event history",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.get("/{feature_id}/phases/{phase}/events", response_model=List[StateEventResponse])
async def get_phase_events(
    feature_id: str,
    phase: int,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get all events for a specific phase
    
    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        List of state events for the phase
        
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

        # Get events
        events = StateEventRecorder.get_feature_events(
            db=db,
            feature_id=feature_id,
            phase=phase,
        )

        return [
            StateEventResponse(
                event_id=e.event_id,
                feature_id=e.feature_id,
                phase=e.phase,
                event_type=e.event_type,
                timestamp=e.timestamp.isoformat(),
                user_id=e.user_id,
                payload=e.payload,
            )
            for e in events
        ]

    except (NotFoundError, ForbiddenError):
        raise
    except Exception as e:
        logger.error(f"Failed to get phase events: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to retrieve phase events",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.post("/{feature_id}/phases/{phase}/approve", response_model=PhaseTransitionResponse)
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
        Phase transition response
        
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

        return PhaseTransitionResponse(
            feature_id=feature.feature_id,
            from_phase=phase,
            to_phase=phase,
            status=feature.status,
            message=f"Phase {phase} ({PHASE_NAMES.get(phase, 'Unknown')}) approved successfully",
        )

    except (NotFoundError, ForbiddenError, ValidationError, ConflictError):
        raise
    except Exception as e:
        logger.error(f"Failed to approve phase: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to approve phase",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.post("/{feature_id}/phases/{phase}/reject", response_model=dict)
async def reject_phase(
    feature_id: str,
    phase: int,
    request: RejectionRequest = None,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Reject current phase and request changes
    
    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        request: Rejection request with reason
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Rejection response
        
    Raises:
        NotFoundError: If feature not found
        ForbiddenError: If user doesn't have access
        ValidationError: If phase cannot be rejected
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

        # Reject phase
        reason = request.reason if request else "No reason provided"
        PhaseTransitionManager.reject_phase(
            db=db,
            feature=feature,
            reason=reason,
            user_id=current_user.user_id,
        )

        # Refresh feature from DB
        db.refresh(feature)

        logger.info(f"Phase {phase} rejected for feature {feature_id}: {reason}")

        return {
            "feature_id": feature.feature_id,
            "phase": phase,
            "status": feature.status,
            "message": f"Phase {phase} ({PHASE_NAMES.get(phase, 'Unknown')}) rejected. Changes requested.",
            "reason": reason,
        }

    except (NotFoundError, ForbiddenError, ValidationError):
        raise
    except Exception as e:
        logger.error(f"Failed to reject phase: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to reject phase",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.post("/{feature_id}/phases/{phase}/transition", response_model=PhaseTransitionResponse)
async def transition_to_next_phase(
    feature_id: str,
    phase: int,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Transition feature to next phase (after approval)
    
    Args:
        feature_id: Feature ID
        phase: Current phase number (1-7)
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Phase transition response
        
    Raises:
        NotFoundError: If feature not found
        ForbiddenError: If user doesn't have access
        ValidationError: If transition is not allowed
        ConflictError: If transition is already in progress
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

        # Transition to next phase
        old_phase = feature.current_phase
        PhaseTransitionManager.transition_to_next_phase(
            db=db,
            feature=feature,
            user_id=current_user.user_id,
        )

        # Refresh feature from DB
        db.refresh(feature)

        logger.info(f"Feature {feature_id} transitioned from phase {old_phase} to {feature.current_phase}")

        return PhaseTransitionResponse(
            feature_id=feature.feature_id,
            from_phase=old_phase,
            to_phase=feature.current_phase,
            status=feature.status,
            message=f"Transitioned to Phase {feature.current_phase} ({PHASE_NAMES.get(feature.current_phase, 'Unknown')})",
        )

    except (NotFoundError, ForbiddenError, ValidationError, ConflictError):
        raise
    except Exception as e:
        logger.error(f"Failed to transition phase: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to transition phase",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )
