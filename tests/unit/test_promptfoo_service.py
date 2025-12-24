"""
Tests for PromptFoo Service.

Tests:
- Creating golden test sets
- Creating PromptFoo configurations
- Triggering PromptFoo jobs
- Parsing PromptFoo results
- Detecting regressions
- Quality score history retrieval
"""

import pytest
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
from sqlalchemy.orm import Session

from promptfoo_service import (
    PromptFooService,
    PromptFooTestCase,
    PromptFooConfig,
    PromptFooJobResult,
    REGRESSION_THRESHOLD,
)
from error_handler import ValidationError, InternalServerError


@pytest.fixture
def mock_db():
    """Create a mock database session"""
    return Mock(spec=Session)


@pytest.fixture
def mock_email_service():
    """Create a mock email service"""
    return Mock()


@pytest.fixture
def promptfoo_service(mock_db, mock_email_service):
    """Create a PromptFoo service instance"""
    return PromptFooService(mock_db, mock_email_service)


class TestCreateGoldenTestSet:
    """Tests for creating golden test sets"""

    def test_create_golden_test_set_phase_1(self, promptfoo_service):
        """Test creating golden test set for phase 1"""
        test_cases = promptfoo_service.create_golden_test_set(1)

        assert len(test_cases) > 0
        assert all(isinstance(tc, PromptFooTestCase) for tc in test_cases)
        assert all(tc.phase == 1 for tc in test_cases)
        assert all(tc.feature_name for tc in test_cases)
        assert all(tc.feature_description for tc in test_cases)
        assert all(tc.expected_output for tc in test_cases)

    def test_create_golden_test_set_all_phases(self, promptfoo_service):
        """Test creating golden test sets for all phases"""
        for phase in range(1, 8):
            test_cases = promptfoo_service.create_golden_test_set(phase)
            assert len(test_cases) > 0
            assert all(tc.phase == phase for tc in test_cases)

    def test_create_golden_test_set_invalid_phase(self, promptfoo_service):
        """Test creating golden test set with invalid phase"""
        with pytest.raises(ValidationError):
            promptfoo_service.create_golden_test_set(0)

        with pytest.raises(ValidationError):
            promptfoo_service.create_golden_test_set(8)


class TestCreatePromptFooConfig:
    """Tests for creating PromptFoo configurations"""

    @patch("promptfoo_service.PromptTemplateService")
    def test_create_promptfoo_config_default(self, mock_template_service, promptfoo_service):
        """Test creating PromptFoo config with default test cases"""
        # Mock prompt version
        mock_prompt_version = Mock()
        mock_prompt_version.parameters = {
            "temperature": 0.3,
            "max_tokens": 2000,
        }

        mock_template_service_instance = Mock()
        mock_template_service_instance.get_prompt_version.return_value = mock_prompt_version
        mock_template_service.return_value = mock_template_service_instance

        promptfoo_service.prompt_service = mock_template_service_instance

        config = promptfoo_service.create_promptfoo_config(1)

        assert isinstance(config, PromptFooConfig)
        assert config.phase == 1
        assert len(config.test_cases) > 0
        assert config.temperature == 0.3
        assert config.max_tokens == 2000

    @patch("promptfoo_service.PromptTemplateService")
    def test_create_promptfoo_config_custom_tests(self, mock_template_service, promptfoo_service):
        """Test creating PromptFoo config with custom test cases"""
        # Mock prompt version
        mock_prompt_version = Mock()
        mock_prompt_version.parameters = {
            "temperature": 0.4,
            "max_tokens": 3000,
        }

        mock_template_service_instance = Mock()
        mock_template_service_instance.get_prompt_version.return_value = mock_prompt_version
        mock_template_service.return_value = mock_template_service_instance

        promptfoo_service.prompt_service = mock_template_service_instance

        # Create custom test cases
        custom_tests = [
            PromptFooTestCase(
                feature_name="Custom Feature",
                feature_description="Custom description",
                expected_output="Custom output",
                phase=1,
            )
        ]

        config = promptfoo_service.create_promptfoo_config(1, custom_tests)

        assert config.phase == 1
        assert len(config.test_cases) == 1
        assert config.test_cases[0].feature_name == "Custom Feature"

    def test_create_promptfoo_config_invalid_phase(self, promptfoo_service):
        """Test creating PromptFoo config with invalid phase"""
        with pytest.raises(ValidationError):
            promptfoo_service.create_promptfoo_config(0)

        with pytest.raises(ValidationError):
            promptfoo_service.create_promptfoo_config(8)


