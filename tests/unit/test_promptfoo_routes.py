"""
Tests for PromptFoo API routes.

Tests:
- Triggering PromptFoo jobs via API
- Retrieving quality score history
- Getting golden test sets
- Getting regression threshold
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
from fastapi.testclient import TestClient

from main import app
from promptfoo_service import PromptFooJobResult, PromptFooResult


@pytest.fixture
def client():
    """Create a test client"""
    return TestClient(app)


@pytest.fixture
def mock_current_user():
    """Create a mock current user"""
    user = Mock()
    user.user_id = "test-user-id"
    user.email = "test@example.com"
    user.roles = ["user"]
    return user


@pytest.fixture
def mock_admin_user():
    """Create a mock admin user"""
    user = Mock()
    user.user_id = "admin-user-id"
    user.email = "admin@example.com"
    user.roles = ["admin"]
    return user


class TestTriggerPromptFooJob:
    """Tests for triggering PromptFoo jobs"""

    @patch("promptfoo_routes.get_current_user")
    @patch("promptfoo_routes.get_admin_user")
    @patch("promptfoo_routes.get_db")
    @patch("promptfoo_routes.PromptFooService")
    @patch("promptfoo_routes.EmailService")
    def test_trigger_promptfoo_job_success(
        self,
        mock_email_service,
        mock_promptfoo_service,
        mock_get_db,
        mock_get_admin_user,
        mock_get_current_user,
        client,
        mock_current_user,
        mock_admin_user,
    ):
        """Test successfully triggering a PromptFoo job"""
        # Setup mocks
        mock_get_current_user.return_value = mock_current_user
        mock_get_admin_user.return_value = mock_admin_user
        mock_get_db.return_value = Mock()

        # Mock job result
        job_result = PromptFooJobResult(
            job_id="test-job-id",
            phase=1,
            prompt_version=1,
            total_tests=3,
            passed_tests=3,
            failed_tests=0,
            average_similarity=0.92,
            regression_detected=False,
            results=[
                PromptFooResult(
                    test_case_index=0,
                    feature_name="Feature 1",
                    expected_output="Output 1",
                    actual_output="Generated output 1",
                    similarity_score=0.95,
                    passed=True,
                ),
                PromptFooResult(
                    test_case_index=1,
                    feature_name="Feature 2",
                    expected_output="Output 2",
                    actual_output="Generated output 2",
                    similarity_score=0.90,
                    passed=True,
                ),
                PromptFooResult(
                    test_case_index=2,
                    feature_name="Feature 3",
                    expected_output="Output 3",
                    actual_output="Generated output 3",
                    similarity_score=0.91,
                    passed=True,
                ),
            ],
            created_at=datetime.utcnow(),
        )

        mock_service_instance = Mock()
        mock_service_instance.trigger_promptfoo_job.return_value = job_result
        mock_promptfoo_service.return_value = mock_service_instance

        # Make request
        response = client.post(
            "/api/promptfoo/jobs",
            json={
                "phase": 1,
                "model": "gpt-3.5-turbo",
            },
        )

        # Verify response
        assert response.status_code == 201
        data = response.json()
        assert data["job_id"] == "test-job-id"
        assert data["phase"] == 1
        assert data["average_similarity"] == 0.92
        assert data["regression_detected"] is False
        assert len(data["results"]) == 3

    @patch("promptfoo_routes.get_current_user")
    @patch("promptfoo_routes.get_admin_user")
    @patch("promptfoo_routes.get_db")
    @patch("promptfoo_routes.PromptFooService")
    @patch("promptfoo_routes.EmailService")
    def test_trigger_promptfoo_job_with_regression(
        self,
        mock_email_service,
        mock_promptfoo_service,
        mock_get_db,
        mock_get_admin_user,
        mock_get_current_user,
        client,
        mock_current_user,
        mock_admin_user,
    ):
        """Test PromptFoo job with regression detected"""
        # Setup mocks
        mock_get_current_user.return_value = mock_current_user
        mock_get_admin_user.return_value = mock_admin_user
        mock_get_db.return_value = Mock()

        # Mock job result with regression
        job_result = PromptFooJobResult(
            job_id="test-job-id",
            phase=1,
            prompt_version=1,
            total_tests=2,
            passed_tests=1,
            failed_tests=1,
            average_similarity=0.70,
            regression_detected=True,
            results=[
                PromptFooResult(
                    test_case_index=0,
                    feature_name="Feature 1",
                    expected_output="Output 1",
                    actual_output="Generated output 1",
                    similarity_score=0.95,
                    passed=True,
                ),
                PromptFooResult(
                    test_case_index=1,
                    feature_name="Feature 2",
                    expected_output="Output 2",
                    actual_output="Generated output 2",
                    similarity_score=0.45,
                    passed=False,
                ),
            ],
            created_at=datetime.utcnow(),
        )

        mock_service_instance = Mock()
        mock_service_instance.trigger_promptfoo_job.return_value = job_result
        mock_promptfoo_service.return_value = mock_service_instance

        # Make request
        response = client.post(
            "/api/promptfoo/jobs",
            json={
                "phase": 1,
                "model": "gpt-3.5-turbo",
            },
        )

        # Verify response
        assert response.status_code == 201
        data = response.json()
        assert data["regression_detected"] is True
        assert data["average_similarity"] == 0.70
        assert data["failed_tests"] == 1

    @patch("promptfoo_routes.get_current_user")
    @patch("promptfoo_routes.get_admin_user")
    @patch("promptfoo_routes.get_db")
    def test_trigger_promptfoo_job_unauthorized(
        self,
        mock_get_db,
        mock_get_admin_user,
        mock_get_current_user,
        client,
        mock_current_user,
    ):
        """Test triggering PromptFoo job without admin role"""
        # Setup mocks - admin check fails
        mock_get_current_user.return_value = mock_current_user
        mock_get_admin_user.side_effect = Exception("Not admin")
        mock_get_db.return_value = Mock()

        # Make request
        response = client.post(
            "/api/promptfoo/jobs",
            json={
                "phase": 1,
                "model": "gpt-3.5-turbo",
            },
        )

        # Verify response
        assert response.status_code in [401, 403, 500]


class TestGetQualityHistory:
    """Tests for retrieving quality score history"""

    @patch("promptfoo_routes.get_current_user")
    @patch("promptfoo_routes.get_db")
    @patch("promptfoo_routes.PromptFooService")
    def test_get_quality_history_success(
        self,
        mock_promptfoo_service,
        mock_get_db,
        mock_get_current_user,
        client,
        mock_current_user,
    ):
        """Test successfully retrieving quality history"""
        # Setup mocks
        mock_get_current_user.return_value = mock_current_user
        mock_get_db.return_value = Mock()

        # Mock history
        history = [
            {
                "version": 2,
                "quality_score": 0.90,
                "created_at": "2024-01-02T00:00:00",
                "created_by": "user2",
            },
            {
                "version": 1,
                "quality_score": 0.85,
                "created_at": "2024-01-01T00:00:00",
                "created_by": "user1",
            },
        ]

        mock_service_instance = Mock()
        mock_service_instance.get_prompt_quality_history.return_value = history
        mock_promptfoo_service.return_value = mock_service_instance

        # Make request
        response = client.get("/api/promptfoo/quality-history/1")

        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert data["phase"] == 1
        assert len(data["history"]) == 2
        assert data["current_score"] == 0.90
        assert data["regression_threshold"] == 0.85

    @patch("promptfoo_routes.get_current_user")
    @patch("promptfoo_routes.get_db")
    @patch("promptfoo_routes.PromptFooService")
    def test_get_quality_history_empty(
        self,
        mock_promptfoo_service,
        mock_get_db,
        mock_get_current_user,
        client,
        mock_current_user,
    ):
        """Test retrieving quality history with no scores"""
        # Setup mocks
        mock_get_current_user.return_value = mock_current_user
        mock_get_db.return_value = Mock()

        # Mock empty history
        mock_service_instance = Mock()
        mock_service_instance.get_prompt_quality_history.return_value = []
        mock_promptfoo_service.return_value = mock_service_instance

        # Make request
        response = client.get("/api/promptfoo/quality-history/1")

        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert data["phase"] == 1
        assert len(data["history"]) == 0
        assert data["current_score"] is None


class TestGetGoldenTestSet:
    """Tests for retrieving golden test sets"""

    @patch("promptfoo_routes.get_current_user")
    @patch("promptfoo_routes.get_db")
    @patch("promptfoo_routes.PromptFooService")
    def test_get_golden_test_set_success(
        self,
        mock_promptfoo_service,
        mock_get_db,
        mock_get_current_user,
        client,
        mock_current_user,
    ):
        """Test successfully retrieving golden test set"""
        # Setup mocks
        mock_get_current_user.return_value = mock_current_user
        mock_get_db.return_value = Mock()

        # Mock test cases
        from promptfoo_service import PromptFooTestCase

        test_cases = [
            PromptFooTestCase(
                feature_name="Feature 1",
                feature_description="Description 1",
                expected_output="Output 1",
                phase=1,
            ),
            PromptFooTestCase(
                feature_name="Feature 2",
                feature_description="Description 2",
                expected_output="Output 2",
                phase=1,
            ),
        ]

        mock_service_instance = Mock()
        mock_service_instance.create_golden_test_set.return_value = test_cases
        mock_promptfoo_service.return_value = mock_service_instance

        # Make request
        response = client.get("/api/promptfoo/golden-tests/1")

        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert data["phase"] == 1
        assert data["test_count"] == 2
        assert len(data["test_cases"]) == 2


class TestGetRegressionThreshold:
    """Tests for retrieving regression threshold"""

    @patch("promptfoo_routes.get_current_user")
    def test_get_regression_threshold(
        self,
        mock_get_current_user,
        client,
        mock_current_user,
    ):
        """Test retrieving regression threshold"""
        # Setup mocks
        mock_get_current_user.return_value = mock_current_user

        # Make request
        response = client.get("/api/promptfoo/regression-threshold")

        # Verify response
        assert response.status_code == 200
        data = response.json()
        assert data["regression_threshold"] == 0.85
        assert "description" in data
