"""User story generation API routes."""

import asyncio
import time
from datetime import datetime
from typing import Optional
from uuid import UUID
import json

from fastapi import APIRouter, Depends, HTTPException, Query, status

from pydantic import BaseModel, Field

from api.dependencies import get_user_story_generation_service, get_user_story_repository
from api.schemas.user_story_schemas import (
    GenerateUserStoryRequest,
    GenerateUserStoryResponse,
    GenerationMetadata,
    QualityScores,
    RecentUserStoriesResponse,
    RecentUserStoryItem,
    UserStoryDetailResponse,
    UserStoryListItem,
    UserStoryListResponse,
    UserStoryStatsResponse,
)
from api.schemas.feedback_schemas import (
    SubmitFeedbackRequest,
    SubmitFeedbackResponse,
    ImpactMetrics,
)
from api.schemas.refinement_schemas import (
    RefineUserStoryRequest,
    RefineUserStoryResponse,
    ChangeSummary,
    ScoreImprovement,
)
from auth.fastapi_users_config import current_active_user
from core.models import User
from errors import AppError, ValidationError
from log_config import get_logger
from repositories.user_story_repository import UserStoryRepository
from services.user_stories.user_story_generation_service import UserStoryGenerationService

logger = get_logger(__name__)

router = APIRouter(prefix="/api/user-stories", tags=["user-stories"])


@router.post(
    "/generate",
    response_model=GenerateUserStoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate user story from requirement",
    description="Generate a well-structured user story in EARS format from a requirement",
)
async def generate_user_story(
    request: GenerateUserStoryRequest,
    current_user: User = Depends(current_active_user),
    service: UserStoryGenerationService = Depends(get_user_story_generation_service),
    repository: UserStoryRepository = Depends(get_user_story_repository),
) -> GenerateUserStoryResponse:
    """Generate user story from requirement.

    Args:
        request: User story generation request
        current_user: Authenticated user (injected)
        service: User story generation service (injected)
        repository: User story repository (injected)

    Returns:
        Generated user story with quality scores and metadata

    Raises:
        HTTPException: If generation fails
    """
    try:
        logger.info(
            "User story generation requested",
            extra={
                "context": {
                    "user_id": str(current_user.id),
                    "domain": request.domain,
                    "complexity": request.complexity,
                }
            },
        )

        # Generate user story using injected service
        # Use user_id (string) instead of id (UUID) for consistency with database schema
        user_id_str = current_user.user_id if current_user.user_id else str(current_user.id)
        result = await service.generate_user_story(
            requirement_text=request.requirement_text,
            domain=request.domain,
            complexity=request.complexity,
            requirement_type=request.type,
            priority=request.priority,
            user_id=user_id_str,
            db=repository.db,
        )

        logger.info(
            "User story generated successfully",
            extra={
                "context": {
                    "overall_score": result["quality_scores"]["overall_quality_score"],
                }
            },
        )

        return GenerateUserStoryResponse(
            user_story=result["user_story"],
            quality_scores=QualityScores(**result["quality_scores"]),
            confidence_score=result["confidence_score"],
            metadata=GenerationMetadata(**result["metadata"]),
        )

    except ValidationError as e:
        logger.warning(
            "Validation error during user story generation",
            extra={"context": {"error": e.message, "details": e.details}},
        )
        raise HTTPException(
            status_code=e.status_code,
            detail=e.to_response().dict(),
        )
    except AppError as e:
        logger.error(
            "Application error during user story generation",
            extra={"context": {"error": e.message, "error_id": e.error_id}},
        )
        raise HTTPException(
            status_code=e.status_code,
            detail=e.to_response().dict(),
        )
    except Exception as e:
        logger.error(
            "Unexpected error during user story generation",
            extra={"context": {"error": str(e)}},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected error occurred",
            },
        )



