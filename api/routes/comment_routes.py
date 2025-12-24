"""
Comment Thread API routes
Handles comment creation and retrieval for phase artifacts
"""

from fastapi import APIRouter, Depends, status, Query, Path
from sqlalchemy.orm import Session
from typing import List
from pydantic import BaseModel
from datetime import datetime
import logging

from core.database import get_db
from core.models import Feature, User, Comment
from auth.fastapi_users_config import current_active_user
from errors.error_handler import (
    NotFoundError,
    ForbiddenError,
    ValidationError,
    InternalServerError,
    ErrorCode,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/features", tags=["comments"])


# Request/Response Models
class CommentCreateRequest(BaseModel):
    """Comment creation request"""
    content: str


class CommentResponse(BaseModel):
    """Comment response model"""
    comment_id: str
    feature_id: str
    phase: int
    user_id: str
    user_email: str
    content: str
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class CommentListResponse(BaseModel):
    """Comment list response with pagination"""
    comments: List[CommentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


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
        )


def _validate_comment_request(request: CommentCreateRequest) -> None:
    """
    Validate comment creation request
    
    Args:
        request: Comment creation request
        
    Raises:
        ValidationError: If validation fails
    """
    if not request.content or len(request.content.strip()) == 0:
        raise ValidationError(
            message="Comment content is required",
        )
    
    if len(request.content) > 5000:
        raise ValidationError(
            message="Comment content must be 5000 characters or less",
        )


@router.post("/{feature_id}/phases/{phase}/comments", response_model=CommentResponse, status_code=status.HTTP_201_CREATED)
async def create_comment(
    feature_id: str,
    phase: int = Path(..., ge=1, le=7),
    request: CommentCreateRequest = None,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Create a comment on a phase artifact
    
    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        request: Comment creation request
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Created comment
        
    Raises:
        NotFoundError: If feature not found
        ForbiddenError: If user doesn't have access
        ValidationError: If request validation fails
        InternalServerError: If comment creation fails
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
            )

        # Check access
        _check_feature_access(feature, current_user)

        # Validate request
        _validate_comment_request(request)

        # Create comment
        comment = Comment(
            feature_id=feature.feature_id,
            phase=phase,
            user_id=current_user.user_id,
            content=request.content,
        )

        db.add(comment)
        db.commit()

        logger.info(f"Comment created on feature {feature_id} phase {phase} by user {current_user.user_id}")

        return CommentResponse(
            comment_id=comment.comment_id,
            feature_id=comment.feature_id,
            phase=comment.phase,
            user_id=comment.user_id,
            user_email=current_user.email,
            content=comment.content,
            created_at=comment.created_at.isoformat(),
            updated_at=comment.updated_at.isoformat(),
        )

    except (NotFoundError, ForbiddenError, ValidationError):
        raise
    except Exception as e:
        logger.error(f"Failed to create comment: {e}", exc_info=True)
        db.rollback()
        raise InternalServerError(
            message="Failed to create comment",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.get("/{feature_id}/phases/{phase}/comments", response_model=CommentListResponse)
async def get_comments(
    feature_id: str,
    phase: int = Path(..., ge=1, le=7),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get comments for a phase artifact
    
    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        page: Page number (1-indexed)
        page_size: Number of items per page
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Paginated list of comments
        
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
            )

        # Check access
        _check_feature_access(feature, current_user)

        # Get comments
        query = db.query(Comment).filter(
            Comment.feature_id == feature_id,
            Comment.phase == phase,
        )

        # Get total count
        total = query.count()

        # Apply pagination
        offset = (page - 1) * page_size
        comments = query.order_by(Comment.created_at.asc()).offset(offset).limit(page_size).all()

        # Calculate total pages
        total_pages = (total + page_size - 1) // page_size

        return CommentListResponse(
            comments=[
                CommentResponse(
                    comment_id=c.comment_id,
                    feature_id=c.feature_id,
                    phase=c.phase,
                    user_id=c.user_id,
                    user_email=c.user.email,
                    content=c.content,
                    created_at=c.created_at.isoformat(),
                    updated_at=c.updated_at.isoformat(),
                )
                for c in comments
            ],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    except (NotFoundError, ForbiddenError):
        raise
    except Exception as e:
        logger.error(f"Failed to get comments: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to retrieve comments",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )
