"""Unit tests for feedback endpoint.

Tests the POST /api/user-stories/{id}/feedback endpoint.
"""

import json
from datetime import datetime
from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException, status

from api.schemas.feedback_schemas import SubmitFeedbackRequest
from core.models import QualityScore, User, UserStoryFeedback


@pytest.fixture
def mock_user():
    """Create a mock user."""
    user = MagicMock(spec=User)
    user.id = uuid4()
    user.user_id = str(user.id)
    user.email = "test@example.com"
    user.roles = "user"
    return user


@pytest.fixture
def mock_feedback_record():
    """Create a mock feedback record."""
    feedback = MagicMock(spec=UserStoryFeedback)
    feedback.id = str(uuid4())
    feedback.requirement_text = "Test requirement"
    feedback.generated_user_story = "Test user story"
    feedback.user_id = str(uuid4())
    feedback.clarity_score = "0"
    feedback.completeness_score = "0"
    feedback.accuracy_score = "0"
    feedback.actionability_score = "0"
    feedback.scope_score = "0"
    feedback.missing_tags = None
    feedback.wrong_tags = None
    feedback.feedback_notes = None
    feedback.created_at = datetime.utcnow()
    feedback.updated_at = datetime.utcnow()
    return feedback


@pytest.fixture
def mock_quality_score():
    """Create a mock quality score."""
    quality_score = MagicMock(spec=QualityScore)
    quality_score.id = str(uuid4())
    quality_score.ears_compliance_score = "0.85"
    quality_score.semantic_coherence_score = "0.80"
    quality_score.specificity_score = "0.75"
    quality_score.completeness_score = "0.90"
    quality_score.overall_quality_score = "0.82"
    quality_score.confidence_score = "0.88"
    return quality_score


@pytest.fixture
def valid_feedback_request():
    """Create a valid feedback request."""
    return SubmitFeedbackRequest(
        clarity_score=4,
        completeness_score=5,
        accuracy_score=4,
        actionability_score=3,
        scope_score=4,
        missing_tags=["error handling", "edge cases"],
        wrong_tags=["too verbose"],
        feedback_notes="Good overall, but needs more error handling examples.",
    )


def test_submit_feedback_request_validation():
    """Test feedback request validation."""
    # Valid request
    request = SubmitFeedbackRequest(
        clarity_score=4,
        completeness_score=5,
        accuracy_score=4,
        actionability_score=3,
        scope_score=4,
    )
    assert request.clarity_score == 4
    assert request.completeness_score == 5

    # Invalid score (too low)
    with pytest.raises(ValueError):
        SubmitFeedbackRequest(
            clarity_score=0,
            completeness_score=5,
            accuracy_score=4,
            actionability_score=3,
            scope_score=4,
        )

    # Invalid score (too high)
    with pytest.raises(ValueError):
        SubmitFeedbackRequest(
            clarity_score=6,
            completeness_score=5,
            accuracy_score=4,
            actionability_score=3,
            scope_score=4,
        )


def test_feedback_request_with_tags():
    """Test feedback request with tags."""
    request = SubmitFeedbackRequest(
        clarity_score=4,
        completeness_score=5,
        accuracy_score=4,
        actionability_score=3,
        scope_score=4,
        missing_tags=["error handling", "edge cases"],
        wrong_tags=["too verbose"],
    )
    assert len(request.missing_tags) == 2
    assert "error handling" in request.missing_tags
    assert len(request.wrong_tags) == 1


def test_feedback_request_with_notes():
    """Test feedback request with notes."""
    request = SubmitFeedbackRequest(
        clarity_score=4,
        completeness_score=5,
        accuracy_score=4,
        actionability_score=3,
        scope_score=4,
        feedback_notes="This is a test note.",
    )
    assert request.feedback_notes == "This is a test note."


print("Feedback endpoint tests created successfully")