@router.get(
    "",
    response_model=UserStoryListResponse,
    status_code=status.HTTP_200_OK,
    summary="Get user stories with filters and pagination",
    description="Retrieve user stories with optional filtering, sorting, and pagination",
)
async def get_user_stories(
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    domain: Optional[str] = Query(None, description="Filter by domain"),
    complexity: Optional[str] = Query(None, description="Filter by complexity"),
    type: Optional[str] = Query(None, description="Filter by requirement type"),
    date_from: Optional[str] = Query(None, description="Filter by start date (ISO format)"),
    date_to: Optional[str] = Query(None, description="Filter by end date (ISO format)"),
    sort_by: str = Query("created_at", description="Sort by field (created_at or quality_score)"),
    sort_order: str = Query("desc", description="Sort order (asc or desc)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page (max 100)"),
    repository: UserStoryRepository = Depends(get_user_story_repository),
) -> UserStoryListResponse:
    """Get user stories with filters and pagination.

    Args:
        user_id: Filter by user ID (optional)
        domain: Filter by domain (optional)
        complexity: Filter by complexity (optional)
        type: Filter by requirement type (optional)
        date_from: Filter by start date (optional)
        date_to: Filter by end date (optional)
        sort_by: Sort field (created_at or quality_score)
        sort_order: Sort order (asc or desc)
        page: Page number (starts at 1)
        page_size: Items per page (max 100)
        repository: User story repository (injected)

    Returns:
        Paginated list of user stories with quality scores

    Raises:
        HTTPException: If retrieval fails
    """
    try:
        logger.info(
            "User stories list requested",
            extra={
                "context": {
                    "user_id": user_id,
                    "domain": domain,
                    "page": page,
                    "page_size": page_size,
                }
            },
        )

        # Parse optional UUID
        user_uuid = UUID(user_id) if user_id else None

        # Parse optional dates
        date_from_dt = datetime.fromisoformat(date_from) if date_from else None
        date_to_dt = datetime.fromisoformat(date_to) if date_to else None

        # Calculate skip
        skip = (page - 1) * page_size

        # Get user stories from repository
        results, total = repository.get_user_stories_with_filters(
            user_id=user_uuid,
            domain=domain,
            complexity=complexity,
            requirement_type=type,
            date_from=date_from_dt,
            date_to=date_to_dt,
            sort_by=sort_by,
            sort_order=sort_order,
            skip=skip,
            limit=page_size,
        )

        # Build response
        items = []
        for feedback, quality_score in results:
            items.append(
                UserStoryListItem(
                    id=str(feedback.id),
                    requirement_text=feedback.requirement_text,
                    generated_story=feedback.generated_user_story,
                    quality_scores=QualityScores(
                        ears_compliance_score=float(quality_score.ears_compliance_score),
                        semantic_coherence_score=float(quality_score.semantic_coherence_score),
                        specificity_score=float(quality_score.specificity_score),
                        completeness_score=float(quality_score.completeness_score),
                        confidence_score=float(quality_score.confidence_score),
                        overall_quality_score=float(quality_score.overall_quality_score),
                    ),
                    created_at=feedback.created_at.isoformat(),
                    updated_at=feedback.updated_at.isoformat(),
                )
            )

        total_pages = (total + page_size - 1) // page_size

        logger.info(
            "User stories list retrieved successfully",
            extra={"context": {"total": total, "page": page, "items_count": len(items)}},
        )

        return UserStoryListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    except ValueError as e:
        logger.warning(
            "Invalid parameter in user stories list request",
            extra={"context": {"error": str(e)}},
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error_code": "INVALID_PARAMETER", "message": str(e)},
        )
    except Exception as e:
        logger.error(
            "Unexpected error retrieving user stories list",
            extra={"context": {"error": str(e)}},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected error occurred",
            },
        )


@router.get(
    "/recent",
    response_model=RecentUserStoriesResponse,
    status_code=status.HTTP_200_OK,
    summary="Get recent user stories",
    description="Retrieve recent user stories for the authenticated user",
)
async def get_recent_user_stories(
    limit: int = Query(5, ge=1, le=20, description="Number of stories to return (max 20)"),
    current_user: User = Depends(current_active_user),
    repository: UserStoryRepository = Depends(get_user_story_repository),
) -> RecentUserStoriesResponse:
    """Get recent user stories for authenticated user.

    Args:
        limit: Number of stories to return (max 20)
        current_user: Authenticated user (injected)
        repository: User story repository (injected)

    Returns:
        List of recent user stories with summary data

    Raises:
        HTTPException: If retrieval fails
    """
    try:
        logger.info(
            "Recent user stories requested",
            extra={"context": {"user_id": str(current_user.id), "limit": limit}},
        )

        # Get recent stories from repository
        # Note: user_id field in UserStoryFeedback references user.user_id (String), not user.id (UUID)
        # The user_id is populated during user creation to match the id field
        user_id_str = current_user.user_id if current_user.user_id else str(current_user.id)
        results = repository.get_recent_user_stories(
            user_id=user_id_str,
            limit=limit,
        )

        # Build response
        items = []
        for feedback, quality_score in results:
            # Extract title from user story (first line or first 100 chars)
            story_lines = feedback.generated_user_story.split("\n")
            title = story_lines[0] if story_lines else feedback.generated_user_story[:100]
            if len(title) > 100:
                title = title[:97] + "..."

            items.append(
                RecentUserStoryItem(
                    id=str(feedback.id),
                    title=title,
                    quality_score=float(quality_score.overall_quality_score),
                    created_at=feedback.created_at.isoformat(),
                )
            )

        logger.info(
            "Recent user stories retrieved successfully",
            extra={"context": {"user_id": str(current_user.id), "count": len(items)}},
        )

        return RecentUserStoriesResponse(items=items)

    except Exception as e:
        logger.error(
            "Unexpected error retrieving recent user stories",
            extra={"context": {"error": str(e), "user_id": str(current_user.id)}},
        )
        # Include more context for debugging
        logger.error(
            "Debug info",
            extra={"context": {"current_user_id": str(current_user.id), "current_user_user_id": current_user.user_id}},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected error occurred",
            },
        )