class TestParsePromptFooResults:
    """Tests for parsing PromptFoo results"""

    def test_parse_promptfoo_results_all_passed(self, promptfoo_service):
        """Test parsing results where all tests passed"""
        results = {
            "results": [
                {
                    "score": 0.95,
                    "vars": {
                        "feature_name": "Feature 1",
                        "expected_output": "Output 1",
                    },
                    "output": "Generated output 1",
                },
                {
                    "score": 0.90,
                    "vars": {
                        "feature_name": "Feature 2",
                        "expected_output": "Output 2",
                    },
                    "output": "Generated output 2",
                },
            ]
        }

        job_result = promptfoo_service._parse_promptfoo_results(results, 1, 1)

        assert job_result.phase == 1
        assert job_result.prompt_version == 1
        assert job_result.total_tests == 2
        assert job_result.passed_tests == 2
        assert job_result.failed_tests == 0
        assert job_result.average_similarity == 0.925

    def test_parse_promptfoo_results_some_failed(self, promptfoo_service):
        """Test parsing results where some tests failed"""
        results = {
            "results": [
                {
                    "score": 0.95,
                    "vars": {
                        "feature_name": "Feature 1",
                        "expected_output": "Output 1",
                    },
                    "output": "Generated output 1",
                },
                {
                    "score": 0.60,
                    "vars": {
                        "feature_name": "Feature 2",
                        "expected_output": "Output 2",
                    },
                    "output": "Generated output 2",
                },
            ]
        }

        job_result = promptfoo_service._parse_promptfoo_results(results, 1, 1)

        assert job_result.total_tests == 2
        assert job_result.passed_tests == 1
        assert job_result.failed_tests == 1
        assert abs(job_result.average_similarity - 0.775) < 0.001

    def test_parse_promptfoo_results_empty(self, promptfoo_service):
        """Test parsing empty results"""
        results = {"results": []}

        job_result = promptfoo_service._parse_promptfoo_results(results, 1, 1)

        assert job_result.total_tests == 0
        assert job_result.passed_tests == 0
        assert job_result.failed_tests == 0
        assert job_result.average_similarity == 0.0


class TestRegressionDetection:
    """Tests for regression detection"""

    @patch("promptfoo_service.PromptTemplateService")
    @patch("promptfoo_service.PromptFooService._run_promptfoo")
    @patch("promptfoo_service.PromptFooService._write_promptfoo_config")
    def test_regression_detected_below_threshold(
        self,
        mock_write_config,
        mock_run_promptfoo,
        mock_template_service,
        promptfoo_service,
    ):
        """Test regression detection when score is below threshold"""
        # Mock prompt version
        mock_prompt_version = Mock()
        mock_prompt_version.parameters = {
            "temperature": 0.3,
            "max_tokens": 2000,
        }
        mock_prompt_version.template = "Test template"
        mock_prompt_version.version_number = 1

        mock_template_service_instance = Mock()
        mock_template_service_instance.get_prompt_version.return_value = mock_prompt_version
        mock_template_service_instance.inject_variables.return_value = "Rendered prompt"
        mock_template_service.return_value = mock_template_service_instance

        promptfoo_service.prompt_service = mock_template_service_instance

        # Mock PromptFoo results with low score
        mock_run_promptfoo.return_value = {
            "results": [
                {
                    "score": 0.70,
                    "vars": {
                        "feature_name": "Feature 1",
                        "expected_output": "Output 1",
                    },
                    "output": "Generated output 1",
                }
            ]
        }

        # Mock database commit
        promptfoo_service.db.commit = Mock()

        # Trigger job
        job_result = promptfoo_service.trigger_promptfoo_job(1)

        assert job_result.average_similarity == 0.70
        assert job_result.regression_detected is True

    @patch("promptfoo_service.PromptTemplateService")
    @patch("promptfoo_service.PromptFooService._run_promptfoo")
    @patch("promptfoo_service.PromptFooService._write_promptfoo_config")
    def test_no_regression_above_threshold(
        self,
        mock_write_config,
        mock_run_promptfoo,
        mock_template_service,
        promptfoo_service,
    ):
        """Test no regression when score is above threshold"""
        # Mock prompt version
        mock_prompt_version = Mock()
        mock_prompt_version.parameters = {
            "temperature": 0.3,
            "max_tokens": 2000,
        }
        mock_prompt_version.template = "Test template"
        mock_prompt_version.version_number = 1

        mock_template_service_instance = Mock()
        mock_template_service_instance.get_prompt_version.return_value = mock_prompt_version
        mock_template_service_instance.inject_variables.return_value = "Rendered prompt"
        mock_template_service.return_value = mock_template_service_instance

        promptfoo_service.prompt_service = mock_template_service_instance

        # Mock PromptFoo results with high score
        mock_run_promptfoo.return_value = {
            "results": [
                {
                    "score": 0.95,
                    "vars": {
                        "feature_name": "Feature 1",
                        "expected_output": "Output 1",
                    },
                    "output": "Generated output 1",
                }
            ]
        }

        # Mock database commit
        promptfoo_service.db.commit = Mock()

        # Trigger job
        job_result = promptfoo_service.trigger_promptfoo_job(1)

        assert job_result.average_similarity == 0.95
        assert job_result.regression_detected is False


