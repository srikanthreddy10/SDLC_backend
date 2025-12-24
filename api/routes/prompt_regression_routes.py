"""
API routes for prompt regression management.

Endpoints:
- GET /api/regressions - List all regressions
- GET /api/regressions/{regression_id} - Get regression details
- GET /api/regressions/phase/{phase} - Get regressions for a phase
- POST /api/regressions/{regression_id}/resolve - Resolve a regression
- GET /api/regressions/unresolved - Get all unresolved regressions
- POST /api/regressions/{regression_id}/alert - Send alert for regression
"""

import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from core.database import get_db
from auth.fastapi_users_config import current_active_user
from core.models import User
from services.prompts.prompt_regression_service import (
    PromptRegressionService,
    PromptRegressionInfo,
)
from errors.error_handler import (
    ValidationError,
    NotFoundError,
    ErrorCode,
    create_error_response,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/regressions", tags=["regressions"])


@router.get("", response_model=List[PromptRegressionInfo])
async def list_regressions(
    phase: Optional[int] = None,
    unresolved_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> List[PromptRegressionInfo]:
    """
    List prompt regressions.

    Query Parameters:
    - phase: Filter by phase (1-7)
    - unresolved_only: If true, only return unresolved regressions

    Returns:
        List of PromptRegressionInfo
    """
    try:
        service = PromptRegressionService(db)

        if phase is not None:
            return service.get_regressions_by_phase(phase, unresolved_only)
        elif unresolved_only:
            return service.get_all_unresolved_regressions()
        else:
            # Return all regressions
            from models import PromptRegression

            regressions = db.query(PromptRegression).order_by(
                PromptRegression.created_at.desc()
            ).all()
            return [service._to_regression_info(r) for r in regressions]

    except ValidationError as e:
        logger.error(f"Validation error: {e.message}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=create_error_response(e.error_code, e.message, e.details),
        )
    except Exception as e:
        logger.error(f"Error listing regressions: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=create_error_response(
                ErrorCode.INTERNAL_SERVER_ERROR,
                "Failed to list regressions",
            ),
        )


@router.get("/{regression_id}", response_model=PromptRegressionInfo)
async def get_regression(
    regression_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> PromptRegressionInfo:
    """
    Get regression details.

    Args:
        regression_id: Regression ID

    Returns:
        PromptRegressionInfo
    """
    try:
        service = PromptRegressionService(db)
        return service.get_regression(regression_id)

    except NotFoundError as e:
        logger.error(f"Regression not found: {regression_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=create_error_response(e.error_code, e.message),
        )
    except Exception as e:
        logger.error(f"Error getting regression: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=create_error_response(
                ErrorCode.INTERNAL_SERVER_ERROR,
                "Failed to get regression",
            ),
        )


@router.get("/phase/{phase}", response_model=List[PromptRegressionInfo])
async def get_regressions_by_phase(
    phase: int,
    unresolved_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> List[PromptRegressionInfo]:
    """
    Get regressions for a phase.

    Args:
        phase: Phase number (1-7)
        unresolved_only: If true, only return unresolved regressions

    Returns:
        List of PromptRegressionInfo
    """
    try:
        service = PromptRegressionService(db)
        return service.get_regressions_by_phase(phase, unresolved_only)

    except ValidationError as e:
        logger.error(f"Validation error: {e.message}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=create_error_response(e.error_code, e.message, e.details),
        )
    except Exception as e:
        logger.error(f"Error getting regressions: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=create_error_response(
                ErrorCode.INTERNAL_SERVER_ERROR,
                "Failed to get regressions",
            ),
        )


@router.get("/unresolved", response_model=List[PromptRegressionInfo])
async def get_unresolved_regressions(
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> List[PromptRegressionInfo]:
    """
    Get all unresolved regressions.

    Returns:
        List of PromptRegressionInfo
    """
    try:
        service = PromptRegressionService(db)
        return service.get_all_unresolved_regressions()

    except Exception as e:
        logger.error(f"Error getting unresolved regressions: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=create_error_response(
                ErrorCode.INTERNAL_SERVER_ERROR,
                "Failed to get unresolved regressions",
            ),
        )


@router.post("/{regression_id}/resolve", response_model=PromptRegressionInfo)
async def resolve_regression(
    regression_id: str,
    resolution_notes: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> PromptRegressionInfo:
    """
    Resolve a regression.

    Args:
        regression_id: Regression ID
        resolution_notes: Notes on how regression was resolved

    Returns:
        Updated PromptRegressionInfo
    """
    try:
        # Check admin permission
        if "admin" not in current_user.roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=create_error_response(
                    ErrorCode.FORBIDDEN,
                    "Only admins can resolve regressions",
                ),
            )

        service = PromptRegressionService(db)
        return service.resolve_regression(regression_id, resolution_notes)

    except NotFoundError as e:
        logger.error(f"Regression not found: {regression_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=create_error_response(e.error_code, e.message),
        )
    except Exception as e:
        logger.error(f"Error resolving regression: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=create_error_response(
                ErrorCode.INTERNAL_SERVER_ERROR,
                "Failed to resolve regression",
            ),
        )


@router.post("/{regression_id}/alert")
async def send_regression_alert(
    regression_id: str,
    recipient_emails: Optional[List[str]] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> dict:
    """
    Send alert for a regression.

    Args:
        regression_id: Regression ID
        recipient_emails: List of email addresses to send to (None = admin users)

    Returns:
        Success message
    """
    try:
        # Check admin permission
        if "admin" not in current_user.roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=create_error_response(
                    ErrorCode.FORBIDDEN,
                    "Only admins can send regression alerts",
                ),
            )

        from email_service import EmailNotificationService

        email_service = EmailNotificationService()
        service = PromptRegressionService(db, email_service)
        service.send_regression_alert(regression_id, recipient_emails)

        return {"message": "Regression alert sent successfully"}

    except NotFoundError as e:
        logger.error(f"Regression not found: {regression_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=create_error_response(e.error_code, e.message),
        )
    except Exception as e:
        logger.error(f"Error sending regression alert: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=create_error_response(
                ErrorCode.INTERNAL_SERVER_ERROR,
                "Failed to send regression alert",
            ),
        )


@router.post("/{regression_id}/check-deployment")
async def check_deployment_allowed(
    regression_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(current_active_user),
) -> dict:
    """
    Check if a prompt version can be deployed (no unresolved regressions).

    Args:
        regression_id: Regression ID

    Returns:
        Dictionary with deployment status
    """
    try:
        service = PromptRegressionService(db)
        regression = service.get_regression(regression_id)

        can_deploy = service.can_deploy_prompt_version(regression.phase, regression.prompt_version)

        return {
            "regression_id": regression_id,
            "phase": regression.phase,
            "prompt_version": regression.prompt_version,
            "can_deploy": can_deploy,
            "reason": "No unresolved regressions" if can_deploy else "Unresolved regression exists",
        }

    except NotFoundError as e:
        logger.error(f"Regression not found: {regression_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=create_error_response(e.error_code, e.message),
        )
    except Exception as e:
        logger.error(f"Error checking deployment: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=create_error_response(
                ErrorCode.INTERNAL_SERVER_ERROR,
                "Failed to check deployment status",
            ),
        )