@router.get(
    "/stats",
    response_model=UserStoryStatsResponse,
    status_code=status.HTTP_200_OK,
    summary="Get user story statistics",
    description="Retrieve statistics for the authenticated user (cached for 5 minutes)",
)
async def get_user_story_stats(
    current_user: User = Depends(current_active_user),
    repository: UserStoryRepository = Depends(get_user_story_repository),
) -> UserStoryStatsResponse:
    """Get user story statistics for authenticated user.

    Implements caching with 5-minute TTL to improve performance.

    Args:
        current_user: Authenticated user (injected)
        repository: User story repository (injected)

    Returns:
        User story statistics

    Raises:
        HTTPException: If retrieval fails
    """
    try:
        logger.info(
            "User story statistics requested",
            extra={"context": {"user_id": str(current_user.id), "user_id_legacy": current_user.user_id}},
        )

        # Note: user_id field in UserStoryFeedback references user.user_id (String), not user.id (UUID)
        # If user_id is None, the user was created before the migration and needs user_id populated
        if not current_user.user_id:
            logger.warning(
                "User has no user_id field populated, using id instead",
                extra={"context": {"user_id": str(current_user.id)}},
            )
            user_id_str = str(current_user.id)
        else:
            user_id_str = current_user.user_id
        
        # Try to get from cache first (if Redis is available)
        redis_client = None
        cached_stats = None
        try:
            from clients.redis_client import get_redis
            import json
            
            redis_client = get_redis()
            cache_key = f"user_story_stats:{user_id_str}"
            cached_stats = redis_client.get(cache_key)
            
            if cached_stats:
                logger.debug(
                    "User story statistics retrieved from cache",
                    extra={"context": {"user_id": str(current_user.id)}},
                )
                stats = json.loads(cached_stats)
                return UserStoryStatsResponse(**stats)
        except Exception as cache_error:
            logger.warning(
                "Redis cache not available or failed, falling back to database",
                extra={"context": {"error": str(cache_error), "error_type": type(cache_error).__name__}},
            )
            redis_client = None  # Disable caching for this request

        # Get stats from repository
        stats = repository.get_user_story_stats(user_id=user_id_str)

        # Cache the result for 5 minutes (300 seconds) if Redis is available
        if redis_client:
            try:
                import json
                cache_key = f"user_story_stats:{user_id_str}"
                redis_client.setex(cache_key, 300, json.dumps(stats))
                logger.debug(
                    "User story statistics cached",
                    extra={"context": {"user_id": str(current_user.id)}},
                )
            except Exception as cache_error:
                logger.warning(
                    "Failed to cache statistics",
                    extra={"context": {"error": str(cache_error)}},
                )

        logger.info(
            "User story statistics retrieved successfully",
            extra={"context": {"user_id": str(current_user.id), "stats": stats}},
        )

        return UserStoryStatsResponse(**stats)

    except Exception as e:
        import traceback
        logger.error(
            "Unexpected error retrieving user story statistics",
            extra={
                "context": {
                    "error": str(e),
                    "error_type": type(e).__name__,
                    "traceback": traceback.format_exc(),
                    "user_id": str(current_user.id),
                    "user_id_legacy": current_user.user_id,
                }
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": f"An unexpected error occurred: {str(e)}",
            },
        )


# Custom Domains Endpoints (added here to avoid router conflicts)
# IMPORTANT: These must be defined BEFORE the /{story_id} route

class CustomDomainRequest(BaseModel):
    """Request model for adding a custom domain."""
    domain: str = Field(..., min_length=1, max_length=100, description="Custom domain name")


@router.get("/custom-domains")
async def get_custom_domains(
    user: User = Depends(current_active_user),
) -> dict:
    """Get user's custom domains for user story generation.

    Args:
        user: Current authenticated user

    Returns:
        List of custom domains
    """
    print(f"[DEBUG] get_custom_domains called for user: {user.id} ({user.email})")
    return {"custom_domains": user.custom_domains or []}


@router.post("/custom-domains")
async def add_custom_domain(
    request: CustomDomainRequest,
    user: User = Depends(current_active_user),
) -> dict:
    """Add a custom domain for user story generation.

    Args:
        request: Request containing domain
        user: Current authenticated user

    Returns:
        Updated list of custom domains

    Raises:
        HTTPException: If domain is invalid or already exists
    """
    from core.database import get_async_session
    from fastapi import Depends
    
    # This is a simplified version - in production you'd want proper session management
    domain = request.domain.strip()

    # Get current domains
    custom_domains = user.custom_domains or []
    
    # Check if domain already exists
    if domain in custom_domains:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Domain already exists",
        )

    # Add new domain (Note: This is a simplified version)
    # In production, you'd want to update the database properly
    custom_domains.append(domain)
    
    print(f"[DEBUG] Added domain {domain} for user {user.id}")
    
    return {"custom_domains": custom_domains, "message": "Domain added successfully (note: not persisted in this demo)"}


