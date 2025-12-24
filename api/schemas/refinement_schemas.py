"""Refinement request and response schemas.

Single Responsibility: Define Pydantic models for refinement API validation.
"""

from typing import List, Optional

from pydantic import BaseModel, Field

from api.schemas.user_story_schemas import QualityScores


class RefineUserStoryRequest(BaseModel):
    """Request model for user story refinement.

    Attributes:
        clarity_score: Clarity rating (1-5)
        completeness_score: Completeness rating (1-5)
        accuracy_score: Accuracy rating (1-5)
        actionability_score: Actionability rating (1-5)
        scope_score: Scope rating (1-5)
        missing_tags: Tags for missing elements
        wrong_tags: Tags for incorrect elements
        refinement_comment: User's specific refinement instructions
    """

    clarity_score: int = Field(..., ge=1, le=5, description="Clarity rating (1-5)")
    completeness_score: int = Field(..., ge=1, le=5, description="Completeness rating (1-5)")
    accuracy_score: int = Field(..., ge=1, le=5, description="Accuracy rating (1-5)")
    actionability_score: int = Field(..., ge=1, le=5, description="Actionability rating (1-5)")
    scope_score: int = Field(..., ge=1, le=5, description="Scope rating (1-5)")
    missing_tags: Optional[List[str]] = Field(
        default=None,
        description="Tags for missing elements (e.g., 'error handling', 'edge cases')",
    )
    wrong_tags: Optional[List[str]] = Field(
        default=None,
        description="Tags for incorrect elements (e.g., 'too verbose', 'unclear role')",
    )
    refinement_comment: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="User's specific refinement instructions",
    )


class ChangeSummary(BaseModel):
    """Summary of changes made during refinement."""

    description: str = Field(..., description="Description of the change")
    category: str = Field(..., description="Category of change (e.g., 'error_handling', 'specificity')")


class ScoreImprovement(BaseModel):
    """Score improvement for a specific dimension."""

    dimension: str = Field(..., description="Quality dimension name")
    original_score: float = Field(..., ge=0, le=1, description="Original score")
    refined_score: float = Field(..., ge=0, le=1, description="Refined score")
    improvement_delta: float = Field(..., description="Improvement delta (can be negative)")


class RefineUserStoryResponse(BaseModel):
    """Response model for user story refinement.

    Attributes:
        refined_story: The refined user story text
        refined_scores: Quality scores for the refined story
        original_scores: Quality scores for the original story
        changes: List of changes made
        score_improvements: Score improvements by dimension
        refinement_iteration: Current refinement iteration (1-3)
        cost_usd: Cost of refinement in USD
    """

    refined_story: str = Field(..., description="The refined user story text")
    refined_scores: QualityScores = Field(..., description="Quality scores for refined story")
    original_scores: QualityScores = Field(..., description="Quality scores for original story")
    changes: List[ChangeSummary] = Field(..., description="List of changes made")
    score_improvements: List[ScoreImprovement] = Field(..., description="Score improvements by dimension")
    refinement_iteration: int = Field(..., ge=1, le=3, description="Current refinement iteration")
    cost_usd: float = Field(..., ge=0, description="Cost of refinement in USD")