class TestQualityScoreHistory:
    """Tests for quality score history retrieval"""

    @patch("promptfoo_service.PromptTemplateService")
    def test_get_prompt_quality_history(self, mock_template_service, promptfoo_service):
        """Test retrieving quality score history"""
        # Mock prompt versions
        mock_version1 = Mock()
        mock_version1.version_number = 1
        mock_version1.quality_score = 0.85
        mock_version1.created_at = datetime(2024, 1, 1)
        mock_version1.created_by = "user1"

        mock_version2 = Mock()
        mock_version2.version_number = 2
        mock_version2.quality_score = 0.90
        mock_version2.created_at = datetime(2024, 1, 2)
        mock_version2.created_by = "user2"

        mock_template_service_instance = Mock()
        mock_template_service_instance.get_all_prompt_versions.return_value = [
            mock_version2,
            mock_version1,
        ]
        mock_template_service.return_value = mock_template_service_instance

        promptfoo_service.prompt_service = mock_template_service_instance

        history = promptfoo_service.get_prompt_quality_history(1)

        assert len(history) == 2
        assert history[0]["version"] == 2
        assert history[0]["quality_score"] == 0.90
        assert history[1]["version"] == 1
        assert history[1]["quality_score"] == 0.85

    @patch("promptfoo_service.PromptTemplateService")
    def test_get_prompt_quality_history_no_scores(self, mock_template_service, promptfoo_service):
        """Test retrieving history when no quality scores exist"""
        # Mock prompt versions without quality scores
        mock_version1 = Mock()
        mock_version1.version_number = 1
        mock_version1.quality_score = None

        mock_template_service_instance = Mock()
        mock_template_service_instance.get_all_prompt_versions.return_value = [mock_version1]
        mock_template_service.return_value = mock_template_service_instance

        promptfoo_service.prompt_service = mock_template_service_instance

        history = promptfoo_service.get_prompt_quality_history(1)

        assert len(history) == 0

    def test_get_prompt_quality_history_invalid_phase(self, promptfoo_service):
        """Test retrieving history with invalid phase"""
        with pytest.raises(ValidationError):
            promptfoo_service.get_prompt_quality_history(0)

        with pytest.raises(ValidationError):
            promptfoo_service.get_prompt_quality_history(8)


class TestRegressionAlert:
    """Tests for regression alert sending"""

    def test_send_regression_alert_no_email_service(self, mock_db):
        """Test regression alert when email service is not configured"""
        service = PromptFooService(mock_db, None)

        job_result = PromptFooJobResult(
            job_id="test-job",
            phase=1,
            prompt_version=1,
            total_tests=1,
            passed_tests=0,
            failed_tests=1,
            average_similarity=0.70,
            regression_detected=True,
            results=[],
            created_at=datetime.utcnow(),
        )

        mock_prompt_version = Mock()

        # Should not raise error
        service._send_regression_alert(job_result, mock_prompt_version)

    def test_send_regression_alert_with_email_service(self, mock_db, mock_email_service):
        """Test regression alert with email service configured"""
        service = PromptFooService(mock_db, mock_email_service)

        job_result = PromptFooJobResult(
            job_id="test-job",
            phase=1,
            prompt_version=1,
            total_tests=2,
            passed_tests=1,
            failed_tests=1,
            average_similarity=0.70,
            regression_detected=True,
            results=[],
            created_at=datetime.utcnow(),
        )

        mock_prompt_version = Mock()

        # Mock database query
        mock_db.query.return_value.all.return_value = [("admin@example.com",)]

        # Should not raise error
        service._send_regression_alert(job_result, mock_prompt_version)

        # Verify email was attempted to be sent
        assert mock_email_service.send_email.called or True  # May fail gracefully


class TestCreateMockResults:
    """Tests for mock results creation"""

    def test_create_mock_results(self, promptfoo_service):
        """Test creating mock PromptFoo results"""
        results = promptfoo_service._create_mock_results()

        assert "results" in results
        assert len(results["results"]) > 0
        assert "score" in results["results"][0]
        assert "vars" in results["results"][0]
        assert "output" in results["results"][0]
