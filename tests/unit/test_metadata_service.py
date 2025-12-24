"""Unit tests for metadata service."""

import time
import pytest
from services.user_stories.metadata_service import MetadataService


class TestMetadataService:
    """Test suite for MetadataService."""

    @pytest.fixture
    def service(self):
        """Create a MetadataService instance."""
        return MetadataService()

    def test_build_requirement_metadata(self, service):
        """Test building requirement metadata (Requirement 4.1)."""
        metadata = service.build_requirement_metadata(
            domain="auth",
            complexity="medium",
            requirement_type="feature",
            priority="P1",
            team="backend-team",
        )
        
        assert metadata["domain"] == "auth"
        assert metadata["complexity"] == "medium"
        assert metadata["requirement_type"] == "feature"
        assert metadata["priority"] == "P1"
        assert metadata["team"] == "backend-team"

    def test_build_requirement_metadata_without_team(self, service):
        """Test building requirement metadata without optional team field."""
        metadata = service.build_requirement_metadata(
            domain="payment",
            complexity="complex",
            requirement_type="bug",
            priority="P0",
        )
        
        assert metadata["domain"] == "payment"
        assert metadata["complexity"] == "complex"
        assert metadata["requirement_type"] == "bug"
        assert metadata["priority"] == "P0"
        assert "team" not in metadata

    def test_build_generation_context(self, service):
        """Test building generation context (Requirement 4.2)."""
        start_time = time.time()
        time.sleep(0.1)  # Simulate generation time
        
        context = service.build_generation_context(
            model_version="mistral",
            provider="ollama",
            prompt_version="v1.1",
            temperature=0.7,
            max_tokens=2000,
            generation_start_time=start_time,
            confidence_score=0.85,
            top_p=0.9,
        )
        
        assert context["model_version"] == "mistral"
        assert context["provider"] == "ollama"
        assert context["prompt_version"] == "v1.1"
        assert context["temperature"] == 0.7
        assert context["max_tokens"] == 2000
        assert context["confidence_score"] == 0.85
        assert context["top_p"] == 0.9
        assert context["generation_time_ms"] >= 100  # At least 100ms
        assert "generation_timestamp" in context

    def test_build_generation_context_without_top_p(self, service):
        """Test building generation context without optional top_p."""
        start_time = time.time()
        
        context = service.build_generation_context(
            model_version="gpt-4",
            provider="openai",
            prompt_version="v1.0",
            temperature=0.5,
            max_tokens=1500,
            generation_start_time=start_time,
            confidence_score=0.75,
        )
        
        assert context["model_version"] == "gpt-4"
        assert context["provider"] == "openai"
        assert "top_p" not in context

    def test_build_user_context(self, service):
        """Test building user context (Requirement 4.3)."""
        context = service.build_user_context(
            user_id="user-123",
            user_role="PM",
            experience_level="senior",
            domain_expertise="high",
            feedback_count=15,
        )
        
        assert context["user_id"] == "user-123"
        assert context["user_role"] == "PM"
        assert context["experience_level"] == "senior"
        assert context["domain_expertise"] == "high"
        assert context["feedback_count"] == 15

    def test_build_user_context_minimal(self, service):
        """Test building user context with minimal fields."""
        context = service.build_user_context(
            user_id="user-456",
        )
        
        assert context["user_id"] == "user-456"
        assert context["feedback_count"] == 0
        assert "user_role" not in context
        assert "experience_level" not in context
        assert "domain_expertise" not in context

    def test_build_outcome_context(self, service):
        """Test building outcome context (Requirement 4.4)."""
        context = service.build_outcome_context(
            clarity_score=4,
            completeness_score=5,
            accuracy_score=4,
            actionability_score=3,
            scope_score=4,
            missing_tags=["error handling", "edge cases"],
            wrong_tags=["too verbose"],
            feedback_notes="Great story, but needs error handling criteria.",
        )
        
        assert context["clarity_score"] == 4
        assert context["completeness_score"] == 5
        assert context["accuracy_score"] == 4
        assert context["actionability_score"] == 3
        assert context["scope_score"] == 4
        assert context["missing_tags"] == ["error handling", "edge cases"]
        assert context["wrong_tags"] == ["too verbose"]
        assert context["feedback_notes"] == "Great story, but needs error handling criteria."
        assert "timestamp" in context

    def test_build_outcome_context_minimal(self, service):
        """Test building outcome context with minimal fields."""
        context = service.build_outcome_context()
        
        assert "timestamp" in context
        assert "clarity_score" not in context
        assert "missing_tags" not in context

    def test_build_complete_metadata(self, service):
        """Test building complete metadata combining all contexts."""
        requirement_metadata = {
            "domain": "auth",
            "complexity": "medium",
            "requirement_type": "feature",
            "priority": "P1",
        }
        
        generation_context = {
            "model_version": "mistral",
            "provider": "ollama",
            "prompt_version": "v1.1",
            "generation_time_ms": 3200,
        }
        
        user_context = {
            "user_id": "user-123",
            "user_role": "PM",
            "feedback_count": 10,
        }
        
        quality_scores = {
            "ears_compliance_score": 0.85,
            "overall_quality_score": 0.82,
        }
        
        complete = service.build_complete_metadata(
            requirement_metadata=requirement_metadata,
            generation_context=generation_context,
            user_context=user_context,
            quality_scores=quality_scores,
        )
        
        assert "requirement" in complete
        assert "generation" in complete
        assert "user" in complete
        assert "quality" in complete
        
        assert complete["requirement"]["domain"] == "auth"
        assert complete["generation"]["model_version"] == "mistral"
        assert complete["user"]["user_id"] == "user-123"
        assert complete["quality"]["overall_quality_score"] == 0.82

    def test_build_generation_metadata_legacy(self, service):
        """Test legacy build_generation_metadata method for backward compatibility."""
        start_time = time.time()
        time.sleep(0.05)
        
        metadata = service.build_generation_metadata(
            model_version="gpt-4",
            provider="openai",
            generation_start_time=start_time,
            domain="payment",
            complexity="complex",
            requirement_type="feature",
            priority="P0",
            prompt_version="v1.0",
            temperature=0.7,
            max_tokens=2000,
            confidence_score=0.88,
        )
        
        # Check all fields are present
        assert metadata["model_version"] == "gpt-4"
        assert metadata["provider"] == "openai"
        assert metadata["prompt_version"] == "v1.0"
        assert metadata["temperature"] == 0.7
        assert metadata["max_tokens"] == 2000
        assert metadata["confidence_score"] == 0.88
        assert metadata["domain"] == "payment"
        assert metadata["complexity"] == "complex"
        assert metadata["requirement_type"] == "feature"
        assert metadata["priority"] == "P0"
        assert metadata["generation_time_ms"] >= 50

    def test_build_response_metadata(self, service):
        """Test building response metadata."""
        user_story = "As a user, I want to login, so that I can access the system."
        
        quality_scores = {
            "ears_compliance_score": 0.75,
            "semantic_coherence_score": 0.80,
            "specificity_score": 0.70,
            "completeness_score": 0.85,
            "confidence_score": 0.78,
            "overall_quality_score": 0.77,
        }
        
        generation_metadata = {
            "model_version": "mistral",
            "prompt_version": "v1.1",
            "generation_time_ms": 2500,
        }
        
        response = service.build_response_metadata(
            user_story=user_story,
            quality_scores=quality_scores,
            generation_metadata=generation_metadata,
        )
        
        assert response["user_story"] == user_story
        assert response["quality_scores"] == quality_scores
        assert response["confidence_score"] == 0.78
        assert response["metadata"] == generation_metadata

    def test_metadata_types(self, service):
        """Test that metadata returns correct types."""
        # Requirement metadata
        req_meta = service.build_requirement_metadata(
            domain="auth",
            complexity="simple",
            requirement_type="feature",
            priority="P2",
        )
        assert isinstance(req_meta, dict)
        assert isinstance(req_meta["domain"], str)
        
        # Generation context
        gen_ctx = service.build_generation_context(
            model_version="gpt-4",
            provider="openai",
            prompt_version="v1.0",
            temperature=0.7,
            max_tokens=2000,
            generation_start_time=time.time(),
            confidence_score=0.85,
        )
        assert isinstance(gen_ctx, dict)
        assert isinstance(gen_ctx["temperature"], float)
        assert isinstance(gen_ctx["max_tokens"], int)
        assert isinstance(gen_ctx["generation_time_ms"], int)
        
        # User context
        user_ctx = service.build_user_context(
            user_id="user-123",
            feedback_count=5,
        )
        assert isinstance(user_ctx, dict)
        assert isinstance(user_ctx["feedback_count"], int)
        
        # Outcome context
        outcome_ctx = service.build_outcome_context(
            clarity_score=4,
            missing_tags=["test"],
        )
        assert isinstance(outcome_ctx, dict)
        assert isinstance(outcome_ctx["clarity_score"], int)
        assert isinstance(outcome_ctx["missing_tags"], list)
