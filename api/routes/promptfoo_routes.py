"""
PromptFoo Integration API routes.

Handles:
- Triggering PromptFoo jobs (manual via API)
- Retrieving PromptFoo results
- Viewing quality score history
- Detecting and alerting on regressions
"""

import logging
from typing import List, Dict, Any, Optional

from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from core.database import get_db
from core.models import User
from auth.fastapi_users_config import current_active_user, current_superuser
from services.prompts.promptfoo_service import (
    PromptFooService,
    PromptFooJobResult,
    PromptFooTestCase,
    REGRESSION_THRESHOLD,
)
from services.email.email_service import EmailNotificationService
from errors.error_handler import (
    ValidationError,
    InternalServerError,
    AuthorizationError,
    ErrorCode,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/promptfoo", tags=["promptfoo"])


# Request/Response Models
class TriggerPromptFooJobRequest(BaseModel):
    """Request to trigger a PromptFoo job"""

    phase: int = Field(..., ge=1, le=7, description="Phase number (1-7)")
    model: str = Field(
        default="gpt-3.5-turbo", description="LLM model to use for testing"
    )
    custom_test_cases: Optional[List[Dict[str, str]]] = Field(
        None, description="Custom test cases (None = use default golden set)"
    )


class PromptFooTestResultResponse(BaseModel):
    """Response for a single PromptFoo test result"""

    test_case_index: int = Field(..., description="Test case index")
    feature_name: str = Field(..., description="Feature name")
    expected_output: str = Field(..., description="Expected output")
    actual_output: str = Field(..., description="Actual output")
    similarity_score: float = Field(..., description="Similarity score (0.0-1.0)")
    passed: bool = Field(..., description="Whether test passed")


class PromptFooJobResultResponse(BaseModel):
    """Response for a PromptFoo job result"""

    job_id: str = Field(..., description="Job ID")
    phase: int = Field(..., description="Phase number")
    prompt_version: int = Field(..., description="Prompt version tested")
    total_tests: int = Field(..., description="Total number of tests")
    passed_tests: int = Field(..., description="Number of passed tests")
    failed_tests: int = Field(..., description="Number of failed tests")
    average_similarity: float = Field(..., description="Average similarity score")
    regression_detected: bool = Field(..., description="Whether regression detected")
    regression_threshold: float = Field(
        default=REGRESSION_THRESHOLD, description="Regression threshold"
    )
    results: List[PromptFooTestResultResponse] = Field(
        ..., description="Individual test results"
    )
    created_at: str = Field(..., description="Job creation timestamp")


class QualityScoreHistoryResponse(BaseModel):
    """Response for quality score history"""

    phase: int = Field(..., description="Phase number")
    history: List[Dict[str, Any]] = Field(..., description="Quality score history")
    current_score: Optional[float] = Field(
        None, description="Current quality score"
    )
    regression_threshold: float = Field(
        default=REGRESSION_THRESHOLD, description="Regression threshold"
    )


# Helper function to convert PromptFooJobResult to response
def _job_result_to_response(job_result: PromptFooJobResult) -> PromptFooJobResultResponse:
    """Convert PromptFooJobResult to response"""
    return PromptFooJobResultResponse(
        job_id=job_result.job_id,
        phase=job_result.phase,
        prompt_version=job_result.prompt_version,
        total_tests=job_result.total_tests,
        passed_tests=job_result.passed_tests,
        failed_tests=job_result.failed_tests,
        average_similarity=job_result.average_similarity,
        regression_detected=job_result.regression_detected,
        regression_threshold=REGRESSION_THRESHOLD,
        results=[
            PromptFooTestResultResponse(
                test_case_index=r.test_case_index,
                feature_name=r.feature_name,
                expected_output=r.expected_output,
                actual_output=r.actual_output,
                similarity_score=r.similarity_score,
                passed=r.passed,
            )
            for r in job_result.results
        ],
        created_at=job_result.created_at.isoformat(),
    )


# API Endpoints
@router.post("/jobs", response_model=PromptFooJobResultResponse, status_code=status.HTTP_201_CREATED)
async def trigger_promptfoo_job(
    request: TriggerPromptFooJobRequest,
    current_user: User = Depends(current_active_user),
    admin_user: User = Depends(current_superuser),
    db: Session = Depends(get_db),
):
    """
    Trigger a PromptFoo job to validate a prompt (admin only).

    This endpoint runs PromptFoo against the current prompt version for a phase,
    comparing outputs against a golden test set. Results include similarity scores
    and regression detection.

    Args:
        request: PromptFoo job trigger request
        current_user: Current authenticated user
        admin_user: Current admin user (enforces admin role)
        db: Database session

    Returns:
        PromptFooJobResultResponse with job results

    Raises:
        AuthorizationError: If user is not admin
        ValidationError: If request is invalid
        InternalServerError: If job execution fails
    """
    try:
        # Initialize service
        email_service = EmailNotificationService()
        service = PromptFooService(db, email_service)

        # Parse custom test cases if provided
        test_cases = None
        if request.custom_test_cases:
            test_cases = [
                PromptFooTestCase(
                    feature_name=tc.get("feature_name", ""),
                    feature_description=tc.get("feature_description", ""),
                    expected_output=tc.get("expected_output", ""),
                    phase=request.phase,
                )
                for tc in request.custom_test_cases
            ]

        # Trigger job
        job_result = service.trigger_promptfoo_job(
            phase=request.phase,
            test_cases=test_cases,
            model=request.model,
        )

        logger.info(
            f"Admin {admin_user.user_id} triggered PromptFoo job",
            extra={
                "job_id": job_result.job_id,
                "phase": request.phase,
                "average_similarity": job_result.average_similarity,
                "regression_detected": job_result.regression_detected,
            },
        )

        return _job_result_to_response(job_result)

    except (ValidationError, AuthorizationError):
        raise
    except Exception as e:
        logger.error(f"Failed to trigger PromptFoo job: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to trigger PromptFoo job",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.get("/quality-history/{phase}", response_model=QualityScoreHistoryResponse)
async def get_quality_history(
    phase: int,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get quality score history for a prompt phase.

    Returns all quality scores recorded for a phase's prompt versions,
    allowing tracking of prompt quality over time.

    Args:
        phase: Phase number (1-7)
        current_user: Current authenticated user
        db: Database session

    Returns:
        QualityScoreHistoryResponse with quality history

    Raises:
        ValidationError: If phase is invalid
        InternalServerError: If retrieval fails
    """
    try:
        # Initialize service
        service = PromptFooService(db)

        # Get quality history
        history = service.get_prompt_quality_history(phase)

        # Get current score
        current_score = None
        if history:
            current_score = history[0].get("quality_score")

        logger.info(
            f"Retrieved quality history for phase {phase}",
            extra={
                "phase": phase,
                "history_count": len(history),
                "current_score": current_score,
            },
        )

        return QualityScoreHistoryResponse(
            phase=phase,
            history=history,
            current_score=current_score,
            regression_threshold=REGRESSION_THRESHOLD,
        )

    except ValidationError:
        raise
    except Exception as e:
        logger.error(f"Failed to get quality history: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to retrieve quality history",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.get("/golden-tests/{phase}", response_model=Dict[str, Any])
async def get_golden_test_set(
    phase: int,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get the golden test set for a phase.

    Returns the default test cases used for validating prompts.

    Args:
        phase: Phase number (1-7)
        current_user: Current authenticated user
        db: Database session

    Returns:
        Dictionary with golden test set

    Raises:
        ValidationError: If phase is invalid
        InternalServerError: If retrieval fails
    """
    try:
        # Initialize service
        service = PromptFooService(db)

        # Get golden test set
        test_cases = service.create_golden_test_set(phase)

        logger.info(
            f"Retrieved golden test set for phase {phase}",
            extra={"phase": phase, "test_count": len(test_cases)},
        )

        return {
            "phase": phase,
            "test_cases": [tc.dict() for tc in test_cases],
            "test_count": len(test_cases),
        }

    except ValidationError:
        raise
    except Exception as e:
        logger.error(f"Failed to get golden test set: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to retrieve golden test set",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.get("/regression-threshold", response_model=Dict[str, float])
async def get_regression_threshold(
    current_user: User = Depends(current_active_user),
):
    """
    Get the regression detection threshold.

    Returns the quality score threshold below which a prompt is considered regressed.

    Args:
        current_user: Current authenticated user

    Returns:
        Dictionary with regression threshold
    """
    logger.info(
        f"Retrieved regression threshold",
        extra={"threshold": REGRESSION_THRESHOLD},
    )

    return {
        "regression_threshold": REGRESSION_THRESHOLD,
        "description": "Quality score below this threshold indicates regression",
    }