@router.get(
    "/{story_id}",
    response_model=UserStoryDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="KIRO DEBUG: Get user story by ID",
    description="KIRO DEBUG: Testing if changes are applied",
)
async def get_user_story_by_id(
    story_id: str,
    current_user: User = Depends(current_active_user),
    repository: UserStoryRepository = Depends(get_user_story_repository),
) -> UserStoryDetailResponse:
    """Get user story by ID.

    Args:
        story_id: User story ID
        current_user: Authenticated user (injected)
        repository: User story repository (injected)

    Returns:
        User story with full details

    Raises:
        HTTPException: If story not found or user unauthorized
    """
    try:
        logger.info(
            "=== USER STORY DETAIL ENDPOINT CALLED ===",
            extra={"context": {"story_id": story_id, "story_id_type": type(story_id).__name__, "user_id": str(current_user.id)}},
        )

        # Note: UserStoryFeedback.id is String(36), not UUID
        # Validate that story_id is a valid UUID format, but pass as string
        # Accept story_id as-is (can be UUID string or direct ID)
        if not story_id or len(story_id) == 0:
            logger.warning(
                "Empty story ID provided",
                extra={"context": {"story_id": story_id}},
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error_code": "INVALID_ID", "message": "Story ID cannot be empty"},
            )

        logger.info(
            "About to call repository to get user story",
            extra={"context": {"story_id": story_id, "story_id_type": type(story_id).__name__}},
        )

        # Get story from repository (pass as string)
        try:
            result = repository.get_user_story_with_quality_score(story_id=story_id)
            logger.info(
                "Repository call completed successfully",
                extra={"context": {"story_id": story_id, "result_is_none": result is None}},
            )
        except Exception as repo_error:
            logger.error(
                "Repository call failed",
                extra={
                    "context": {
                        "story_id": story_id,
                        "error": str(repo_error),
                        "error_type": type(repo_error).__name__,
                    }
                },
            )
            # Re-raise as ValueError to be caught by the outer handler
            raise ValueError(f"Repository query failed: {str(repo_error)}")

        if not result:
            logger.warning(
                "User story not found",
                extra={"context": {"story_id": story_id}},
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error_code": "NOT_FOUND", "message": "User story not found"},
            )

        feedback, quality_score = result

        # Check permission (user owns the story or has admin role)
        # Note: feedback.user_id is a String, current_user.user_id is also a String
        user_id_str = current_user.user_id if current_user.user_id else str(current_user.id)
        if feedback.user_id != user_id_str and "admin" not in current_user.roles:
            logger.warning(
                "Unauthorized access to user story",
                extra={
                    "context": {
                        "story_id": story_id,
                        "user_id": str(current_user.id),
                        "owner_id": str(feedback.user_id),
                    }
                },
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "error_code": "FORBIDDEN",
                    "message": "You do not have permission to view this story",
                },
            )

        # Build feedback dict if provided
        feedback_dict = None
        if (
            feedback.clarity_score != "0"
            or feedback.completeness_score != "0"
            or feedback.accuracy_score != "0"
            or feedback.actionability_score != "0"
            or feedback.scope_score != "0"
        ):
            feedback_dict = {
                "clarity_score": int(feedback.clarity_score),
                "completeness_score": int(feedback.completeness_score),
                "accuracy_score": int(feedback.accuracy_score),
                "actionability_score": int(feedback.actionability_score),
                "scope_score": int(feedback.scope_score),
                "missing_tags": feedback.missing_tags,
                "wrong_tags": feedback.wrong_tags,
                "feedback_notes": feedback.feedback_notes,
            }

        logger.info(
            "User story detail retrieved successfully",
            extra={"context": {"story_id": story_id, "user_id": str(current_user.id)}},
        )

        # Build quality scores with safe conversion
        logger.debug(
            "Building quality scores",
            extra={
                "context": {
                    "story_id": story_id,
                    "ears_compliance_score": quality_score.ears_compliance_score,
                    "semantic_coherence_score": quality_score.semantic_coherence_score,
                    "specificity_score": quality_score.specificity_score,
                    "completeness_score": quality_score.completeness_score,
                    "confidence_score": quality_score.confidence_score,
                    "overall_quality_score": quality_score.overall_quality_score,
                }
            },
        )
        
        try:
            # Convert each score individually with robust error handling
            def safe_float_convert(value, field_name, default=0.0):
                """Safely convert a value to float with detailed logging."""
                try:
                    if value is None or value == "":
                        return default
                    if isinstance(value, str):
                        value = value.strip()
                        if value == "" or value.lower() in ("null", "none"):
                            return default
                    return float(value)
                except (ValueError, TypeError) as e:
                    logger.warning(
                        f"Failed to convert {field_name} to float",
                        extra={
                            "context": {
                                "field_name": field_name,
                                "value": repr(value),
                                "value_type": type(value).__name__,
                                "error": str(e),
                                "story_id": story_id,
                            }
                        },
                    )
                    return default
            
            ears_score = safe_float_convert(quality_score.ears_compliance_score, "ears_compliance_score")
            semantic_score = safe_float_convert(quality_score.semantic_coherence_score, "semantic_coherence_score")
            specificity_score = safe_float_convert(quality_score.specificity_score, "specificity_score")
            completeness_score = safe_float_convert(quality_score.completeness_score, "completeness_score")
            confidence_score = safe_float_convert(quality_score.confidence_score, "confidence_score")
            overall_score = safe_float_convert(quality_score.overall_quality_score, "overall_quality_score")
            
            logger.debug(
                "Quality score conversions successful",
                extra={
                    "context": {
                        "story_id": story_id,
                        "ears_score": ears_score,
                        "semantic_score": semantic_score,
                        "specificity_score": specificity_score,
                        "completeness_score": completeness_score,
                        "confidence_score": confidence_score,
                        "overall_score": overall_score,
                    }
                },
            )
            
            quality_scores = QualityScores(
                ears_compliance_score=ears_score,
                semantic_coherence_score=semantic_score,
                specificity_score=specificity_score,
                completeness_score=completeness_score,
                confidence_score=confidence_score,
                overall_quality_score=overall_score,
            )
            
            logger.debug(
                "QualityScores object created successfully",
                extra={"context": {"story_id": story_id}},
            )
            
        except Exception as score_error:
            logger.error(
                "Failed to convert quality scores",
                extra={
                    "context": {
                        "error": str(score_error),
                        "error_type": type(score_error).__name__,
                        "story_id": story_id,
                        "ears_compliance_score": quality_score.ears_compliance_score,
                        "semantic_coherence_score": quality_score.semantic_coherence_score,
                        "specificity_score": quality_score.specificity_score,
                        "completeness_score": quality_score.completeness_score,
                        "confidence_score": quality_score.confidence_score,
                        "overall_quality_score": quality_score.overall_quality_score,
                    }
                },
            )
            # Re-raise as ValueError to be caught by the outer handler
            raise ValueError(f"Quality score conversion failed: {str(score_error)}")

        # Build metadata with safe defaults
        logger.debug(
            "Building metadata",
            extra={
                "context": {
                    "story_id": story_id,
                    "feedback_id": str(feedback.id),
                    "model_version": feedback.model_version,
                    "prompt_version": feedback.prompt_version,
                    "requirement_domain": feedback.requirement_domain,
                    "requirement_complexity": feedback.requirement_complexity,
                    "requirement_type": feedback.requirement_type,
                    "created_at": feedback.created_at,
                }
            },
        )
        
        try:
            # Build metadata fields individually with robust error handling
            def safe_string_convert(value, field_name, default="unknown"):
                """Safely convert a value to string with detailed logging."""
                try:
                    if value is None:
                        return default
                    if isinstance(value, str):
                        value = value.strip()
                        if value == "" or value.lower() in ("null", "none"):
                            return default
                        return value
                    return str(value)
                except Exception as e:
                    logger.warning(
                        f"Failed to convert {field_name} to string",
                        extra={
                            "context": {
                                "field_name": field_name,
                                "value": repr(value),
                                "value_type": type(value).__name__,
                                "error": str(e),
                                "story_id": story_id,
                            }
                        },
                    )
                    return default
            
            requirement_id = str(feedback.id)
            user_story_id = str(feedback.id)
            model_version = safe_string_convert(feedback.model_version, "model_version")
            prompt_version = safe_string_convert(feedback.prompt_version, "prompt_version")
            
            # Safe timestamp conversion
            try:
                generation_timestamp = int(feedback.created_at.timestamp())
            except Exception as ts_error:
                logger.warning(
                    "Failed to convert timestamp",
                    extra={
                        "context": {
                            "created_at": feedback.created_at,
                            "error": str(ts_error),
                            "story_id": story_id,
                        }
                    },
                )
                from datetime import datetime
                generation_timestamp = int(datetime.utcnow().timestamp())
            
            generation_time_ms = 0
            domain = safe_string_convert(feedback.requirement_domain, "requirement_domain")
            complexity = safe_string_convert(feedback.requirement_complexity, "requirement_complexity")
            requirement_type = safe_string_convert(feedback.requirement_type, "requirement_type")
            priority = "P1"
            
            logger.debug(
                "Metadata fields prepared",
                extra={
                    "context": {
                        "story_id": story_id,
                        "requirement_id": requirement_id,
                        "user_story_id": user_story_id,
                        "model_version": model_version,
                        "prompt_version": prompt_version,
                        "generation_timestamp": generation_timestamp,
                        "generation_time_ms": generation_time_ms,
                        "domain": domain,
                        "complexity": complexity,
                        "requirement_type": requirement_type,
                        "priority": priority,
                    }
                },
            )
            
            metadata = GenerationMetadata(
                requirement_id=requirement_id,
                user_story_id=user_story_id,
                model_version=model_version,
                prompt_version=prompt_version,
                generation_timestamp=generation_timestamp,
                generation_time_ms=generation_time_ms,
                domain=domain,
                complexity=complexity,
                requirement_type=requirement_type,
                priority=priority,
            )
            
            logger.debug(
                "GenerationMetadata object created successfully",
                extra={"context": {"story_id": story_id}},
            )
            
        except Exception as metadata_error:
            logger.error(
                "Failed to build metadata",
                extra={
                    "context": {
                        "error": str(metadata_error),
                        "error_type": type(metadata_error).__name__,
                        "story_id": story_id,
                        "feedback_id": str(feedback.id),
                        "model_version": feedback.model_version,
                        "prompt_version": feedback.prompt_version,
                        "requirement_domain": feedback.requirement_domain,
                        "requirement_complexity": feedback.requirement_complexity,
                        "requirement_type": feedback.requirement_type,
                    }
                },
            )
            # Re-raise as ValueError to be caught by the outer handler
            raise ValueError(f"Metadata building failed: {str(metadata_error)}")

        # Build final response
        logger.debug(
            "Building final response",
            extra={"context": {"story_id": story_id}},
        )
        
        try:
            response = UserStoryDetailResponse(
                id=str(feedback.id),
                requirement_text=feedback.requirement_text,
                generated_story=feedback.generated_user_story,
                quality_scores=quality_scores,
                metadata=metadata,
                feedback=feedback_dict,
                created_at=feedback.created_at.isoformat(),
                updated_at=feedback.updated_at.isoformat(),
            )
            
            logger.debug(
                "UserStoryDetailResponse created successfully",
                extra={"context": {"story_id": story_id, "response_id": response.id}},
            )
            
            return response
            
        except Exception as response_error:
            logger.error(
                "Failed to build final response",
                extra={
                    "context": {
                        "error": str(response_error),
                        "error_type": type(response_error).__name__,
                        "story_id": story_id,
                        "feedback_id": str(feedback.id),
                    }
                },
            )
            # Re-raise as ValueError to be caught by the outer handler
            raise ValueError(f"Response building failed: {str(response_error)}")

    # TEMPORARILY COMMENTED OUT ValueError handler to see the raw error
    # except ValueError as e:
    #     import traceback
    #     logger.error(
    #         "DETAILED ValueError in get_user_story_by_id",
    #         extra={
    #             "context": {
    #                 "story_id": story_id,
    #                 "error": str(e),
    #                 "error_type": type(e).__name__,
    #                 "traceback": traceback.format_exc(),
    #             }
    #         },
    #     )
    #     # TEMPORARY: Return the actual error for debugging
    #     raise HTTPException(
    #         status_code=status.HTTP_400_BAD_REQUEST,
    #         detail={
    #             "error_code": "INVALID_ID", 
    #             "message": "Invalid story ID format",
    #             "debug_error": str(e),
    #             "debug_traceback": traceback.format_exc().split('\n')[-10:]  # Last 10 lines
    #         },
    #     )
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(
            "Unexpected error retrieving user story detail",
            extra={
                "context": {
                    "error": str(e),
                    "error_type": type(e).__name__,
                    "traceback": traceback.format_exc(),
                    "story_id": story_id,
                }
            },
        )
        # TESTING: Return detailed error information
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "KIRO_DEBUG_ERROR",
                "message": f"KIRO DEBUG: {type(e).__name__}: {str(e)}",
                "story_id": story_id,
                "traceback": traceback.format_exc().split('\n')[-5:],  # Last 5 lines
            },
        )



