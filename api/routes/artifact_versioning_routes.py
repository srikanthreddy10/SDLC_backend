"""
Artifact Versioning API routes
Handles artifact version retrieval, comparison, and rollback
Implements Requirements 14.1-14.5: Artifact Versioning & Rollback
"""

from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel, Field
import logging

from core.database import get_db
from core.models import Feature, User
from auth.fastapi_users_config import current_active_user
from services.artifacts.artifact_versioning_service import (
    get_artifact_versioning_service,
    ArtifactVersioningError,
)
from services.artifacts.artifact_diff_service import (
    get_artifact_diff_service,
    ArtifactDiffError,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/features",
    tags=["artifact-versioning"],
)


# Request/Response Models
class ArtifactVersionResponse(BaseModel):
    """Artifact version response model"""

    version_id: str
    feature_id: str
    phase: int
    artifact_type: str
    version_number: int
    created_at: str
    regeneration_reason: Optional[str] = None
    content_length: int

    class Config:
        from_attributes = True


class ArtifactVersionDetailResponse(ArtifactVersionResponse):
    """Detailed artifact version response with content"""

    artifact_content: str


class VersionComparisonResponse(BaseModel):
    """Version comparison response model"""

    version1: int
    version2: int
    diff: str
    additions: int
    deletions: int
    total_changes: int


class DiffLineItem(BaseModel):
    """Single line in side-by-side diff"""

    line_number: int
    content: str
    type: str  # 'equal', 'delete', 'insert', 'replace'


class SideBySideDiffResponse(BaseModel):
    """Side-by-side diff response model"""

    version1: int
    version2: int
    artifact_type: str
    left: List[DiffLineItem]
    right: List[DiffLineItem]
    similarity: float


class DiffLineDetail(BaseModel):
    """Single line in line-by-line diff"""

    type: str  # 'hunk_header', 'deletion', 'addition', 'context'
    content: str


class LineByLineDiffResponse(BaseModel):
    """Line-by-line diff response model"""

    version1: int
    version2: int
    artifact_type: str
    diff_lines: List[DiffLineDetail]
    total_lines: int


class SummaryDiffResponse(BaseModel):
    """Summary diff response model"""

    version1: int
    version2: int
    artifact_type: str
    additions: int
    deletions: int
    modifications: int
    total_changes: int
    similarity: float
    key_changes: List[str]


class RollbackRequest(BaseModel):
    """Rollback request model"""

    target_version_number: int = Field(
        ...,
        description="Version number to rollback to",
        ge=1,
    )
    rollback_reason: str = Field(
        ...,
        description="Reason for rollback",
        min_length=1,
        max_length=500,
    )


class RollbackResponse(BaseModel):
    """Rollback response model"""

    success: bool
    message: str
    new_version_number: int
    rollback_reason: str


class VersionHistoryResponse(BaseModel):
    """Version history response model"""

    version_number: int
    artifact_type: str
    created_at: str
    regeneration_reason: Optional[str] = None
    content_length: int


# Helper functions
def get_feature_or_404(
    db: Session,
    feature_id: str,
) -> Feature:
    """Get feature or raise 404"""
    feature = db.query(Feature).filter(Feature.feature_id == feature_id).first()
    if not feature:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature {feature_id} not found",
        )
    return feature


def validate_phase(phase: int) -> None:
    """Validate phase number"""
    if phase < 1 or phase > 7:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Phase must be between 1 and 7",
        )


