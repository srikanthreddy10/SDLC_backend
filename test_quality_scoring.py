"""Test script for quality scoring service."""

import sys
import os

# Add the backend directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.user_stories.quality_scoring_service import QualityScoringService


def test_quality_scoring():
    """Test the quality scoring service with sample user stories."""
    
    service = QualityScoringService()
    
    # Test Case 1: High-quality user story with EARS compliance
    high_quality_story = """
    As a product manager, I want to generate user stories from requirements, so that I can save time and ensure consistency.
    
    Acceptance Criteria:
    1. WHEN a user submits a requirement via POST /api/user-stories/generate, THE system SHALL call the LLM with a structured prompt and return a single user story in EARS format within 5 seconds.
    2. WHEN the LLM generates a user story, THE system SHALL validate it for EARS compliance, semantic coherence, and completeness before returning to user.
    3. IF validation fails, THEN THE system SHALL retry up to 2 times with adjusted parameters (reduced temperature by 0.1, increased max_tokens by 500) before returning error.
    4. WHEN a user story is generated, THE system SHALL include metadata (requirement_id, model_version, prompt_version, generation_timestamp, confidence_score) in the response.
    5. IF generation fails after retries, THEN THE system SHALL return HTTP 503 with error message "Service temporarily unavailable" and error_id for support reference.
    """
    
    print("=" * 80)
    print("Test Case 1: High-Quality User Story")
    print("=" * 80)
    scores1 = service.score_user_story(high_quality_story)
    print(f"\nScores:")
    for key, value in scores1.items():
        print(f"  {key}: {value}")
    
    if scores1.get("needs_refinement"):
        print("\n⚠️  Story needs refinement")
        suggestions = service.get_refinement_suggestions(scores1)
        print("\nSuggestions:")
        for i, suggestion in enumerate(suggestions, 1):
            print(f"  {i}. {suggestion}")
    else:
        print("\n✅ Story quality is acceptable")
    
    # Test Case 2: Low-quality user story (vague, incomplete)
    low_quality_story = """
    As a user, I want to do something, so that it works better.
    
    The system should be fast and user-friendly.
    """
    
    print("\n" + "=" * 80)
    print("Test Case 2: Low-Quality User Story")
    print("=" * 80)
    scores2 = service.score_user_story(low_quality_story)
    print(f"\nScores:")
    for key, value in scores2.items():
        print(f"  {key}: {value}")
    
    if scores2.get("needs_refinement"):
        print("\n⚠️  Story needs refinement")
        suggestions = service.get_refinement_suggestions(scores2)
        print("\nSuggestions:")
        for i, suggestion in enumerate(suggestions, 1):
            print(f"  {i}. {suggestion}")
    else:
        print("\n✅ Story quality is acceptable")
    
    # Test Case 3: Medium-quality user story (some EARS, but vague terms)
    medium_quality_story = """
    As a developer, I want to authenticate users quickly, so that they can access the system.
    
    Acceptance Criteria:
    1. The system should allow users to login.
    2. WHEN a user enters valid credentials, THE system SHALL authenticate them.
    3. The response should be fast and adequate.
    """
    
    print("\n" + "=" * 80)
    print("Test Case 3: Medium-Quality User Story")
    print("=" * 80)
    scores3 = service.score_user_story(medium_quality_story)
    print(f"\nScores:")
    for key, value in scores3.items():
        print(f"  {key}: {value}")
    
    if scores3.get("needs_refinement"):
        print("\n⚠️  Story needs refinement")
        suggestions = service.get_refinement_suggestions(scores3)
        print("\nSuggestions:")
        for i, suggestion in enumerate(suggestions, 1):
            print(f"  {i}. {suggestion}")
    else:
        print("\n✅ Story quality is acceptable")
    
    print("\n" + "=" * 80)
    print("Test Summary")
    print("=" * 80)
    print(f"Test Case 1 (High Quality): Overall Score = {scores1['overall_quality_score']}")
    print(f"Test Case 2 (Low Quality): Overall Score = {scores2['overall_quality_score']}")
    print(f"Test Case 3 (Medium Quality): Overall Score = {scores3['overall_quality_score']}")
    print("\n✅ All tests completed successfully!")


if __name__ == "__main__":
    test_quality_scoring()