@router.delete(
    "/{story_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete user story",
    description="Delete a user story and its associated quality scores",
)
async def delete_user_story(
    story_id: str,
    current_user: User = Depends(current_active_user),
    repository: UserStoryRepository = Depends(get_user_story_repository),
) -> None:
    """Delete user story by ID.

    Args:
        story_id: User story ID
        current_user: Authenticated user (injected)
        repository: User story repository (injected)

    Returns:
        None (HTTP 204 No Content)

    Raises:
        HTTPException: If story not found, user unauthorized, or deletion fails
    """
    try:
        logger.info(
            "User story deletion requested",
            extra={"context": {"story_id": story_id, "user_id": str(current_user.id)}},
        )

        # Validate story_id is not empty
        if not story_id or len(story_id) == 0:
            logger.warning(
                "Empty story ID provided for deletion",
                extra={"context": {"story_id": story_id}},
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error_code": "INVALID_ID", "message": "Story ID cannot be empty"},
            )

        # Get story from repository to verify it exists and check authorization
        result = repository.get_user_story_with_quality_score(story_id=story_id)

        if not result:
            logger.warning(
                "User story not found for deletion",
                extra={"context": {"story_id": story_id}},
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error_code": "NOT_FOUND", "message": "User story not found"},
            )

        feedback, quality_score = result

        # Check authorization (user owns the story or has admin role)
        user_id_str = current_user.user_id if current_user.user_id else str(current_user.id)
        if feedback.user_id != user_id_str and "admin" not in current_user.roles:
            logger.warning(
                "Unauthorized deletion attempt",
                extra={
                    "context": {
                        "story_id": story_id,
                        "user_id": str(current_user.id),
                        "owner_id": str(feedback.user_id),
                    }
                },
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "error_code": "FORBIDDEN",
                    "message": "You do not have permission to delete this story",
                },
            )

        # Delete the user story (repository handles quality score deletion)
        success = repository.delete_user_story(story_id=story_id)

        if not success:
            # This shouldn't happen since we already verified the story exists
            logger.error(
                "Failed to delete user story despite existence check",
                extra={"context": {"story_id": story_id}},
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={
                    "error_code": "INTERNAL_SERVER_ERROR",
                    "message": "Failed to delete user story",
                },
            )

        # Log deletion event for audit purposes
        logger.info(
            "User story deleted successfully",
            extra={
                "context": {
                    "story_id": story_id,
                    "user_id": str(current_user.id),
                    "owner_id": str(feedback.user_id),
                    "timestamp": datetime.utcnow().isoformat(),
                }
            },
        )

        # Return 204 No Content (no response body)
        return None

    except HTTPException:
        raise
    except Exception as e:
        import traceback

        logger.error(
            "Unexpected error deleting user story",
            extra={
                "context": {
                    "error": str(e),
                    "error_type": type(e).__name__,
                    "traceback": traceback.format_exc(),
                    "story_id": story_id,
                    "user_id": str(current_user.id),
                }
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": f"An unexpected error occurred while deleting user story: {str(e)}",
            },
        )


