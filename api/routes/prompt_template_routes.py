"""
Prompt Template API routes.

Handles:
- Creating and retrieving prompt templates
- Managing prompt versions
- Injecting variables into templates
- Rollback to previous versions
"""

import logging
from typing import List, Optional, Dict, Any
from datetime import datetime

from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field, validator

from core.database import get_db
from core.models import User, PromptVersion
from auth.fastapi_users_config import current_active_user, current_superuser
from services.prompts.prompt_template_service import PromptTemplateService
from errors.error_handler import (
    NotFoundError,
    ValidationError,
    AuthorizationError,
    InternalServerError,
    ErrorCode,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/prompts", tags=["prompts"])


# Request/Response Models
class PromptParametersRequest(BaseModel):
    """LLM parameters for a prompt"""

    temperature: float = Field(default=0.3, ge=0.0, le=1.0, description="Temperature")
    max_tokens: int = Field(default=2000, ge=1000, le=8000, description="Max tokens")
    top_p: float = Field(default=1.0, ge=0.0, le=1.0, description="Top P")


class CreatePromptVersionRequest(BaseModel):
    """Request to create a new prompt version"""

    phase: int = Field(..., ge=1, le=7, description="Phase number (1-7)")
    template: str = Field(..., min_length=1, description="Prompt template")
    parameters: PromptParametersRequest = Field(..., description="LLM parameters")
    quality_score: Optional[float] = Field(
        None, ge=0.0, le=1.0, description="Quality score from PromptFoo"
    )


class PromptVersionResponse(BaseModel):
    """Response for a prompt version"""

    prompt_id: str = Field(..., description="Prompt ID")
    phase: int = Field(..., description="Phase number")
    template: str = Field(..., description="Prompt template")
    parameters: Dict[str, Any] = Field(..., description="LLM parameters")
    version_number: int = Field(..., description="Version number")
    quality_score: Optional[float] = Field(None, description="Quality score")
    created_at: str = Field(..., description="Creation timestamp")
    created_by: str = Field(..., description="Creator user ID")

    class Config:
        from_attributes = True


class PromptVersionListResponse(BaseModel):
    """Response for list of prompt versions"""

    versions: List[PromptVersionResponse] = Field(..., description="List of versions")
    phase: int = Field(..., description="Phase number")
    total_count: int = Field(..., description="Total number of versions")


class InjectVariablesRequest(BaseModel):
    """Request to inject variables into a template"""

    phase: int = Field(..., ge=1, le=7, description="Phase number")
    version_number: Optional[int] = Field(None, description="Specific version (None = latest)")
    feature_name: str = Field(..., min_length=1, description="Feature name")
    feature_description: str = Field(..., min_length=1, description="Feature description")
    previous_artifacts: Optional[str] = Field(None, description="Previous phase artifacts")
    feedback: Optional[str] = Field(None, description="User feedback")


class InjectVariablesResponse(BaseModel):
    """Response with rendered prompt"""

    rendered_prompt: str = Field(..., description="Rendered prompt with variables injected")
    phase: int = Field(..., description="Phase number")
    version_number: int = Field(..., description="Template version used")


class RollbackPromptRequest(BaseModel):
    """Request to rollback to a previous prompt version"""

    phase: int = Field(..., ge=1, le=7, description="Phase number")
    version_number: int = Field(..., ge=1, description="Version to rollback to")


class UpdatePromptParametersRequest(BaseModel):
    """Request to update prompt parameters"""

    phase: int = Field(..., ge=1, le=7, description="Phase number")
    parameters: PromptParametersRequest = Field(..., description="New LLM parameters")


# Helper function to convert PromptVersion to response
def _prompt_version_to_response(pv: PromptVersion) -> PromptVersionResponse:
    """Convert PromptVersion model to response"""
    return PromptVersionResponse(
        prompt_id=pv.prompt_id,
        phase=pv.phase,
        template=pv.template,
        parameters=pv.parameters,
        version_number=pv.version_number,
        quality_score=pv.quality_score,
        created_at=pv.created_at.isoformat(),
        created_by=pv.created_by,
    )


# API Endpoints
@router.post("/versions", response_model=PromptVersionResponse, status_code=status.HTTP_201_CREATED)
async def create_prompt_version(
    request: CreatePromptVersionRequest,
    current_user: User = Depends(current_active_user),
    admin_user: User = Depends(current_superuser),
    db: Session = Depends(get_db),
):
    """
    Create a new prompt version (admin only).

    Args:
        request: Prompt version creation request
        current_user: Current authenticated user
        admin_user: Current admin user (enforces admin role)
        db: Database session

    Returns:
        Created PromptVersionResponse

    Raises:
        AuthorizationError: If user is not admin
        ValidationError: If request is invalid
        InternalServerError: If creation fails
    """
    try:
        service = PromptTemplateService(db)

        # Create prompt version
        prompt_version = service.create_prompt_version(
            phase=request.phase,
            template=request.template,
            parameters=request.parameters.dict(),
            created_by_user_id=admin_user.user_id,
            quality_score=request.quality_score,
        )

        logger.info(
            f"Admin {admin_user.user_id} created prompt version",
            extra={
                "prompt_id": prompt_version.prompt_id,
                "phase": request.phase,
                "version": prompt_version.version_number,
            },
        )

        return _prompt_version_to_response(prompt_version)

    except (ValidationError, AuthorizationError):
        raise
    except Exception as e:
        logger.error(f"Failed to create prompt version: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to create prompt version",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.get("/versions/{phase}", response_model=PromptVersionListResponse)
async def get_prompt_versions(
    phase: int,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get all versions of a prompt for a phase.

    Args:
        phase: Phase number (1-7)
        current_user: Current authenticated user
        db: Database session

    Returns:
        PromptVersionListResponse with all versions

    Raises:
        ValidationError: If phase is invalid
        InternalServerError: If retrieval fails
    """
    try:
        service = PromptTemplateService(db)

        # Get all versions
        versions = service.get_all_prompt_versions(phase)

        logger.info(
            f"Retrieved prompt versions for phase {phase}",
            extra={"phase": phase, "count": len(versions)},
        )

        return PromptVersionListResponse(
            versions=[_prompt_version_to_response(v) for v in versions],
            phase=phase,
            total_count=len(versions),
        )

    except ValidationError:
        raise
    except Exception as e:
        logger.error(f"Failed to get prompt versions: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to retrieve prompt versions",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.get("/versions/{phase}/latest", response_model=PromptVersionResponse)
async def get_latest_prompt_version(
    phase: int,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get the latest version of a prompt for a phase.

    Args:
        phase: Phase number (1-7)
        current_user: Current authenticated user
        db: Database session

    Returns:
        PromptVersionResponse for latest version

    Raises:
        ValidationError: If phase is invalid
        NotFoundError: If no version found
        InternalServerError: If retrieval fails
    """
    try:
        service = PromptTemplateService(db)

        # Get latest version
        prompt_version = service.get_prompt_version(phase)

        logger.info(
            f"Retrieved latest prompt version for phase {phase}",
            extra={"phase": phase, "version": prompt_version.version_number},
        )

        return _prompt_version_to_response(prompt_version)

    except (ValidationError, NotFoundError):
        raise
    except Exception as e:
        logger.error(f"Failed to get latest prompt version: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to retrieve prompt version",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.post("/inject-variables", response_model=InjectVariablesResponse)
async def inject_variables(
    request: InjectVariablesRequest,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Inject variables into a prompt template.

    Args:
        request: Variable injection request
        current_user: Current authenticated user
        db: Database session

    Returns:
        InjectVariablesResponse with rendered prompt

    Raises:
        ValidationError: If request is invalid
        NotFoundError: If template not found
        InternalServerError: If injection fails
    """
    try:
        service = PromptTemplateService(db)

        # Get template
        template_version = service.get_prompt_version(
            request.phase, request.version_number
        )

        # Inject variables
        rendered_prompt = service.inject_variables(
            template=template_version.template,
            feature_name=request.feature_name,
            feature_description=request.feature_description,
            previous_artifacts=request.previous_artifacts,
            feedback=request.feedback,
        )

        logger.info(
            f"Injected variables into prompt for phase {request.phase}",
            extra={
                "phase": request.phase,
                "version": template_version.version_number,
                "user_id": current_user.user_id,
            },
        )

        return InjectVariablesResponse(
            rendered_prompt=rendered_prompt,
            phase=request.phase,
            version_number=template_version.version_number,
        )

    except (ValidationError, NotFoundError):
        raise
    except Exception as e:
        logger.error(f"Failed to inject variables: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to inject variables",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.post("/rollback", response_model=PromptVersionResponse)
async def rollback_prompt(
    request: RollbackPromptRequest,
    current_user: User = Depends(current_active_user),
    admin_user: User = Depends(current_superuser),
    db: Session = Depends(get_db),
):
    """
    Rollback to a previous prompt version (admin only).

    Args:
        request: Rollback request
        current_user: Current authenticated user
        admin_user: Current admin user (enforces admin role)
        db: Database session

    Returns:
        PromptVersionResponse for new version

    Raises:
        AuthorizationError: If user is not admin
        ValidationError: If request is invalid
        NotFoundError: If version not found
        InternalServerError: If rollback fails
    """
    try:
        service = PromptTemplateService(db)

        # Rollback to version
        new_version = service.rollback_to_version(
            phase=request.phase,
            version_number=request.version_number,
            created_by_user_id=admin_user.user_id,
        )

        logger.info(
            f"Admin {admin_user.user_id} rolled back prompt for phase {request.phase}",
            extra={
                "phase": request.phase,
                "rolled_back_to": request.version_number,
                "new_version": new_version.version_number,
            },
        )

        return _prompt_version_to_response(new_version)

    except (ValidationError, NotFoundError, AuthorizationError):
        raise
    except Exception as e:
        logger.error(f"Failed to rollback prompt: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to rollback prompt",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.put("/parameters", response_model=PromptVersionResponse)
async def update_prompt_parameters(
    request: UpdatePromptParametersRequest,
    current_user: User = Depends(current_active_user),
    admin_user: User = Depends(current_superuser),
    db: Session = Depends(get_db),
):
    """
    Update LLM parameters for a prompt (admin only).

    Args:
        request: Parameter update request
        current_user: Current authenticated user
        admin_user: Current admin user (enforces admin role)
        db: Database session

    Returns:
        PromptVersionResponse for new version

    Raises:
        AuthorizationError: If user is not admin
        ValidationError: If request is invalid
        NotFoundError: If template not found
        InternalServerError: If update fails
    """
    try:
        service = PromptTemplateService(db)

        # Update parameters
        new_version = service.update_prompt_parameters(
            phase=request.phase,
            parameters=request.parameters.dict(),
            created_by_user_id=admin_user.user_id,
        )

        logger.info(
            f"Admin {admin_user.user_id} updated prompt parameters for phase {request.phase}",
            extra={
                "phase": request.phase,
                "new_version": new_version.version_number,
                "parameters": request.parameters.dict(),
            },
        )

        return _prompt_version_to_response(new_version)

    except (ValidationError, NotFoundError, AuthorizationError):
        raise
    except Exception as e:
        logger.error(f"Failed to update prompt parameters: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to update prompt parameters",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )


@router.get("/default/{phase}", response_model=Dict[str, Any])
async def get_default_template(
    phase: int,
    current_user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
):
    """
    Get the default prompt template for a phase.

    Args:
        phase: Phase number (1-7)
        current_user: Current authenticated user
        db: Database session

    Returns:
        Dictionary with default template

    Raises:
        ValidationError: If phase is invalid
        InternalServerError: If retrieval fails
    """
    try:
        service = PromptTemplateService(db)

        # Get default template
        template = service.get_default_template(phase)

        logger.info(
            f"Retrieved default template for phase {phase}",
            extra={"phase": phase},
        )

        return {"template": template, "phase": phase}

    except ValidationError:
        raise
    except Exception as e:
        logger.error(f"Failed to get default template: {e}", exc_info=True)
        raise InternalServerError(
            message="Failed to retrieve default template",
            error_code=ErrorCode.INTERNAL_SERVER_ERROR,
        )
