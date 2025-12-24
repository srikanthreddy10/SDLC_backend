#!/usr/bin/env python
"""Test script to verify the user story detail endpoint fix."""

import sys
import os
from datetime import datetime

# Add the backend directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Set up environment
os.environ.setdefault("DATABASE_URL", "sqlite:///./test.db")

from core.models import UserStoryFeedback, QualityScore
from api.schemas.user_story_schemas import (
    QualityScores,
    GenerationMetadata,
    UserStoryDetailResponse,
)

def test_metadata_building():
    """Test building metadata with None values."""
    print("Testing metadata building with None values...")
    
    # Simulate a feedback record with None values
    class MockFeedback:
        id = "test-id-123"
        requirement_text = "Test requirement"
        generated_user_story = "Test story"
        model_version = None  # This is nullable
        prompt_version = None  # This is nullable
        requirement_domain = None  # This is nullable
        requirement_complexity = None  # This is nullable
        requirement_type = None  # This is nullable
        created_at = datetime.utcnow()
        clarity_score = "0"
        completeness_score = "0"
        accuracy_score = "0"
        actionability_score = "0"
        scope_score = "0"
    
    class MockQualityScore:
        ears_compliance_score = "0.8"
        semantic_coherence_score = "0.85"
        specificity_score = "0.9"
        completeness_score = "0.75"
        confidence_score = "0.88"
        overall_quality_score = "0.84"
    
    feedback = MockFeedback()
    quality_score = MockQualityScore()
    
    try:
        # Test quality scores conversion
        quality_scores = QualityScores(
            ears_compliance_score=float(quality_score.ears_compliance_score or 0),
            semantic_coherence_score=float(quality_score.semantic_coherence_score or 0),
            specificity_score=float(quality_score.specificity_score or 0),
            completeness_score=float(quality_score.completeness_score or 0),
            confidence_score=float(quality_score.confidence_score or 0),
            overall_quality_score=float(quality_score.overall_quality_score or 0),
        )
        print("✅ Quality scores conversion successful")
        print(f"   Overall score: {quality_scores.overall_quality_score}")
        
        # Test metadata building with None values
        metadata = GenerationMetadata(
            requirement_id=str(feedback.id),
            user_story_id=str(feedback.id),
            model_version=feedback.model_version or "unknown",
            prompt_version=feedback.prompt_version or "unknown",
            generation_timestamp=int(feedback.created_at.timestamp()),
            generation_time_ms=0,
            domain=feedback.requirement_domain or "unknown",
            complexity=feedback.requirement_complexity or "unknown",
            requirement_type=feedback.requirement_type or "unknown",
            priority="P1",
        )
        print("✅ Metadata building successful")
        print(f"   Model version: {metadata.model_version}")
        print(f"   Domain: {metadata.domain}")
        
        # Test full response building
        response = UserStoryDetailResponse(
            id=str(feedback.id),
            requirement_text=feedback.requirement_text,
            generated_story=feedback.generated_user_story,
            quality_scores=quality_scores,
            metadata=metadata,
            feedback=None,
            created_at=feedback.created_at.isoformat(),
            updated_at=feedback.created_at.isoformat(),
        )
        print("✅ Full response building successful")
        print(f"   Response ID: {response.id}")
        
        print("\n✅ All tests passed!")
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {str(e)}")
        print(f"   Error type: {type(e).__name__}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_metadata_building()
    sys.exit(0 if success else 1)