@router.post(
    "/{story_id}/feedback",
    response_model=SubmitFeedbackResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit feedback for a user story",
    description="Submit multi-dimensional feedback (scores, tags, notes) for a generated user story",
)
async def submit_feedback(
    story_id: str,
    request: SubmitFeedbackRequest,
    current_user: User = Depends(current_active_user),
    repository: UserStoryRepository = Depends(get_user_story_repository),
) -> SubmitFeedbackResponse:
    """Submit feedback for a user story.

    Args:
        story_id: User story ID
        request: Feedback submission request
        current_user: Authenticated user (injected)
        repository: User story repository (injected)

    Returns:
        Confirmation with impact metrics

    Raises:
        HTTPException: If story not found, user unauthorized, or submission fails
    """
    try:
        logger.info(
            "Feedback submission requested",
            extra={
                "context": {
                    "story_id": story_id,
                    "user_id": str(current_user.id),
                    "average_score": (
                        request.clarity_score
                        + request.completeness_score
                        + request.accuracy_score
                        + request.actionability_score
                        + request.scope_score
                    )
                    / 5.0,
                }
            },
        )

        # Validate story_id is not empty
        if not story_id or len(story_id) == 0:
            logger.warning(
                "Empty story ID provided",
                extra={"context": {"story_id": story_id}},
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error_code": "INVALID_ID", "message": "Story ID cannot be empty"},
            )

        # Get story from repository to verify it exists
        result = repository.get_user_story_with_quality_score(story_id=story_id)

        if not result:
            logger.warning(
                "User story not found for feedback",
                extra={"context": {"story_id": story_id}},
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error_code": "NOT_FOUND", "message": "User story not found"},
            )

        feedback_record, quality_score = result

        # Check permission (user owns the story or has admin role)
        user_id_str = current_user.user_id if current_user.user_id else str(current_user.id)
        if feedback_record.user_id != user_id_str and "admin" not in current_user.roles:
            logger.warning(
                "Unauthorized feedback submission attempt",
                extra={
                    "context": {
                        "story_id": story_id,
                        "user_id": str(current_user.id),
                        "owner_id": str(feedback_record.user_id),
                    }
                },
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "error_code": "FORBIDDEN",
                    "message": "You do not have permission to provide feedback for this story",
                },
            )

        # Update feedback in the existing record
        # Convert tags to JSON strings
        missing_tags_json = json.dumps(request.missing_tags) if request.missing_tags else None
        wrong_tags_json = json.dumps(request.wrong_tags) if request.wrong_tags else None

        # Update the feedback record
        feedback_record.clarity_score = str(request.clarity_score)
        feedback_record.completeness_score = str(request.completeness_score)
        feedback_record.accuracy_score = str(request.accuracy_score)
        feedback_record.actionability_score = str(request.actionability_score)
        feedback_record.scope_score = str(request.scope_score)
        feedback_record.missing_tags = missing_tags_json
        feedback_record.wrong_tags = wrong_tags_json
        feedback_record.feedback_notes = request.feedback_notes
        feedback_record.updated_at = datetime.utcnow()

        # Commit the changes
        repository.db.commit()
        repository.db.refresh(feedback_record)

        # Calculate average score
        average_score = (
            request.clarity_score
            + request.completeness_score
            + request.accuracy_score
            + request.actionability_score
            + request.scope_score
        ) / 5.0

        # Get feedback count for this user
        feedback_count = repository.get_feedback_count(user_id=user_id_str)

        # Generate improvement suggestions based on low scores
        improvement_suggestions = []
        if request.clarity_score < 3:
            improvement_suggestions.append(
                "Consider improving clarity by using more specific language and examples"
            )
        if request.completeness_score < 3:
            improvement_suggestions.append(
                "Consider adding more acceptance criteria or details to improve completeness"
            )
        if request.accuracy_score < 3:
            improvement_suggestions.append(
                "Consider reviewing the requirement to ensure accuracy of the generated story"
            )
        if request.actionability_score < 3:
            improvement_suggestions.append(
                "Consider making acceptance criteria more specific and testable"
            )
        if request.scope_score < 3:
            improvement_suggestions.append(
                "Consider adjusting the scope to be more focused or comprehensive"
            )

        # If no specific suggestions, provide general encouragement
        if not improvement_suggestions:
            improvement_suggestions.append(
                "Great feedback! Your input helps us improve the quality of generated user stories."
            )

        logger.info(
            "Feedback submitted successfully",
            extra={
                "context": {
                    "story_id": story_id,
                    "user_id": str(current_user.id),
                    "average_score": average_score,
                    "feedback_count": feedback_count,
                }
            },
        )

        return SubmitFeedbackResponse(
            message="Feedback submitted successfully. Thank you for helping us improve!",
            feedback_id=str(feedback_record.id),
            impact_metrics=ImpactMetrics(
                average_score=average_score,
                feedback_count=feedback_count,
                improvement_suggestions=improvement_suggestions,
            ),
        )

    except HTTPException:
        raise
    except Exception as e:
        import traceback

        logger.error(
            "Unexpected error submitting feedback",
            extra={
                "context": {
                    "error": str(e),
                    "error_type": type(e).__name__,
                    "traceback": traceback.format_exc(),
                    "story_id": story_id,
                    "user_id": str(current_user.id),
                }
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": f"An unexpected error occurred while submitting feedback: {str(e)}",
            },
        )



