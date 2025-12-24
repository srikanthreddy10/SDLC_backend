"""Unit tests for quality scoring service."""

import pytest
from services.user_stories.quality_scoring_service import QualityScoringService


class TestQualityScoringService:
    """Test suite for QualityScoringService."""

    @pytest.fixture
    def service(self):
        """Create a QualityScoringService instance."""
        return QualityScoringService()

    @pytest.fixture
    def good_user_story(self):
        """Sample high-quality user story."""
        return """
        As a product manager, I want to generate user stories from requirements, 
        so that I can save time and ensure consistency.
        
        Acceptance Criteria:
        1. WHEN a user submits a requirement via POST /api/user-stories/generate, 
           THE system SHALL call the LLM with a structured prompt and return a single user story in EARS format.
        2. WHEN the LLM generates a user story, THE system SHALL validate it for EARS compliance, 
           semantic coherence, and completeness before returning to user.
        3. WHEN validation fails, THE system SHALL retry up to 2 times with adjusted parameters 
           (reduced temperature by 0.1, increased max_tokens by 500) before returning error.
        4. IF generation fails after retries, THE system SHALL return a user-friendly error message 
           with error_id for support reference.
        """

    @pytest.fixture
    def poor_user_story(self):
        """Sample low-quality user story."""
        return """
        As a user, I want to do stuff quickly.
        
        The system should work well and be fast.
        """

    def test_score_good_user_story(self, service, good_user_story):
        """Test scoring a high-quality user story."""
        scores = service.score_user_story(good_user_story)
        
        # Check all required score fields are present
        assert "ears_compliance_score" in scores
        assert "semantic_coherence_score" in scores
        assert "specificity_score" in scores
        assert "completeness_score" in scores
        assert "confidence_score" in scores
        assert "overall_quality_score" in scores
        assert "needs_refinement" in scores
        
        # Check scores are in valid range (0-1)
        for key, value in scores.items():
            if key != "needs_refinement":
                assert 0.0 <= value <= 1.0, f"{key} score {value} out of range"
        
        # Good story should have decent scores (EARS compliance should be high)
        assert scores["ears_compliance_score"] >= 0.7, "EARS compliance should be high"
        assert scores["overall_quality_score"] >= 0.5, "Overall quality should be decent"
        # Note: needs_refinement is True if overall < 0.7, which is expected for this story

    def test_score_poor_user_story(self, service, poor_user_story):
        """Test scoring a low-quality user story."""
        scores = service.score_user_story(poor_user_story)
        
        # Check all required score fields are present
        assert "ears_compliance_score" in scores
        assert "semantic_coherence_score" in scores
        assert "specificity_score" in scores
        assert "completeness_score" in scores
        assert "confidence_score" in scores
        assert "overall_quality_score" in scores
        assert "needs_refinement" in scores
        
        # Poor story should have low scores
        assert scores["overall_quality_score"] < 0.7, "Overall quality should be low"
        assert scores["needs_refinement"] is True, "Poor story should need refinement"

    def test_should_refine(self, service):
        """Test refinement decision logic."""
        # High score - no refinement needed
        high_scores = {"overall_quality_score": 0.85}
        assert service.should_refine(high_scores) is False
        
        # Low score - refinement needed
        low_scores = {"overall_quality_score": 0.65}
        assert service.should_refine(low_scores) is True
        
        # Threshold score - refinement needed
        threshold_scores = {"overall_quality_score": 0.69}
        assert service.should_refine(threshold_scores) is True

    def test_get_refinement_suggestions(self, service):
        """Test refinement suggestion generation."""
        # Low EARS compliance
        scores = {
            "ears_compliance_score": 0.5,
            "semantic_coherence_score": 0.8,
            "specificity_score": 0.8,
            "completeness_score": 0.8,
        }
        suggestions = service.get_refinement_suggestions(scores)
        assert len(suggestions) > 0
        assert any("EARS" in s for s in suggestions)
        
        # Low specificity
        scores = {
            "ears_compliance_score": 0.8,
            "semantic_coherence_score": 0.8,
            "specificity_score": 0.5,
            "completeness_score": 0.8,
        }
        suggestions = service.get_refinement_suggestions(scores)
        assert len(suggestions) > 0
        assert any("specificity" in s.lower() for s in suggestions)
        
        # All scores good - no suggestions
        scores = {
            "ears_compliance_score": 0.9,
            "semantic_coherence_score": 0.9,
            "specificity_score": 0.9,
            "completeness_score": 0.9,
        }
        suggestions = service.get_refinement_suggestions(scores)
        assert len(suggestions) == 0

    def test_ears_compliance_detection(self, service):
        """Test EARS pattern detection."""
        # Story with EARS patterns
        ears_story = """
        WHEN a user clicks the login button, THE system SHALL authenticate the user.
        IF authentication fails, THEN THE system SHALL display an error message.
        """
        score = service._calculate_ears_compliance_score(ears_story)
        assert score >= 0.7, "EARS patterns should be detected"
        
        # Story without EARS patterns
        non_ears_story = """
        The user should be able to login.
        The system should show an error if login fails.
        """
        score = service._calculate_ears_compliance_score(non_ears_story)
        assert score < 0.7, "Non-EARS patterns should score lower"

    def test_vague_term_detection(self, service):
        """Test vague term detection."""
        # Text with vague terms
        vague_text = "The system should respond quickly and provide adequate performance."
        score = service._detect_vague_terms(vague_text)
        assert score < 1.0, "Vague terms should be penalized"
        
        # Text without vague terms
        specific_text = "The system SHALL respond within 500ms and provide 99.9% uptime."
        score = service._detect_vague_terms(specific_text)
        assert score >= 0.9, "Specific terms should score high"

    def test_measurable_criteria_detection(self, service):
        """Test measurable criteria detection."""
        # Text with measurable criteria
        measurable_text = """
        Response time < 500ms.
        Support 1000 concurrent users.
        Display red error message.
        HTTP status code 400.
        """
        score = service._detect_measurable_criteria(measurable_text)
        assert score >= 0.5, "Measurable criteria should be detected"
        
        # Text without measurable criteria
        vague_text = """
        Fast response time.
        Support many users.
        Show an error.
        """
        score = service._detect_measurable_criteria(vague_text)
        assert score < 0.5, "Vague criteria should score lower"

    def test_element_presence_detection(self, service):
        """Test user story element presence detection."""
        # Complete user story
        complete_story = """
        As a product manager, I want to generate user stories, so that I can save time.
        
        Acceptance Criteria:
        1. WHEN a user submits a requirement, THE system SHALL generate a user story.
        """
        score = service._check_element_presence(complete_story)
        assert score >= 0.75, "All elements should be detected"
        
        # Incomplete user story
        incomplete_story = "The system should generate user stories."
        score = service._check_element_presence(incomplete_story)
        assert score < 0.5, "Missing elements should score lower"

    def test_error_handling(self, service):
        """Test error handling for invalid input."""
        # Empty string
        scores = service.score_user_story("")
        assert scores["overall_quality_score"] >= 0.0
        assert scores["needs_refinement"] is True
        
        # Very short string
        scores = service.score_user_story("test")
        assert scores["overall_quality_score"] >= 0.0
        assert scores["needs_refinement"] is True

    def test_score_consistency(self, service, good_user_story):
        """Test that scoring is consistent across multiple calls."""
        scores1 = service.score_user_story(good_user_story)
        scores2 = service.score_user_story(good_user_story)
        
        # Scores should be identical for same input
        assert scores1["ears_compliance_score"] == scores2["ears_compliance_score"]
        assert scores1["overall_quality_score"] == scores2["overall_quality_score"]
        assert scores1["needs_refinement"] == scores2["needs_refinement"]
