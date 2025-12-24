"""
Feature CRUD API routes for FastAPI backend
Handles feature creation, retrieval, deletion, and state management
"""

from fastapi import APIRouter, Depends, status, Query
from sqlalchemy.orm import Session
from typing import Optional, List
from pydantic import BaseModel
from datetime import datetime
import logging
import os

from core.database import get_db
from core.models import Feature, User, StateEvent
from auth.fastapi_users_config import current_active_user
from errors.error_handler import (
    NotFoundError,
    ForbiddenError,
    ValidationError,
    InternalServerError,
    ErrorCode,
)
from services.email.email_service import get_email_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/features", tags=["features"])


# Request/Response Models
class FeatureCreateRequest(BaseModel):
    """Feature creation request"""
    name: str
    description: str
    due_date: Optional[str] = None


class FeatureResponse(BaseModel):
    """Feature response model"""
    feature_id: str
    name: str
    description: str
    current_phase: int
    status: str
    owner_id: str
    created_at: str
    updated_at: str
    due_date: Optional[str] = None

    class Config:
        from_attributes = True


class FeatureListResponse(BaseModel):
    """Feature list response with pagination"""
    features: List[FeatureResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class FeatureDeleteResponse(BaseModel):
    """Feature deletion response"""
    feature_id: str
    message: str
    deleted_at: str


# Helper functions
def _check_feature_ownership(feature: Feature, user: User) -> None:
    """
    Check if user owns the feature or is admin
    
    Args:
        feature: Feature to check
        user: Current user
        
    Raises:
        ForbiddenError: If user doesn't own feature and is not admin
    """
    if feature.owner_id != user.user_id and "Admin" not in user.roles:
        raise ForbiddenError(
            message="You do not have permission to access this feature",
            error_code=ErrorCode.INSUFFICIENT_PERMISSIONS,
        )


def _validate_feature_request(request: FeatureCreateRequest) -> None:
    """
    Validate feature creation request
    
    Args:
        request: Feature creation request
        
    Raises:
        ValidationError: If validation fails
    """
    if not request.name or len(request.name.strip()) == 0:
        raise ValidationError(
            message="Feature name is required",
            error_code=ErrorCode.VALIDATION_ERROR,
        )
    
    if len(request.name) > 255:
        raise ValidationError(
            message="Feature name must be 255 characters or less",
            error_code=ErrorCode.VALIDATION_ERROR,
        )
    
    if not request.description or len(request.description.strip()) == 0:
        raise ValidationError(
            message="Feature description is required",
            error_code=ErrorCode.VALIDATION_ERROR,
        )
    
    if request.due_date:
        try:
            datetime.fromisoformat(request.due_date.replace('Z', '+00:00'))
        except (ValueError, AttributeError):
            raise ValidationError(
                message="Invalid due_date format. Use ISO 8601 format",
                error_code=ErrorCode.VALIDATION_ERROR,
            )


async def _send_feature_created_notification(
    feature: Feature,
    user: User,
) -> None:
    """
    Send email notification when feature is created
    
    Args:
        feature: Created feature
        user: Feature owner
    """
    try:
        email_service = get_email_service()
        
        # Get reviewer email (for now, send to owner)
        # In production, this would determine the appropriate reviewer based on phase
        reviewer_email = user.email
        
        # Construct frontend URL (default to localhost for development)
        frontend_url = os.getenv("FRONTEND_URL", "http://localhost:3000")
        
        await email_service.send_notification(
            to_address=reviewer_email,
            event_type="pr_created",
            variables={
                "feature_name": feature.name,
                "phase_name": "Phase 1",
                "reviewer_name": user.email.split("@")[0],
                "pr_link": f"{frontend_url}/features/{feature.feature_id}",
                "artifact_summary": feature.description[:200],
            },
            priority=1,
        )
        logger.info(f"Feature created notification queued for {reviewer_email}")
    except Exception as e:
        logger.error(f"Failed to send feature created notification: {e}")
        # Don't raise - notification failure shouldn't block feature creation


@router.post("", response_model=FeatureResponse, status_code=status.HTTP_201_CREATED)
async def create_feature(
    request: FeatureCreateRequest,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Create a new feature (triggers n8n webhook for Phase 1)
    
    Args:
        request: Feature creation request
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Created feature
        
    Raises:
        ValidationError: If request validation fails
        InternalServerError: If feature creation fails
    """
    try:
        # Validate request
        _validate_feature_request(request)
        
        # Create feature
        feature = Feature(
            name=request.name,
            description=request.description,
            owner_id=current_user.user_id,
            current_phase=1,
            status="initialized",
            due_date=datetime.fromisoformat(request.due_date.replace('Z', '+00:00')) if request.due_date else None,
        )
        
        db.add(feature)
        db.flush()  # Get the feature_id
        
        # Create initial state event
        state_event = StateEvent(
            feature_id=feature.feature_id,
            phase=1,
            event_type="llm_generated",
            user_id=current_user.user_id,
            payload={
                "action": "feature_created",
                "name": feature.name,
            },
        )
        
        db.add(state_event)
        db.commit()
        
        logger.info(f"Feature created: {feature.feature_id} by user {current_user.user_id}")
        
        # Send email notification asynchronously
        await _send_feature_created_notification(feature, current_user)
        
        # TODO: Trigger n8n webhook for Phase 1 generation
        
        return FeatureResponse(
            feature_id=feature.feature_id,
            name=feature.name,
            description=feature.description,
            current_phase=feature.current_phase,
            status=feature.status,
            owner_id=feature.owner_id,
            created_at=feature.created_at.isoformat(),
            updated_at=feature.updated_at.isoformat(),
            due_date=feature.due_date.isoformat() if feature.due_date else None,
        )
        
    except (ValidationError, ForbiddenError):
        raise
    except Exception as e:
        logger.error(f"Failed to create feature: {e}", exc_info=True)
        db.rollback()
        raise InternalServerError(
            message="Failed to create feature",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.get("", response_model=FeatureListResponse)
async def list_features(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    status: Optional[str] = Query(None),
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get features with pagination
    
    Args:
        page: Page number (1-indexed)
        page_size: Number of items per page
        status: Optional status filter
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Paginated list of features
    """
    try:
        # Build query
        query = db.query(Feature).filter(
            Feature.is_deleted == False,
            Feature.owner_id == current_user.user_id,
        )
        
        # Apply status filter if provided
        if status:
            query = query.filter(Feature.status == status)
        
        # Get total count
        total = query.count()
        
        # Apply pagination
        offset = (page - 1) * page_size
        features = query.order_by(Feature.created_at.desc()).offset(offset).limit(page_size).all()
        
        # Calculate total pages
        total_pages = (total + page_size - 1) // page_size
        
        return FeatureListResponse(
            features=[
                FeatureResponse(
                    feature_id=f.feature_id,
                    name=f.name,
                    description=f.description,
                    current_phase=f.current_phase,
                    status=f.status,
                    owner_id=f.owner_id,
                    created_at=f.created_at.isoformat(),
                    updated_at=f.updated_at.isoformat(),
                    due_date=f.due_date.isoformat() if f.due_date else None,
                )
                for f in features
            ],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )
        
    except Exception as e:
        logger.error(f"Failed to list features: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to retrieve features",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.get("/{feature_id}", response_model=FeatureResponse)
async def get_feature(
    feature_id: str,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get a specific feature by ID
    
    Args:
        feature_id: Feature ID
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Feature details
        
    Raises:
        NotFoundError: If feature not found
        ForbiddenError: If user doesn't have access
    """
    try:
        feature = db.query(Feature).filter(
            Feature.feature_id == feature_id,
            Feature.is_deleted == False,
        ).first()
        
        if not feature:
            raise NotFoundError(
                message="Feature not found",
                error_code=ErrorCode.FEATURE_NOT_FOUND,
            )
        
        # Check ownership
        _check_feature_ownership(feature, current_user)
        
        return FeatureResponse(
            feature_id=feature.feature_id,
            name=feature.name,
            description=feature.description,
            current_phase=feature.current_phase,
            status=feature.status,
            owner_id=feature.owner_id,
            created_at=feature.created_at.isoformat(),
            updated_at=feature.updated_at.isoformat(),
            due_date=feature.due_date.isoformat() if feature.due_date else None,
        )
        
    except (NotFoundError, ForbiddenError):
        raise
    except Exception as e:
        logger.error(f"Failed to get feature: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to retrieve feature",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.delete("/{feature_id}", response_model=FeatureDeleteResponse)
async def delete_feature(
    feature_id: str,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Soft-delete a feature (90-day retention)
    
    Args:
        feature_id: Feature ID
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Deletion confirmation
        
    Raises:
        NotFoundError: If feature not found
        ForbiddenError: If user doesn't have access
    """
    try:
        feature = db.query(Feature).filter(
            Feature.feature_id == feature_id,
            Feature.is_deleted == False,
        ).first()
        
        if not feature:
            raise NotFoundError(
                message="Feature not found",
                error_code=ErrorCode.FEATURE_NOT_FOUND,
            )
        
        # Check ownership
        _check_feature_ownership(feature, current_user)
        
        # Soft delete
        feature.is_deleted = True
        feature.deleted_at = datetime.utcnow()
        
        db.commit()
        
        logger.info(f"Feature soft-deleted: {feature_id} by user {current_user.user_id}")
        
        return FeatureDeleteResponse(
            feature_id=feature.feature_id,
            message="Feature deleted successfully",
            deleted_at=feature.deleted_at.isoformat(),
        )
        
    except (NotFoundError, ForbiddenError):
        raise
    except Exception as e:
        logger.error(f"Failed to delete feature: {e}", exc_info=True)
        db.rollback()
        raise InternalServerError(
            message="Failed to delete feature",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )
