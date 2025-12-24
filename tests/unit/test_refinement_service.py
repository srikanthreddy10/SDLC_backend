"""Unit tests for refinement service.

Tests the smart comment parsing and refinement prompt generation.
"""

import pytest

from services.user_stories.refinement_service import RefinementService


class TestRefinementService:
    """Test suite for RefinementService."""

    @pytest.fixture
    def service(self):
        """Create refinement service instance."""
        return RefinementService()

    def test_parse_comment_specifics(self, service):
        """Test parsing comment requesting specifics."""
        comment = "Please add specific timeout values like 30 seconds"
        parsed = service.parse_refinement_comment(comment)
        
        assert parsed["add_specifics"] is True
        assert "add_specifics" in parsed["detected_patterns"]
        assert "30 seconds" in parsed["examples"]

    def test_parse_comment_scenarios(self, service):
        """Test parsing comment requesting error scenarios."""
        comment = "What happens when the user enters invalid data? Add error handling"
        parsed = service.parse_refinement_comment(comment)
        
        assert parsed["add_scenarios"] is True
        assert "add_scenarios" in parsed["detected_patterns"]

    def test_parse_comment_clarify(self, service):
        """Test parsing comment requesting clarification."""
        comment = "This is unclear and vague, please clarify what you mean"
        parsed = service.parse_refinement_comment(comment)
        
        assert parsed["clarify"] is True
        assert "clarify" in parsed["detected_patterns"]

    def test_parse_comment_concise(self, service):
        """Test parsing comment requesting conciseness."""
        comment = "This is too verbose and wordy, make it more concise"
        parsed = service.parse_refinement_comment(comment)
        
        assert parsed["make_concise"] is True
        assert "make_concise" in parsed["detected_patterns"]

    def test_parse_comment_detail(self, service):
        """Test parsing comment requesting more detail."""
        comment = "Too short, needs more detail and elaboration"
        parsed = service.parse_refinement_comment(comment)
        
        assert parsed["add_detail"] is True
        assert "add_detail" in parsed["detected_patterns"]

    def test_parse_comment_multiple_patterns(self, service):
        """Test parsing comment with multiple patterns."""
        comment = "Add specific timeout values like 5 seconds and include error handling for failures"
        parsed = service.parse_refinement_comment(comment)
        
        assert parsed["add_specifics"] is True
        assert parsed["add_scenarios"] is True
        assert len(parsed["detected_patterns"]) >= 2
        # Check that at least one example was extracted
        assert len(parsed["examples"]) > 0
        # Check that the example contains "5 seconds"
        assert any("5 seconds" in ex for ex in parsed["examples"])

    def test_build_refinement_prompt(self, service):
        """Test building refinement prompt."""
        original_story = "As a user, I want to login, so that I can access the system."
        user_comment = "Add specific timeout values like 30 seconds"
        parsed_instructions = {
            "add_specifics": True,
            "add_scenarios": False,
            "clarify": False,
            "make_concise": False,
            "add_detail": False,
            "examples": ["30 seconds"],
            "detected_patterns": ["add_specifics"],
        }
        feedback_scores = {
            "clarity_score": 3,
            "completeness_score": 2,
            "accuracy_score": 4,
            "actionability_score": 3,
            "scope_score": 4,
        }
        requirement_text = "Users need to login to the system"
        
        prompt = service.build_refinement_prompt(
            original_story=original_story,
            user_comment=user_comment,
            parsed_instructions=parsed_instructions,
            feedback_scores=feedback_scores,
            requirement_text=requirement_text,
        )
        
        assert "Original Requirement:" in prompt
        assert "Original User Story:" in prompt
        assert "User's Feedback Comment:" in prompt
        assert "ADD SPECIFIC VALUES" in prompt
        assert "30 seconds" in prompt
        assert requirement_text in prompt
        assert original_story in prompt
        assert user_comment in prompt

    def test_calculate_score_improvements(self, service):
        """Test calculating score improvements."""
        original_scores = {
            "ears_compliance_score": 0.6,
            "semantic_coherence_score": 0.7,
            "specificity_score": 0.5,
            "completeness_score": 0.8,
            "overall_quality_score": 0.65,
        }
        refined_scores = {
            "ears_compliance_score": 0.85,
            "semantic_coherence_score": 0.75,
            "specificity_score": 0.8,
            "completeness_score": 0.85,
            "overall_quality_score": 0.81,
        }
        
        improvements = service.calculate_score_improvements(
            original_scores=original_scores,
            refined_scores=refined_scores,
        )
        
        assert len(improvements) == 5
        
        # Check EARS improvement
        ears_imp = next(imp for imp in improvements if imp["dimension"] == "EARS Compliance")
        assert ears_imp["original_score"] == 0.6
        assert ears_imp["refined_score"] == 0.85
        assert ears_imp["improvement_delta"] == pytest.approx(0.25)
        
        # Check overall improvement
        overall_imp = next(imp for imp in improvements if imp["dimension"] == "Overall Quality")
        assert overall_imp["improvement_delta"] == pytest.approx(0.16)

    def test_generate_change_summary(self, service):
        """Test generating change summary."""
        original_story = "As a user, I want to login."
        refined_story = (
            "As a user, I want to login with a timeout of 30 seconds.\n\n"
            "Acceptance Criteria:\n"
            "1. WHEN user enters credentials, THE system SHALL authenticate within 30 seconds\n"
            "2. IF authentication fails, THE system SHALL return HTTP 401 error\n"
            "3. WHEN input is empty, THE system SHALL validate and reject"
        )
        parsed_instructions = {
            "add_specifics": True,
            "add_scenarios": True,
            "clarify": False,
            "make_concise": False,
            "add_detail": False,
            "examples": ["30 seconds"],
            "detected_patterns": ["add_specifics", "add_scenarios"],
        }
        
        changes = service.generate_change_summary(
            original_story=original_story,
            refined_story=refined_story,
            parsed_instructions=parsed_instructions,
        )
        
        assert len(changes) > 0
        
        # Check for added criteria
        criteria_change = next((c for c in changes if "criteria" in c["description"].lower()), None)
        assert criteria_change is not None
        
        # Check for numeric values
        numeric_change = next((c for c in changes if "numeric" in c["description"].lower()), None)
        assert numeric_change is not None
        
        # Check for error handling
        error_change = next((c for c in changes if "error" in c["description"].lower()), None)
        assert error_change is not None

    def test_parse_comment_extract_examples(self, service):
        """Test extracting examples from various formats."""
        test_cases = [
            ("Add timeout like 30 seconds", ["30 seconds"]),
            ("Use values such as 100ms or 5 minutes", ["100ms or 5 minutes"]),
            ("For example 500ms response time", ["500ms response time"]),
            ("e.g. HTTP 401 for unauthorized", ["http 401 for unauthorized"]),
        ]
        
        for comment, expected_examples in test_cases:
            parsed = service.parse_refinement_comment(comment)
            for expected in expected_examples:
                assert any(expected in ex for ex in parsed["examples"]), \
                    f"Expected '{expected}' in examples for comment: {comment}"

    def test_parse_comment_no_patterns(self, service):
        """Test parsing comment with no detectable patterns."""
        comment = "This looks good overall"
        parsed = service.parse_refinement_comment(comment)
        
        assert parsed["add_specifics"] is False
        assert parsed["add_scenarios"] is False
        assert parsed["clarify"] is False
        assert parsed["make_concise"] is False
        assert parsed["add_detail"] is False
        assert len(parsed["detected_patterns"]) == 0