# API Endpoints
@router.get(
    "/{feature_id}/phases/{phase}/versions",
    response_model=List[VersionHistoryResponse],
    status_code=status.HTTP_200_OK,
)
async def get_artifact_versions(
    feature_id: str,
    phase: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> List[VersionHistoryResponse]:
    """
    Get all artifact versions for a phase
    Implements Requirement 14.2: Display all artifact versions with timestamp

    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        db: Database session
        current_user: Current authenticated user

    Returns:
        List of artifact versions with metadata

    Raises:
        HTTPException: If feature not found or phase invalid
    """
    try:
        validate_phase(phase)
        _ = get_feature_or_404(db, feature_id)

        service = get_artifact_versioning_service()
        versions = service.get_all_artifact_versions(
            db=db,
            feature_id=feature_id,
            phase=phase,
        )

        return [
            VersionHistoryResponse(
                version_number=v.version_number,
                artifact_type=v.artifact_type,
                created_at=v.created_at.isoformat(),
                regeneration_reason=v.regeneration_reason,
                content_length=len(v.artifact_content),
            )
            for v in versions
        ]

    except HTTPException:
        raise
    except ArtifactVersioningError as e:
        logger.error(f"Error retrieving artifact versions: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve artifact versions",
        )


@router.get(
    "/{feature_id}/phases/{phase}/versions/{version_number}",
    response_model=ArtifactVersionDetailResponse,
    status_code=status.HTTP_200_OK,
)
async def get_artifact_version(
    feature_id: str,
    phase: int,
    version_number: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> ArtifactVersionDetailResponse:
    """
    Get a specific artifact version
    Implements Requirement 14.3: Display artifact content in read-only modal

    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        version_number: Version number to retrieve
        db: Database session
        current_user: Current authenticated user

    Returns:
        Artifact version with content

    Raises:
        HTTPException: If version not found
    """
    try:
        validate_phase(phase)
        _ = get_feature_or_404(db, feature_id)

        service = get_artifact_versioning_service()
        version = service.get_artifact_version(
            db=db,
            feature_id=feature_id,
            phase=phase,
            version_number=version_number,
        )

        if not version:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Version {version_number} not found for phase {phase}",
            )

        return ArtifactVersionDetailResponse(
            version_id=version.version_id,
            feature_id=version.feature_id,
            phase=version.phase,
            artifact_type=version.artifact_type,
            version_number=version.version_number,
            created_at=version.created_at.isoformat(),
            regeneration_reason=version.regeneration_reason,
            artifact_content=version.artifact_content,
            content_length=len(version.artifact_content),
        )

    except HTTPException:
        raise
    except ArtifactVersioningError as e:
        logger.error(f"Error retrieving artifact version: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve artifact version",
        )


@router.get(
    "/{feature_id}/phases/{phase}/versions/{version1}/compare/{version2}",
    response_model=VersionComparisonResponse,
    status_code=status.HTTP_200_OK,
)
async def compare_artifact_versions(
    feature_id: str,
    phase: int,
    version1: int,
    version2: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> VersionComparisonResponse:
    """
    Compare two artifact versions
    Implements Requirement 14.1: Implement artifact version comparison

    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        version1: First version number
        version2: Second version number
        db: Database session
        current_user: Current authenticated user

    Returns:
        Comparison with unified diff

    Raises:
        HTTPException: If versions not found
    """
    try:
        validate_phase(phase)
        _ = get_feature_or_404(db, feature_id)

        service = get_artifact_versioning_service()

        v1 = service.get_artifact_version(
            db=db,
            feature_id=feature_id,
            phase=phase,
            version_number=version1,
        )
        v2 = service.get_artifact_version(
            db=db,
            feature_id=feature_id,
            phase=phase,
            version_number=version2,
        )

        if not v1 or not v2:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or both versions not found",
            )

        comparison = service.compare_artifact_versions(v1, v2)

        return VersionComparisonResponse(**comparison)

    except HTTPException:
        raise
    except ArtifactVersioningError as e:
        logger.error(f"Error comparing artifact versions: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to compare artifact versions",
        )


@router.post(
    "/{feature_id}/phases/{phase}/rollback",
    response_model=RollbackResponse,
    status_code=status.HTTP_200_OK,
)
async def rollback_artifact(
    feature_id: str,
    phase: int,
    request: RollbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> RollbackResponse:
    """
    Rollback to a previous artifact version
    Implements Requirement 14.4: Create new commit reverting to previous artifact
    Implements Requirement 14.5: Record rollback event in state machine

    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        request: Rollback request with target version and reason
        db: Database session
        current_user: Current authenticated user

    Returns:
        Rollback confirmation with new version number

    Raises:
        HTTPException: If rollback fails
    """
    try:
        validate_phase(phase)
        feature = get_feature_or_404(db, feature_id)

        service = get_artifact_versioning_service()
        new_version = service.rollback_to_version(
            db=db,
            feature=feature,
            phase=phase,
            target_version_number=request.target_version_number,
            user_id=current_user.user_id,
            rollback_reason=request.rollback_reason,
        )

        logger.info(
            "Artifact rolled back",
            extra={
                "feature_id": feature_id,
                "phase": phase,
                "user_id": current_user.user_id,
                "target_version": request.target_version_number,
                "new_version": new_version.version_number,
            },
        )

        return RollbackResponse(
            success=True,
            message=f"Successfully rolled back to version {request.target_version_number}",
            new_version_number=new_version.version_number,
            rollback_reason=request.rollback_reason,
        )

    except HTTPException:
        raise
    except ArtifactVersioningError as e:
        logger.error(f"Error rolling back artifact: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to rollback artifact",
        )


@router.get(
    "/{feature_id}/phases/{phase}/diff/{version1}/vs/{version2}",
    response_model=VersionComparisonResponse,
    status_code=status.HTTP_200_OK,
)
async def get_unified_diff(
    feature_id: str,
    phase: int,
    version1: int,
    version2: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> VersionComparisonResponse:
    """
    Get unified diff between two artifact versions
    Implements Requirement 2.4: Display diff view showing changes
    Implements Requirement 14.1: Implement artifact version comparison

    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        version1: First version number
        version2: Second version number
        db: Database session
        current_user: Current authenticated user

    Returns:
        Unified diff with statistics

    Raises:
        HTTPException: If versions not found
    """
    try:
        validate_phase(phase)
        _ = get_feature_or_404(db, feature_id)

        versioning_service = get_artifact_versioning_service()
        diff_service = get_artifact_diff_service()

        v1 = versioning_service.get_artifact_version(
            db=db,
            feature_id=feature_id,
            phase=phase,
            version_number=version1,
        )
        v2 = versioning_service.get_artifact_version(
            db=db,
            feature_id=feature_id,
            phase=phase,
            version_number=version2,
        )

        if not v1 or not v2:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or both versions not found",
            )

        comparison = diff_service.generate_unified_diff(v1, v2)

        return VersionComparisonResponse(**comparison)

    except HTTPException:
        raise
    except ArtifactDiffError as e:
        logger.error(f"Error generating unified diff: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate diff",
        )


@router.get(
    "/{feature_id}/phases/{phase}/diff-side-by-side/{version1}/vs/{version2}",
    response_model=SideBySideDiffResponse,
    status_code=status.HTTP_200_OK,
)
async def get_side_by_side_diff(
    feature_id: str,
    phase: int,
    version1: int,
    version2: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> SideBySideDiffResponse:
    """
    Get side-by-side diff between two artifact versions
    Useful for visual comparison in the frontend

    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        version1: First version number
        version2: Second version number
        db: Database session
        current_user: Current authenticated user

    Returns:
        Side-by-side diff with line-by-line comparison

    Raises:
        HTTPException: If versions not found
    """
    try:
        validate_phase(phase)
        _ = get_feature_or_404(db, feature_id)

        versioning_service = get_artifact_versioning_service()
        diff_service = get_artifact_diff_service()

        v1 = versioning_service.get_artifact_version(
            db=db,
            feature_id=feature_id,
            phase=phase,
            version_number=version1,
        )
        v2 = versioning_service.get_artifact_version(
            db=db,
            feature_id=feature_id,
            phase=phase,
            version_number=version2,
        )

        if not v1 or not v2:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or both versions not found",
            )

        diff_data = diff_service.generate_side_by_side_diff(v1, v2)

        return SideBySideDiffResponse(**diff_data)

    except HTTPException:
        raise
    except ArtifactDiffError as e:
        logger.error(f"Error generating side-by-side diff: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate diff",
        )


@router.get(
    "/{feature_id}/phases/{phase}/diff-line-by-line/{version1}/vs/{version2}",
    response_model=LineByLineDiffResponse,
    status_code=status.HTTP_200_OK,
)
async def get_line_by_line_diff(
    feature_id: str,
    phase: int,
    version1: int,
    version2: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> LineByLineDiffResponse:
    """
    Get line-by-line diff with context between two artifact versions
    Useful for detailed review of changes

    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        version1: First version number
        version2: Second version number
        db: Database session
        current_user: Current authenticated user

    Returns:
        Line-by-line diff with context

    Raises:
        HTTPException: If versions not found
    """
    try:
        validate_phase(phase)
        _ = get_feature_or_404(db, feature_id)

        versioning_service = get_artifact_versioning_service()
        diff_service = get_artifact_diff_service()

        v1 = versioning_service.get_artifact_version(
            db=db,
            feature_id=feature_id,
            phase=phase,
            version_number=version1,
        )
        v2 = versioning_service.get_artifact_version(
            db=db,
            feature_id=feature_id,
            phase=phase,
            version_number=version2,
        )

        if not v1 or not v2:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or both versions not found",
            )

        diff_data = diff_service.generate_line_by_line_diff(v1, v2)

        return LineByLineDiffResponse(**diff_data)

    except HTTPException:
        raise
    except ArtifactDiffError as e:
        logger.error(f"Error generating line-by-line diff: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate diff",
        )


@router.get(
    "/{feature_id}/phases/{phase}/diff-summary/{version1}/vs/{version2}",
    response_model=SummaryDiffResponse,
    status_code=status.HTTP_200_OK,
)
async def get_summary_diff(
    feature_id: str,
    phase: int,
    version1: int,
    version2: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> SummaryDiffResponse:
    """
    Get summary diff with high-level changes between two artifact versions
    Useful for quick overview of changes

    Args:
        feature_id: Feature ID
        phase: Phase number (1-7)
        version1: First version number
        version2: Second version number
        db: Database session
        current_user: Current authenticated user

    Returns:
        Summary diff with statistics and key changes

    Raises:
        HTTPException: If versions not found
    """
    try:
        validate_phase(phase)
        _ = get_feature_or_404(db, feature_id)

        versioning_service = get_artifact_versioning_service()
        diff_service = get_artifact_diff_service()

        v1 = versioning_service.get_artifact_version(
            db=db,
            feature_id=feature_id,
            phase=phase,
            version_number=version1,
        )
        v2 = versioning_service.get_artifact_version(
            db=db,
            feature_id=feature_id,
            phase=phase,
            version_number=version2,
        )

        if not v1 or not v2:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or both versions not found",
            )

        diff_data = diff_service.generate_summary_diff(v1, v2)

        return SummaryDiffResponse(**diff_data)

    except HTTPException:
        raise
    except ArtifactDiffError as e:
        logger.error(f"Error generating summary diff: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate diff",
        )
