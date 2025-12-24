"""Feedback request and response schemas.

Single Responsibility: Define Pydantic models for feedback API validation.
"""

from typing import List, Optional

from pydantic import BaseModel, Field, validator


class SubmitFeedbackRequest(BaseModel):
    """Request model for submitting feedback on a user story.

    Attributes:
        clarity_score: Rating for clarity (1-5)
        completeness_score: Rating for completeness (1-5)
        accuracy_score: Rating for accuracy (1-5)
        actionability_score: Rating for actionability (1-5)
        scope_score: Rating for scope (1-5)
        missing_tags: List of tags for missing elements
        wrong_tags: List of tags for incorrect elements
        feedback_notes: Optional detailed feedback notes
    """

    clarity_score: int = Field(
        ...,
        ge=1,
        le=5,
        description="Clarity rating (1-5)",
    )
    completeness_score: int = Field(
        ...,
        ge=1,
        le=5,
        description="Completeness rating (1-5)",
    )
    accuracy_score: int = Field(
        ...,
        ge=1,
        le=5,
        description="Accuracy rating (1-5)",
    )
    actionability_score: int = Field(
        ...,
        ge=1,
        le=5,
        description="Actionability rating (1-5)",
    )
    scope_score: int = Field(
        ...,
        ge=1,
        le=5,
        description="Scope rating (1-5)",
    )
    missing_tags: Optional[List[str]] = Field(
        default=None,
        description="Tags for missing elements (e.g., 'error handling', 'edge cases')",
    )
    wrong_tags: Optional[List[str]] = Field(
        default=None,
        description="Tags for incorrect elements (e.g., 'too verbose', 'unclear role')",
    )
    feedback_notes: Optional[str] = Field(
        default=None,
        max_length=1000,
        description="Optional detailed feedback notes (max 1000 characters)",
    )

    @validator("missing_tags", "wrong_tags")
    @classmethod
    def validate_tags(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        """Validate and normalize tags.

        Args:
            v: List of tags

        Returns:
            Normalized list of tags or None

        Raises:
            ValueError: If validation fails
        """
        if v is None:
            return None
        
        # Remove empty strings and strip whitespace
        normalized = [tag.strip() for tag in v if tag and tag.strip()]
        
        # Limit to 10 tags
        if len(normalized) > 10:
            raise ValueError("Maximum 10 tags allowed")
        
        # Limit tag length to 50 characters
        for tag in normalized:
            if len(tag) > 50:
                raise ValueError("Tag length must not exceed 50 characters")
        
        return normalized if normalized else None

    @validator("feedback_notes")
    @classmethod
    def validate_feedback_notes(cls, v: Optional[str]) -> Optional[str]:
        """Validate and normalize feedback notes.

        Args:
            v: Feedback notes

        Returns:
            Normalized feedback notes or None
        """
        if v is None:
            return None
        
        v = v.strip()
        return v if v else None


class ImpactMetrics(BaseModel):
    """Impact metrics model."""

    average_score: float = Field(..., ge=0, le=5, description="Average feedback score")
    feedback_count: int = Field(..., ge=0, description="Total feedback count for this user")
    improvement_suggestions: List[str] = Field(
        default_factory=list,
        description="Suggested improvements based on feedback",
    )


class SubmitFeedbackResponse(BaseModel):
    """Response model for feedback submission."""

    message: str = Field(..., description="Confirmation message")
    feedback_id: str = Field(..., description="Feedback record ID")
    impact_metrics: ImpactMetrics = Field(..., description="Impact metrics")


class FeedbackListItem(BaseModel):
    """Feedback list item model."""

    id: str = Field(..., description="Feedback ID")
    user_story_id: str = Field(..., description="User story ID")
    clarity_score: int = Field(..., ge=1, le=5)
    completeness_score: int = Field(..., ge=1, le=5)
    accuracy_score: int = Field(..., ge=1, le=5)
    actionability_score: int = Field(..., ge=1, le=5)
    scope_score: int = Field(..., ge=1, le=5)
    average_score: float = Field(..., ge=0, le=5)
    missing_tags: Optional[List[str]] = None
    wrong_tags: Optional[List[str]] = None
    feedback_notes: Optional[str] = None
    created_at: str = Field(..., description="Creation timestamp")


class FeedbackListResponse(BaseModel):
    """Response model for feedback list."""

    items: List[FeedbackListItem] = Field(..., description="List of feedback records")
    total: int = Field(..., description="Total number of feedback records")
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Number of items per page")
    total_pages: int = Field(..., description="Total number of pages")
