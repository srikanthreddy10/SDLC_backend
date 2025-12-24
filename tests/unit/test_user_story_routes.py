"""Tests for user story generation API routes."""

import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from main import app


class TestUserStoryRoutes:
    """Test user story generation routes."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)

    def test_generate_user_story_success(self, client):
        """Test successful user story generation."""
        mock_result = {
            "user_story": "As a user, I want to log in, so that I can access the system.\n\nAcceptance Criteria:\n1. WHEN a user enters valid credentials, THE system SHALL authenticate\n2. WHEN a user enters invalid credentials, THE system SHALL display error",
            "quality_scores": {
                "ears_compliance_score": 0.85,
                "semantic_coherence_score": 0.80,
                "specificity_score": 0.75,
                "completeness_score": 0.90,
                "confidence_score": 0.82,
                "overall_quality_score": 0.82,
            },
            "confidence_score": 0.82,
            "metadata": {
                "model_version": "gpt-4-turbo",
                "prompt_version": "user-story-prompt-v1",
                "generation_timestamp": 1234567890,
                "generation_time_ms": 2500,
                "domain": "auth",
                "complexity": "simple",
                "requirement_type": "feature",
                "priority": "P0",
            },
        }

        with patch(
            "services.user_stories.user_story_generation_service.UserStoryGenerationService.generate_user_story",
            new_callable=AsyncMock,
        ) as mock_generate:
            mock_generate.return_value = mock_result

            response = client.post(
                "/api/user-stories/generate",
                json={
                    "requirement_text": "Users need to log in with their credentials",
                    "domain": "auth",
                    "complexity": "simple",
                    "type": "feature",
                    "priority": "P0",
                },
            )

            assert response.status_code == 200
            data = response.json()

            # Verify response structure
            assert "user_story" in data
            assert "quality_scores" in data
            assert "confidence_score" in data
            assert "metadata" in data

            # Verify quality scores
            assert data["quality_scores"]["overall_quality_score"] == 0.82
            assert data["quality_scores"]["ears_compliance_score"] == 0.85

            # Verify metadata
            assert data["metadata"]["domain"] == "auth"
            assert data["metadata"]["complexity"] == "simple"

    def test_generate_user_story_invalid_requirement_text(self, client):
        """Test user story generation with invalid requirement text."""
        response = client.post(
            "/api/user-stories/generate",
            json={
                "requirement_text": "short",
                "domain": "auth",
                "complexity": "simple",
                "type": "feature",
                "priority": "P0",
            },
        )

        assert response.status_code == 422  # Validation error

    def test_generate_user_story_missing_field(self, client):
        """Test user story generation with missing required field."""
        response = client.post(
            "/api/user-stories/generate",
            json={
                "requirement_text": "This is a valid requirement text",
                "domain": "auth",
                "complexity": "simple",
                # Missing 'type' field
                "priority": "P0",
            },
        )

        assert response.status_code == 422  # Validation error

    def test_generate_user_story_invalid_domain(self, client):
        """Test user story generation with invalid domain."""
        with patch(
            "services.user_stories.user_story_generation_service.UserStoryGenerationService.generate_user_story",
            new_callable=AsyncMock,
        ) as mock_generate:
            from errors import ValidationError

            mock_generate.side_effect = ValidationError(
                message="Domain must be one of: auth, payment, reporting, user-management, analytics, other",
                details={"field": "domain"},
            )

            response = client.post(
                "/api/user-stories/generate",
                json={
                    "requirement_text": "This is a valid requirement text",
                    "domain": "invalid_domain",
                    "complexity": "simple",
                    "type": "feature",
                    "priority": "P0",
                },
            )

            assert response.status_code == 400  # Bad request

    def test_generate_user_story_generation_error(self, client):
        """Test user story generation with generation error."""
        with patch(
            "services.user_stories.user_story_generation_service.UserStoryGenerationService.generate_user_story",
            new_callable=AsyncMock,
        ) as mock_generate:
            from errors import GenerationError

            mock_generate.side_effect = GenerationError(
                message="Failed to generate user story",
                details={"error": "LLM service error"},
            )

            response = client.post(
                "/api/user-stories/generate",
                json={
                    "requirement_text": "This is a valid requirement text",
                    "domain": "auth",
                    "complexity": "simple",
                    "type": "feature",
                    "priority": "P0",
                },
            )

            assert response.status_code == 422  # Unprocessable entity

    def test_generate_user_story_all_domains(self, client):
        """Test user story generation with all valid domains."""
        valid_domains = ["auth", "payment", "reporting", "user-management", "analytics", "other"]

        mock_result = {
            "user_story": "As a user, I want to perform an action, so that I can achieve a goal.",
            "quality_scores": {
                "ears_compliance_score": 0.85,
                "semantic_coherence_score": 0.80,
                "specificity_score": 0.75,
                "completeness_score": 0.90,
                "confidence_score": 0.82,
                "overall_quality_score": 0.82,
            },
            "confidence_score": 0.82,
            "metadata": {
                "model_version": "gpt-4-turbo",
                "prompt_version": "user-story-prompt-v1",
                "generation_timestamp": 1234567890,
                "generation_time_ms": 2500,
                "domain": "auth",
                "complexity": "simple",
                "requirement_type": "feature",
                "priority": "P0",
            },
        }

        with patch(
            "services.user_stories.user_story_generation_service.UserStoryGenerationService.generate_user_story",
            new_callable=AsyncMock,
        ) as mock_generate:
            mock_generate.return_value = mock_result

            for domain in valid_domains:
                response = client.post(
                    "/api/user-stories/generate",
                    json={
                        "requirement_text": "This is a valid requirement text",
                        "domain": domain,
                        "complexity": "simple",
                        "type": "feature",
                        "priority": "P0",
                    },
                )

                assert response.status_code == 200, f"Failed for domain: {domain}"

    def test_generate_user_story_all_complexities(self, client):
        """Test user story generation with all valid complexities."""
        valid_complexities = ["simple", "medium", "complex"]

        mock_result = {
            "user_story": "As a user, I want to perform an action, so that I can achieve a goal.",
            "quality_scores": {
                "ears_compliance_score": 0.85,
                "semantic_coherence_score": 0.80,
                "specificity_score": 0.75,
                "completeness_score": 0.90,
                "confidence_score": 0.82,
                "overall_quality_score": 0.82,
            },
            "confidence_score": 0.82,
            "metadata": {
                "model_version": "gpt-4-turbo",
                "prompt_version": "user-story-prompt-v1",
                "generation_timestamp": 1234567890,
                "generation_time_ms": 2500,
                "domain": "auth",
                "complexity": "simple",
                "requirement_type": "feature",
                "priority": "P0",
            },
        }

        with patch(
            "services.user_stories.user_story_generation_service.UserStoryGenerationService.generate_user_story",
            new_callable=AsyncMock,
        ) as mock_generate:
            mock_generate.return_value = mock_result

            for complexity in valid_complexities:
                response = client.post(
                    "/api/user-stories/generate",
                    json={
                        "requirement_text": "This is a valid requirement text",
                        "domain": "auth",
                        "complexity": complexity,
                        "type": "feature",
                        "priority": "P0",
                    },
                )

                assert response.status_code == 200, f"Failed for complexity: {complexity}"

    def test_get_user_stories_returns_all_stories(self, client):
        """Test GET /api/user-stories returns all stories with pagination."""
        from core.models import UserStoryFeedback, QualityScore
        from datetime import datetime
        from uuid import uuid4

        # Mock repository response
        mock_feedback_1 = UserStoryFeedback(
            id=str(uuid4()),
            requirement_text="Test requirement 1",
            generated_user_story="As a user, I want feature 1",
            user_id=str(uuid4()),
            requirement_domain="auth",
            requirement_complexity="simple",
            requirement_type="feature",
            model_version="gpt-4",
            prompt_version="v1",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        mock_quality_1 = QualityScore(
            id=str(uuid4()),
            user_story_id=mock_feedback_1.id,
            ears_compliance_score="0.85",
            semantic_coherence_score="0.80",
            specificity_score="0.75",
            completeness_score="0.90",
            confidence_score="0.82",
            overall_quality_score="0.82",
            created_at=datetime.utcnow(),
        )

        mock_feedback_2 = UserStoryFeedback(
            id=str(uuid4()),
            requirement_text="Test requirement 2",
            generated_user_story="As a user, I want feature 2",
            user_id=str(uuid4()),
            requirement_domain="payment",
            requirement_complexity="medium",
            requirement_type="enhancement",
            model_version="gpt-4",
            prompt_version="v1",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        mock_quality_2 = QualityScore(
            id=str(uuid4()),
            user_story_id=mock_feedback_2.id,
            ears_compliance_score="0.90",
            semantic_coherence_score="0.85",
            specificity_score="0.80",
            completeness_score="0.95",
            confidence_score="0.87",
            overall_quality_score="0.87",
            created_at=datetime.utcnow(),
        )

        mock_results = [
            (mock_feedback_1, mock_quality_1),
            (mock_feedback_2, mock_quality_2),
        ]
        mock_total = 2

        with patch(
            "repositories.user_story_repository.UserStoryRepository.get_user_stories_with_filters"
        ) as mock_get:
            mock_get.return_value = (mock_results, mock_total)

            response = client.get("/api/user-stories")

            assert response.status_code == 200
            data = response.json()

            # Verify response structure
            assert "items" in data
            assert "total" in data
            assert "page" in data
            assert "page_size" in data
            assert "total_pages" in data

            # Verify data
            assert data["total"] == 2
            assert len(data["items"]) == 2
            assert data["page"] == 1
            assert data["page_size"] == 20
            assert data["total_pages"] == 1

            # Verify first item
            assert data["items"][0]["requirement_text"] == "Test requirement 1"
            assert data["items"][0]["quality_scores"]["overall_quality_score"] == 0.82

            # Verify second item
            assert data["items"][1]["requirement_text"] == "Test requirement 2"
            assert data["items"][1]["quality_scores"]["overall_quality_score"] == 0.87

    def test_get_user_stories_pagination_works(self, client):
        """Test GET /api/user-stories pagination works correctly."""
        from core.models import UserStoryFeedback, QualityScore
        from datetime import datetime
        from uuid import uuid4

        # Create mock data for page 2
        mock_results = []
        for i in range(5):
            feedback = UserStoryFeedback(
                id=str(uuid4()),
                requirement_text=f"Test requirement {i}",
                generated_user_story=f"As a user, I want feature {i}",
                user_id=str(uuid4()),
                requirement_domain="auth",
                requirement_complexity="simple",
                requirement_type="feature",
                model_version="gpt-4",
                prompt_version="v1",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            quality = QualityScore(
                id=str(uuid4()),
                user_story_id=feedback.id,
                ears_compliance_score="0.85",
                semantic_coherence_score="0.80",
                specificity_score="0.75",
                completeness_score="0.90",
                confidence_score="0.82",
                overall_quality_score="0.82",
                created_at=datetime.utcnow(),
            )
            mock_results.append((feedback, quality))

        mock_total = 25  # Total of 25 stories

        with patch(
            "repositories.user_story_repository.UserStoryRepository.get_user_stories_with_filters"
        ) as mock_get:
            mock_get.return_value = (mock_results, mock_total)

            # Request page 2 with page_size 5
            response = client.get("/api/user-stories?page=2&page_size=5")

            assert response.status_code == 200
            data = response.json()

            # Verify pagination
            assert data["total"] == 25
            assert len(data["items"]) == 5
            assert data["page"] == 2
            assert data["page_size"] == 5
            assert data["total_pages"] == 5

            # Verify repository was called with correct skip/limit
            mock_get.assert_called_once()
            call_kwargs = mock_get.call_args[1]
            assert call_kwargs["skip"] == 5  # (page 2 - 1) * page_size 5
            assert call_kwargs["limit"] == 5

    def test_get_user_stories_filtering_by_domain(self, client):
        """Test GET /api/user-stories filtering by domain works correctly."""
        from core.models import UserStoryFeedback, QualityScore
        from datetime import datetime
        from uuid import uuid4

        # Mock data filtered by domain
        mock_feedback = UserStoryFeedback(
            id=str(uuid4()),
            requirement_text="Auth requirement",
            generated_user_story="As a user, I want to authenticate",
            user_id=str(uuid4()),
            requirement_domain="auth",
            requirement_complexity="simple",
            requirement_type="feature",
            model_version="gpt-4",
            prompt_version="v1",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        mock_quality = QualityScore(
            id=str(uuid4()),
            user_story_id=mock_feedback.id,
            ears_compliance_score="0.85",
            semantic_coherence_score="0.80",
            specificity_score="0.75",
            completeness_score="0.90",
            confidence_score="0.82",
            overall_quality_score="0.82",
            created_at=datetime.utcnow(),
        )

        mock_results = [(mock_feedback, mock_quality)]
        mock_total = 1

        with patch(
            "repositories.user_story_repository.UserStoryRepository.get_user_stories_with_filters"
        ) as mock_get:
            mock_get.return_value = (mock_results, mock_total)

            # Request with domain filter
            response = client.get("/api/user-stories?domain=auth")

            assert response.status_code == 200
            data = response.json()

            # Verify filtering
            assert data["total"] == 1
            assert len(data["items"]) == 1
            assert data["items"][0]["requirement_text"] == "Auth requirement"

            # Verify repository was called with domain filter
            mock_get.assert_called_once()
            call_kwargs = mock_get.call_args[1]
            assert call_kwargs["domain"] == "auth"

    def test_get_user_stories_filtering_by_complexity(self, client):
        """Test GET /api/user-stories filtering by complexity works correctly."""
        from core.models import UserStoryFeedback, QualityScore
        from datetime import datetime
        from uuid import uuid4

        mock_feedback = UserStoryFeedback(
            id=str(uuid4()),
            requirement_text="Complex requirement",
            generated_user_story="As a user, I want complex feature",
            user_id=str(uuid4()),
            requirement_domain="auth",
            requirement_complexity="complex",
            requirement_type="feature",
            model_version="gpt-4",
            prompt_version="v1",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        mock_quality = QualityScore(
            id=str(uuid4()),
            user_story_id=mock_feedback.id,
            ears_compliance_score="0.85",
            semantic_coherence_score="0.80",
            specificity_score="0.75",
            completeness_score="0.90",
            confidence_score="0.82",
            overall_quality_score="0.82",
            created_at=datetime.utcnow(),
        )

        mock_results = [(mock_feedback, mock_quality)]
        mock_total = 1

        with patch(
            "repositories.user_story_repository.UserStoryRepository.get_user_stories_with_filters"
        ) as mock_get:
            mock_get.return_value = (mock_results, mock_total)

            # Request with complexity filter
            response = client.get("/api/user-stories?complexity=complex")

            assert response.status_code == 200
            data = response.json()

            # Verify filtering
            assert data["total"] == 1
            assert len(data["items"]) == 1

            # Verify repository was called with complexity filter
            mock_get.assert_called_once()
            call_kwargs = mock_get.call_args[1]
            assert call_kwargs["complexity"] == "complex"

    def test_get_user_stories_filtering_by_type(self, client):
        """Test GET /api/user-stories filtering by requirement type works correctly."""
        from core.models import UserStoryFeedback, QualityScore
        from datetime import datetime
        from uuid import uuid4

        mock_feedback = UserStoryFeedback(
            id=str(uuid4()),
            requirement_text="Enhancement requirement",
            generated_user_story="As a user, I want enhancement",
            user_id=str(uuid4()),
            requirement_domain="auth",
            requirement_complexity="simple",
            requirement_type="enhancement",
            model_version="gpt-4",
            prompt_version="v1",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        mock_quality = QualityScore(
            id=str(uuid4()),
            user_story_id=mock_feedback.id,
            ears_compliance_score="0.85",
            semantic_coherence_score="0.80",
            specificity_score="0.75",
            completeness_score="0.90",
            confidence_score="0.82",
            overall_quality_score="0.82",
            created_at=datetime.utcnow(),
        )

        mock_results = [(mock_feedback, mock_quality)]
        mock_total = 1

        with patch(
            "repositories.user_story_repository.UserStoryRepository.get_user_stories_with_filters"
        ) as mock_get:
            mock_get.return_value = (mock_results, mock_total)

            # Request with type filter
            response = client.get("/api/user-stories?type=enhancement")

            assert response.status_code == 200
            data = response.json()

            # Verify filtering
            assert data["total"] == 1
            assert len(data["items"]) == 1

            # Verify repository was called with type filter
            mock_get.assert_called_once()
            call_kwargs = mock_get.call_args[1]
            assert call_kwargs["requirement_type"] == "enhancement"

    def test_get_user_stories_multiple_filters(self, client):
        """Test GET /api/user-stories with multiple filters works correctly."""
        from core.models import UserStoryFeedback, QualityScore
        from datetime import datetime
        from uuid import uuid4

        mock_feedback = UserStoryFeedback(
            id=str(uuid4()),
            requirement_text="Filtered requirement",
            generated_user_story="As a user, I want filtered feature",
            user_id=str(uuid4()),
            requirement_domain="payment",
            requirement_complexity="medium",
            requirement_type="feature",
            model_version="gpt-4",
            prompt_version="v1",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        mock_quality = QualityScore(
            id=str(uuid4()),
            user_story_id=mock_feedback.id,
            ears_compliance_score="0.85",
            semantic_coherence_score="0.80",
            specificity_score="0.75",
            completeness_score="0.90",
            confidence_score="0.82",
            overall_quality_score="0.82",
            created_at=datetime.utcnow(),
        )

        mock_results = [(mock_feedback, mock_quality)]
        mock_total = 1

        with patch(
            "repositories.user_story_repository.UserStoryRepository.get_user_stories_with_filters"
        ) as mock_get:
            mock_get.return_value = (mock_results, mock_total)

            # Request with multiple filters
            response = client.get(
                "/api/user-stories?domain=payment&complexity=medium&type=feature"
            )

            assert response.status_code == 200
            data = response.json()

            # Verify filtering
            assert data["total"] == 1
            assert len(data["items"]) == 1

            # Verify repository was called with all filters
            mock_get.assert_called_once()
            call_kwargs = mock_get.call_args[1]
            assert call_kwargs["domain"] == "payment"
            assert call_kwargs["complexity"] == "medium"
            assert call_kwargs["requirement_type"] == "feature"

    def test_delete_user_story_success(self, client):
        """Test DELETE /api/user-stories/{story_id} successfully deletes a story."""
        from core.models import UserStoryFeedback, QualityScore
        from datetime import datetime
        from uuid import uuid4

        story_id = str(uuid4())
        user_id = str(uuid4())

        # Mock feedback and quality score
        mock_feedback = UserStoryFeedback(
            id=story_id,
            requirement_text="Test requirement",
            generated_user_story="As a user, I want to test",
            user_id=user_id,
            requirement_domain="auth",
            requirement_complexity="simple",
            requirement_type="feature",
            model_version="gpt-4",
            prompt_version="v1",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        mock_quality = QualityScore(
            id=str(uuid4()),
            user_story_id=story_id,
            ears_compliance_score="0.85",
            semantic_coherence_score="0.80",
            specificity_score="0.75",
            completeness_score="0.90",
            confidence_score="0.82",
            overall_quality_score="0.82",
            created_at=datetime.utcnow(),
        )

        with patch(
            "repositories.user_story_repository.UserStoryRepository.get_user_story_with_quality_score"
        ) as mock_get, patch(
            "repositories.user_story_repository.UserStoryRepository.delete_user_story"
        ) as mock_delete:
            mock_get.return_value = (mock_feedback, mock_quality)
            mock_delete.return_value = True

            response = client.delete(f"/api/user-stories/{story_id}")

            assert response.status_code == 204
            assert response.content == b""  # No content

            # Verify repository methods were called
            mock_get.assert_called_once_with(story_id=story_id)
            mock_delete.assert_called_once_with(story_id=story_id)

    def test_delete_user_story_not_found(self, client):
        """Test DELETE /api/user-stories/{story_id} returns 404 if story not found."""
        from uuid import uuid4

        story_id = str(uuid4())

        with patch(
            "repositories.user_story_repository.UserStoryRepository.get_user_story_with_quality_score"
        ) as mock_get:
            mock_get.return_value = None

            response = client.delete(f"/api/user-stories/{story_id}")

            assert response.status_code == 404
            data = response.json()
            assert data["detail"]["error_code"] == "NOT_FOUND"
            assert "not found" in data["detail"]["message"].lower()

    def test_delete_user_story_invalid_id(self, client):
        """Test DELETE /api/user-stories/{story_id} returns 400 for invalid UUID."""
        invalid_id = "not-a-uuid"

        response = client.delete(f"/api/user-stories/{invalid_id}")

        assert response.status_code == 400
        data = response.json()
        assert data["detail"]["error_code"] == "INVALID_ID"
        assert "invalid" in data["detail"]["message"].lower()

    def test_delete_user_story_unauthorized(self, client):
        """Test DELETE /api/user-stories/{story_id} returns 403 if user doesn't own story."""
        from core.models import UserStoryFeedback, QualityScore
        from datetime import datetime
        from uuid import uuid4

        story_id = str(uuid4())
        owner_id = str(uuid4())
        different_user_id = str(uuid4())

        # Mock feedback owned by different user
        mock_feedback = UserStoryFeedback(
            id=story_id,
            requirement_text="Test requirement",
            generated_user_story="As a user, I want to test",
            user_id=owner_id,  # Different from current user
            requirement_domain="auth",
            requirement_complexity="simple",
            requirement_type="feature",
            model_version="gpt-4",
            prompt_version="v1",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        mock_quality = QualityScore(
            id=str(uuid4()),
            user_story_id=story_id,
            ears_compliance_score="0.85",
            semantic_coherence_score="0.80",
            specificity_score="0.75",
            completeness_score="0.90",
            confidence_score="0.82",
            overall_quality_score="0.82",
            created_at=datetime.utcnow(),
        )

        with patch(
            "repositories.user_story_repository.UserStoryRepository.get_user_story_with_quality_score"
        ) as mock_get:
            mock_get.return_value = (mock_feedback, mock_quality)

            response = client.delete(f"/api/user-stories/{story_id}")

            assert response.status_code == 403
            data = response.json()
            assert data["detail"]["error_code"] == "FORBIDDEN"
            assert "permission" in data["detail"]["message"].lower()
