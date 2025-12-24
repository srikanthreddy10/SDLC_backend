"""User story generation request and response schemas.

Single Responsibility: Define Pydantic models for API validation.
"""

from typing import List, Optional

from pydantic import BaseModel, Field, validator

from api.schemas.enums import ComplexityEnum, DomainEnum, PriorityEnum, RequirementTypeEnum


class GenerateUserStoryRequest(BaseModel):
    """Request model for user story generation.

    Attributes:
        requirement_text: The requirement text (10-500 characters)
        domain: Requirement domain (defaults to 'other' if not provided)
        complexity: Requirement complexity (defaults to 'medium' if not provided)
        type: Requirement type (defaults to 'feature' if not provided)
        priority: Requirement priority (defaults to 'P1' if not provided)
    """

    requirement_text: str = Field(
        ...,
        min_length=10,
        max_length=500,
        description="The requirement text (10-500 characters)",
    )
    domain: Optional[str] = Field(
        default=None,
        description="Requirement domain (auth, payment, reporting, user-management, analytics, other, or custom string). Defaults to 'other' if not provided.",
    )
    complexity: Optional[ComplexityEnum] = Field(
        default=None,
        description="Requirement complexity (simple, medium, complex). Defaults to 'medium' if not provided.",
    )
    type: Optional[RequirementTypeEnum] = Field(
        default=None,
        description="Requirement type (feature, bug, improvement). Defaults to 'feature' if not provided.",
    )
    priority: Optional[PriorityEnum] = Field(
        default=None,
        description="Requirement priority (P0, P1, P2). Defaults to 'P1' if not provided.",
    )

    @validator("requirement_text")
    @classmethod
    def validate_requirement_text(cls, v: str) -> str:
        """Validate and normalize requirement text.

        Args:
            v: Requirement text

        Returns:
            Normalized requirement text

        Raises:
            ValueError: If validation fails
        """
        v = v.strip()
        if not v:
            raise ValueError("Requirement text cannot be empty")
        return v

    @validator("domain", pre=True, always=True)
    @classmethod
    def set_domain_default(cls, v: Optional[str]) -> str:
        """Set default domain if not provided or validate custom domain.

        Args:
            v: Domain value

        Returns:
            Domain string (enum value or custom string)

        Raises:
            ValueError: If invalid domain provided
        """
        if v is None:
            return DomainEnum.default().value
        
        # Accept both enum values and custom strings
        if isinstance(v, str):
            v = v.strip()
            if v and len(v) <= 100:  # Allow custom domain strings up to 100 chars
                return v
        
        raise ValueError(f"Invalid domain: {v}")


    @validator("complexity", pre=True, always=True)
    @classmethod
    def set_complexity_default(cls, v: Optional[str]) -> ComplexityEnum:
        """Set default complexity if not provided.

        Args:
            v: Complexity value

        Returns:
            Complexity enum value or default

        Raises:
            ValueError: If invalid complexity provided
        """
        if v is None:
            return ComplexityEnum.default()
        return v

    @validator("type", pre=True, always=True)
    @classmethod
    def set_type_default(cls, v: Optional[str]) -> RequirementTypeEnum:
        """Set default type if not provided.

        Args:
            v: Type value

        Returns:
            Type enum value or default

        Raises:
            ValueError: If invalid type provided
        """
        if v is None:
            return RequirementTypeEnum.default()
        return v

    @validator("priority", pre=True, always=True)
    @classmethod
    def set_priority_default(cls, v: Optional[str]) -> PriorityEnum:
        """Set default priority if not provided.

        Args:
            v: Priority value

        Returns:
            Priority enum value or default

        Raises:
            ValueError: If invalid priority provided
        """
        if v is None:
            return PriorityEnum.default()
        return v

    def __init__(self, **data):
        """Initialize with default values for optional fields.
        
        This ensures all optional fields have default values,
        equivalent to Pydantic v2's model_post_init.
        """
        super().__init__(**data)
        
        # Ensure all optional fields have default values
        if self.domain is None:
            self.domain = DomainEnum.default()
        if self.complexity is None:
            self.complexity = ComplexityEnum.default()
        if self.type is None:
            self.type = RequirementTypeEnum.default()
        if self.priority is None:
            self.priority = PriorityEnum.default()


class QualityScores(BaseModel):
    """Quality scores model."""

    ears_compliance_score: float = Field(..., ge=0, le=1)
    semantic_coherence_score: float = Field(..., ge=0, le=1)
    specificity_score: float = Field(..., ge=0, le=1)
    completeness_score: float = Field(..., ge=0, le=1)
    confidence_score: float = Field(..., ge=0, le=1)
    overall_quality_score: float = Field(..., ge=0, le=1)


class GenerationMetadata(BaseModel):
    """Generation metadata model."""

    requirement_id: str = Field(..., description="Original requirement ID from input")
    user_story_id: str = Field(..., description="Generated user story ID for feedback and refinement")
    model_version: str
    prompt_version: str
    generation_timestamp: int
    generation_time_ms: int
    domain: str
    complexity: str
    requirement_type: str
    priority: str


class GenerateUserStoryResponse(BaseModel):
    """Response model for user story generation."""

    user_story: str = Field(..., description="Generated user story in EARS format")
    quality_scores: QualityScores = Field(..., description="Quality scoring breakdown")
    confidence_score: float = Field(..., ge=0, le=1, description="Model's confidence")
    metadata: GenerationMetadata = Field(..., description="Generation metadata")


class UserStoryListItem(BaseModel):
    """User story list item model."""

    id: str = Field(..., description="User story ID")
    requirement_text: str = Field(..., description="Original requirement text")
    generated_story: str = Field(..., description="Generated user story")
    quality_scores: QualityScores = Field(..., description="Quality scores")
    created_at: str = Field(..., description="Creation timestamp")
    updated_at: str = Field(..., description="Last update timestamp")


class UserStoryListResponse(BaseModel):
    """Response model for user story list."""

    items: List[UserStoryListItem] = Field(..., description="List of user stories")
    total: int = Field(..., description="Total number of user stories")
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Number of items per page")
    total_pages: int = Field(..., description="Total number of pages")


class RecentUserStoryItem(BaseModel):
    """Recent user story item model."""

    id: str = Field(..., description="User story ID")
    title: str = Field(..., description="Story title/summary")
    quality_score: float = Field(..., ge=0, le=1, description="Overall quality score")
    created_at: str = Field(..., description="Creation timestamp")


class RecentUserStoriesResponse(BaseModel):
    """Response model for recent user stories."""

    items: List[RecentUserStoryItem] = Field(..., description="List of recent user stories")


class UserStoryStatsResponse(BaseModel):
    """Response model for user story statistics."""

    total_stories: int = Field(..., description="Total number of stories by user")
    avg_quality_score: float = Field(..., ge=0, le=1, description="Average overall quality score")
    stories_this_week: int = Field(..., description="Stories created in last 7 days")
    feedback_provided: int = Field(..., description="Count of feedback submissions")


class UserStoryDetailResponse(BaseModel):
    """Response model for user story detail."""

    id: str = Field(..., description="User story ID")
    requirement_text: str = Field(..., description="Original requirement text")
    generated_story: str = Field(..., description="Generated user story")
    quality_scores: QualityScores = Field(..., description="Quality scores")
    metadata: GenerationMetadata = Field(..., description="Generation metadata")
    feedback: Optional[dict] = Field(None, description="User feedback if provided")
    created_at: str = Field(..., description="Creation timestamp")
    updated_at: str = Field(..., description="Last update timestamp")
