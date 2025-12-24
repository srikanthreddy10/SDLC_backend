"""Tests for user story generation service."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from errors import ValidationError, GenerationError
from services.user_stories.user_story_generation_service import UserStoryGenerationService
from services.user_stories.quality_scoring_service import QualityScoringService


class TestUserStoryGenerationService:
    """Test user story generation service."""

    @pytest.fixture
    def service(self):
        """Create service instance."""
        return UserStoryGenerationService()

    def test_validate_input_valid(self, service):
        """Test input validation with valid input."""
        # Should not raise
        service._validate_input(
            requirement_text="This is a valid requirement text that is long enough",
            domain="auth",
            complexity="simple",
            requirement_type="feature",
            priority="P0",
        )

    def test_validate_input_requirement_text_too_short(self, service):
        """Test input validation with requirement text too short."""
        with pytest.raises(ValidationError) as exc_info:
            service._validate_input(
                requirement_text="short",
                domain="auth",
                complexity="simple",
                requirement_type="feature",
                priority="P0",
            )
        assert "10 and 500 characters" in str(exc_info.value)

    def test_validate_input_requirement_text_too_long(self, service):
        """Test input validation with requirement text too long."""
        with pytest.raises(ValidationError) as exc_info:
            service._validate_input(
                requirement_text="x" * 501,
                domain="auth",
                complexity="simple",
                requirement_type="feature",
                priority="P0",
            )
        assert "10 and 500 characters" in str(exc_info.value)

    def test_validate_input_invalid_domain(self, service):
        """Test input validation with invalid domain."""
        with pytest.raises(ValidationError) as exc_info:
            service._validate_input(
                requirement_text="This is a valid requirement text",
                domain="invalid_domain",
                complexity="simple",
                requirement_type="feature",
                priority="P0",
            )
        assert "Domain must be one of" in str(exc_info.value)

    def test_validate_input_invalid_complexity(self, service):
        """Test input validation with invalid complexity."""
        with pytest.raises(ValidationError) as exc_info:
            service._validate_input(
                requirement_text="This is a valid requirement text",
                domain="auth",
                complexity="invalid",
                requirement_type="feature",
                priority="P0",
            )
        assert "Complexity must be one of" in str(exc_info.value)

    def test_validate_input_invalid_type(self, service):
        """Test input validation with invalid type."""
        with pytest.raises(ValidationError) as exc_info:
            service._validate_input(
                requirement_text="This is a valid requirement text",
                domain="auth",
                complexity="simple",
                requirement_type="invalid",
                priority="P0",
            )
        assert "Type must be one of" in str(exc_info.value)

    def test_validate_input_invalid_priority(self, service):
        """Test input validation with invalid priority."""
        with pytest.raises(ValidationError) as exc_info:
            service._validate_input(
                requirement_text="This is a valid requirement text",
                domain="auth",
                complexity="simple",
                requirement_type="feature",
                priority="P3",
            )
        assert "Priority must be one of" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_generate_user_story_success(self, service):
        """Test successful user story generation."""
        # Mock the LLM service
        mock_llm_result = {
            "user_story": "As a user, I want to log in, so that I can access the system.",
            "model": "gpt-4-turbo",
            "provider": "openai",
            "temperature": 0.7,
            "max_tokens": 2000,
        }

        with patch.object(service.llm_service, "generate_user_story", new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = mock_llm_result

            result = await service.generate_user_story(
                requirement_text="Users need to log in with their credentials",
                domain="auth",
                complexity="simple",
                requirement_type="feature",
                priority="P0",
            )

            # Verify result structure
            assert "user_story" in result
            assert "quality_scores" in result
            assert "confidence_score" in result
            assert "metadata" in result

            # Verify quality scores
            assert "ears_compliance_score" in result["quality_scores"]
            assert "semantic_coherence_score" in result["quality_scores"]
            assert "specificity_score" in result["quality_scores"]
            assert "completeness_score" in result["quality_scores"]
            assert "overall_quality_score" in result["quality_scores"]

            # Verify metadata
            assert result["metadata"]["domain"] == "auth"
            assert result["metadata"]["complexity"] == "simple"
            assert result["metadata"]["requirement_type"] == "feature"
            assert result["metadata"]["priority"] == "P0"

    @pytest.mark.asyncio
    async def test_generate_user_story_validation_error(self, service):
        """Test user story generation with validation error."""
        with pytest.raises(ValidationError):
            await service.generate_user_story(
                requirement_text="short",
                domain="auth",
                complexity="simple",
                requirement_type="feature",
                priority="P0",
            )

    @pytest.mark.asyncio
    async def test_generate_user_story_llm_error(self, service):
        """Test user story generation with LLM error."""
        with patch.object(service.llm_service, "generate_user_story", new_callable=AsyncMock) as mock_llm:
            mock_llm.side_effect = GenerationError("LLM failed")

            with pytest.raises(GenerationError):
                await service.generate_user_story(
                    requirement_text="Users need to log in with their credentials",
                    domain="auth",
                    complexity="simple",
                    requirement_type="feature",
                    priority="P0",
                )

    @pytest.mark.asyncio
    async def test_persist_generation_result_catches_exceptions(self, service):
        """Test that _persist_generation_result catches exceptions and doesn't raise."""
        from uuid import uuid4
        from unittest.mock import MagicMock

        # Create a mock database session that raises an exception
        mock_db = MagicMock()
        mock_db.commit.side_effect = Exception("Database error")

        user_id = uuid4()

        # This should not raise an exception
        service._persist_generation_result(
            db=mock_db,
            requirement_text="Test requirement",
            user_story="As a user, I want to test",
            quality_scores={
                "ears_compliance_score": 0.8,
                "semantic_coherence_score": 0.9,
                "specificity_score": 0.7,
                "completeness_score": 0.8,
                "confidence_score": 0.85,
                "overall_quality_score": 0.8,
            },
            user_id=user_id,
            domain="auth",
            complexity="simple",
            requirement_type="feature",
            model_version="gpt-4",
        )

        # Verify rollback was called
        mock_db.rollback.assert_called_once()

    @pytest.mark.asyncio
    async def test_generate_user_story_succeeds_despite_persistence_failure(self, service):
        """Test that generation succeeds even if persistence fails."""
        from uuid import uuid4
        from unittest.mock import MagicMock

        # Mock the LLM service
        mock_llm_result = {
            "user_story": "As a user, I want to log in, so that I can access the system.",
            "model": "gpt-4-turbo",
            "provider": "openai",
            "temperature": 0.7,
            "max_tokens": 2000,
        }

        # Create a mock database session that raises an exception
        mock_db = MagicMock()
        mock_db.commit.side_effect = Exception("Database error")

        user_id = uuid4()

        with patch.object(service.llm_service, "generate_user_story", new_callable=AsyncMock) as mock_llm:
            mock_llm.return_value = mock_llm_result

            # This should succeed despite persistence failure
            result = await service.generate_user_story(
                requirement_text="Users need to log in with their credentials",
                domain="auth",
                complexity="simple",
                requirement_type="feature",
                priority="P0",
                user_id=user_id,
                db=mock_db,
            )

            # Verify result is returned
            assert "user_story" in result
            assert "quality_scores" in result
            assert result["user_story"] == "As a user, I want to log in, so that I can access the system."