@router.post(
    "/{story_id}/refine",
    response_model=RefineUserStoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Refine user story based on feedback",
    description="Refine a user story based on user feedback scores, tags, and specific comments",
)
async def refine_user_story(
    story_id: str,
    request: RefineUserStoryRequest,
    current_user: User = Depends(current_active_user),
    repository: UserStoryRepository = Depends(get_user_story_repository),
    service: UserStoryGenerationService = Depends(get_user_story_generation_service),
) -> RefineUserStoryResponse:
    """Refine user story based on feedback.

    Args:
        story_id: User story ID
        request: Refinement request with feedback and comment
        current_user: Authenticated user (injected)
        repository: User story repository (injected)
        service: User story generation service (injected)

    Returns:
        Refined user story with score improvements and changes

    Raises:
        HTTPException: If story not found, user unauthorized, max iterations reached, or refinement fails
    """
    try:
        logger.info(
            "User story refinement requested",
            extra={
                "context": {
                    "story_id": story_id,
                    "user_id": str(current_user.id),
                    "average_feedback_score": (
                        request.clarity_score
                        + request.completeness_score
                        + request.accuracy_score
                        + request.actionability_score
                        + request.scope_score
                    )
                    / 5.0,
                }
            },
        )

        # Validate story_id is not empty
        if not story_id or len(story_id) == 0:
            logger.warning(
                "Empty story ID provided for refinement",
                extra={"context": {"story_id": story_id}},
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error_code": "INVALID_ID", "message": "Story ID cannot be empty"},
            )

        # Get story from repository
        result = repository.get_user_story_with_quality_score(story_id=story_id)

        if not result:
            logger.warning(
                "User story not found for refinement",
                extra={"context": {"story_id": story_id}},
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error_code": "NOT_FOUND", "message": "User story not found"},
            )

        feedback_record, quality_score = result

        # Check permission (user owns the story or has admin role)
        user_id_str = current_user.user_id if current_user.user_id else str(current_user.id)
        if feedback_record.user_id != user_id_str and "admin" not in current_user.roles:
            logger.warning(
                "Unauthorized refinement attempt",
                extra={
                    "context": {
                        "story_id": story_id,
                        "user_id": str(current_user.id),
                        "owner_id": str(feedback_record.user_id),
                    }
                },
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "error_code": "FORBIDDEN",
                    "message": "You do not have permission to refine this story",
                },
            )

        # Check refinement iteration count (max 3)
        current_iteration = getattr(feedback_record, "refinement_iteration", 0) or 0
        if current_iteration >= 3:
            logger.warning(
                "Maximum refinement iterations reached",
                extra={"context": {"story_id": story_id, "iteration": current_iteration}},
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "error_code": "MAX_ITERATIONS_REACHED",
                    "message": "Maximum refinement iterations (3) reached",
                },
            )

        # Import refinement service and schemas
        from services.user_stories.refinement_service import RefinementService
        from api.schemas.refinement_schemas import (
            RefineUserStoryResponse,
            ChangeSummary,
            ScoreImprovement,
        )

        refinement_service = RefinementService()

        # Parse user comment
        parsed_instructions = refinement_service.parse_refinement_comment(
            request.refinement_comment
        )

        # Build refinement prompt
        feedback_scores = {
            "clarity_score": request.clarity_score,
            "completeness_score": request.completeness_score,
            "accuracy_score": request.accuracy_score,
            "actionability_score": request.actionability_score,
            "scope_score": request.scope_score,
        }

        refinement_prompt = refinement_service.build_refinement_prompt(
            original_story=feedback_record.generated_user_story,
            user_comment=request.refinement_comment,
            parsed_instructions=parsed_instructions,
            feedback_scores=feedback_scores,
            requirement_text=feedback_record.requirement_text,
        )

        # Call LLM for refinement with timeout
        start_time = time.time()
        try:
            # Use the LLM service from the generation service
            llm_result = await asyncio.wait_for(
                service.llm_service.generate_from_prompt(
                    prompt=refinement_prompt,
                    temperature=0.7,  # Slightly lower for more focused refinement
                    max_tokens=2000,
                ),
                timeout=30.0,  # 30 second timeout
            )
            refined_story = llm_result["text"]
            token_count = llm_result.get("token_count", 0)
            cost_usd = llm_result.get("cost_usd", 0.0)

        except asyncio.TimeoutError:
            logger.error(
                "LLM refinement timeout",
                extra={"context": {"story_id": story_id, "timeout": 30.0}},
            )
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail={
                    "error_code": "TIMEOUT",
                    "message": "Refinement request timed out. Please try again.",
                },
            )
        except Exception as e:
            logger.error(
                "LLM refinement failed",
                extra={"context": {"story_id": story_id, "error": str(e)}},
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "error_code": "SERVICE_UNAVAILABLE",
                    "message": "Service temporarily unavailable. Please try again.",
                },
            )

        generation_time_ms = int((time.time() - start_time) * 1000)

        # Score the refined story
        refined_scores_dict = service.quality_service.score_user_story(refined_story)

        # Get original scores
        original_scores_dict = {
            "ears_compliance_score": float(quality_score.ears_compliance_score),
            "semantic_coherence_score": float(quality_score.semantic_coherence_score),
            "specificity_score": float(quality_score.specificity_score),
            "completeness_score": float(quality_score.completeness_score),
            "confidence_score": float(quality_score.confidence_score),
            "overall_quality_score": float(quality_score.overall_quality_score),
        }

        # Calculate score improvements
        score_improvements_list = refinement_service.calculate_score_improvements(
            original_scores=original_scores_dict,
            refined_scores=refined_scores_dict,
        )

        # Generate change summary
        changes_list = refinement_service.generate_change_summary(
            original_story=feedback_record.generated_user_story,
            refined_story=refined_story,
            parsed_instructions=parsed_instructions,
        )

        # Update the feedback record with refined story
        feedback_record.generated_user_story = refined_story
        feedback_record.refinement_iteration = current_iteration + 1
        feedback_record.updated_at = datetime.utcnow()

        # Update quality scores
        quality_score.ears_compliance_score = refined_scores_dict["ears_compliance_score"]
        quality_score.semantic_coherence_score = refined_scores_dict["semantic_coherence_score"]
        quality_score.specificity_score = refined_scores_dict["specificity_score"]
        quality_score.completeness_score = refined_scores_dict["completeness_score"]
        quality_score.confidence_score = refined_scores_dict["confidence_score"]
        quality_score.overall_quality_score = refined_scores_dict["overall_quality_score"]

        # Commit changes
        repository.db.commit()
        repository.db.refresh(feedback_record)
        repository.db.refresh(quality_score)

        # Log to MLFlow if available
        try:
            service.mlflow_service.log_refinement(
                story_id=story_id,
                original_scores=original_scores_dict,
                refined_scores=refined_scores_dict,
                user_comment=request.refinement_comment,
                parsed_instructions=parsed_instructions,
                token_count=token_count,
                cost_usd=cost_usd,
                generation_time_ms=generation_time_ms,
                refinement_iteration=current_iteration + 1,
            )
        except Exception as mlflow_error:
            logger.warning(
                "Failed to log refinement to MLFlow",
                extra={"context": {"error": str(mlflow_error)}},
            )

        logger.info(
            "User story refined successfully",
            extra={
                "context": {
                    "story_id": story_id,
                    "user_id": str(current_user.id),
                    "iteration": current_iteration + 1,
                    "original_score": original_scores_dict["overall_quality_score"],
                    "refined_score": refined_scores_dict["overall_quality_score"],
                    "improvement": refined_scores_dict["overall_quality_score"]
                    - original_scores_dict["overall_quality_score"],
                }
            },
        )

        return RefineUserStoryResponse(
            refined_story=refined_story,
            refined_scores=QualityScores(**refined_scores_dict),
            original_scores=QualityScores(**original_scores_dict),
            changes=[ChangeSummary(**change) for change in changes_list],
            score_improvements=[ScoreImprovement(**imp) for imp in score_improvements_list],
            refinement_iteration=current_iteration + 1,
            cost_usd=cost_usd,
        )

    except HTTPException:
        raise
    except Exception as e:
        import traceback

        logger.error(
            "Unexpected error refining user story",
            extra={
                "context": {
                    "error": str(e),
                    "error_type": type(e).__name__,
                    "traceback": traceback.format_exc(),
                    "story_id": story_id,
                    "user_id": str(current_user.id),
                }
            },
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": f"An unexpected error occurred while refining user story: {str(e)}",
            },
        )