class TestQualityScoringService:
    """Test quality scoring service."""

    @pytest.fixture
    def service(self):
        """Create service instance."""
        return QualityScoringService()

    def test_score_user_story_valid(self, service):
        """Test scoring a valid user story."""
        user_story = """As a user, I want to log in with my credentials, so that I can access the system.

Acceptance Criteria:
1. WHEN a user enters valid credentials, THE system SHALL authenticate the user
2. WHEN a user enters invalid credentials, THE system SHALL display an error message
3. WHEN a user clicks logout, THE system SHALL clear the session"""

        scores = service.score_user_story(user_story)

        # Verify all scores are present
        assert "ears_compliance_score" in scores
        assert "semantic_coherence_score" in scores
        assert "specificity_score" in scores
        assert "completeness_score" in scores
        assert "confidence_score" in scores
        assert "overall_quality_score" in scores

        # Verify scores are in valid range
        for key, value in scores.items():
            assert 0 <= value <= 1, f"{key} score {value} is out of range"

    def test_score_user_story_with_vague_terms(self, service):
        """Test scoring a user story with vague terms."""
        user_story = """As a user, I want to quickly log in, so that I can access the system.

Acceptance Criteria:
1. WHEN a user enters credentials, THE system SHALL authenticate quickly
2. WHEN a user enters invalid credentials, THE system SHALL display an error
3. WHEN a user clicks logout, THE system SHALL clear the session"""

        scores = service.score_user_story(user_story)

        # EARS score should be lower due to vague terms
        assert scores["ears_compliance_score"] < 1.0

    def test_score_user_story_missing_elements(self, service):
        """Test scoring a user story missing required elements."""
        user_story = "This is just a simple requirement without proper structure"

        scores = service.score_user_story(user_story)

        # Completeness score should be lower
        assert scores["completeness_score"] < 0.7

    def test_calculate_ears_compliance_score(self, service):
        """Test EARS compliance score calculation."""
        # Valid EARS pattern
        user_story_valid = "WHEN a user logs in, THE system SHALL authenticate the user"
        score_valid = service._calculate_ears_compliance_score(user_story_valid)
        assert score_valid > 0.5

        # Invalid EARS pattern
        user_story_invalid = "The user logs in and the system authenticates"
        score_invalid = service._calculate_ears_compliance_score(user_story_invalid)
        assert score_invalid < 0.5

    def test_calculate_semantic_coherence_score(self, service):
        """Test semantic coherence score calculation."""
        # Coherent text
        coherent = "The user logs in. The system authenticates. The session is created."
        score_coherent = service._calculate_semantic_coherence_score(coherent)
        assert score_coherent > 0.5

    def test_calculate_specificity_score(self, service):
        """Test specificity score calculation."""
        # Specific with measurable criteria
        specific = "Response time < 500ms. Display red error message."
        score_specific = service._calculate_specificity_score(specific)
        assert score_specific > 0.5

        # Vague criteria
        vague = "The system should work well and be fast"
        score_vague = service._calculate_specificity_score(vague)
        assert score_vague < 0.7

    def test_calculate_completeness_score(self, service):
        """Test completeness score calculation."""
        # Complete user story
        complete = """As a user, I want to log in, so that I can access the system.
1. WHEN a user enters credentials, THE system SHALL authenticate
2. WHEN authentication fails, THE system SHALL display error
3. WHEN authentication succeeds, THE system SHALL create session"""
        score_complete = service._calculate_completeness_score(complete)
        assert score_complete > 0.6

        # Incomplete user story
        incomplete = "Log in"
        score_incomplete = service._calculate_completeness_score(incomplete)
        assert score_incomplete < 0.5
