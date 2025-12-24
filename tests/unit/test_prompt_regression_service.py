"""
Tests for Prompt Regression Service.

Tests:
- Recording regressions
- Checking deployment eligibility
- Resolving regressions
- Logging regression events
- Sending regression alerts
- Retrieving regression history
"""

import pytest
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
from sqlalchemy.orm import Session

from prompt_regression_service import (
    PromptRegressionService,
    PromptRegressionData,
    PromptRegressionInfo,
    DEFAULT_REGRESSION_THRESHOLD,
)
from error_handler import ValidationError, NotFoundError


@pytest.fixture
def mock_db():
    """Create a mock database session"""
    return Mock(spec=Session)


@pytest.fixture
def mock_email_service():
    """Create a mock email service"""
    return Mock()


@pytest.fixture
def regression_service(mock_db, mock_email_service):
    """Create a regression service instance"""
    return PromptRegressionService(mock_db, mock_email_service)


class TestRecordRegression:
    """Tests for recording regressions"""

    def test_record_regression_valid(self, regression_service, mock_db):
        """Test recording a valid regression"""
        # Mock the query chain to return None (no existing regression)
        mock_db.query.return_value.filter.return_value.first.return_value = None
        mock_db.add = Mock()
        mock_db.commit = Mock()

        # Capture the added object and set its attributes
        added_regression = None
        def capture_add(obj):
            nonlocal added_regression
            added_regression = obj
            # Set the attributes that would be set by SQLAlchemy
            obj.regression_id = "test-regression-id"
            obj.created_at = datetime.utcnow()
        
        mock_db.add.side_effect = capture_add

        result = regression_service.record_regression(
            phase=1,
            prompt_version=1,
            previous_quality_score=0.95,
            current_quality_score=0.70,
        )

        assert result.phase == 1
        assert result.prompt_version == 1
        assert result.previous_quality_score == 0.95
        assert result.current_quality_score == 0.70
        assert result.regression_threshold == DEFAULT_REGRESSION_THRESHOLD
        assert result.is_deployed is False
        assert result.alert_sent is False
        assert mock_db.add.called
        assert mock_db.commit.called
        assert added_regression is not None

    def test_record_regression_invalid_phase(self, regression_service):
        """Test recording regression with invalid phase"""
        with pytest.raises(ValidationError):
            regression_service.record_regression(
                phase=0,
                prompt_version=1,
                previous_quality_score=0.95,
                current_quality_score=0.70,
            )

        with pytest.raises(ValidationError):
            regression_service.record_regression(
                phase=8,
                prompt_version=1,
                previous_quality_score=0.95,
                current_quality_score=0.70,
            )

    def test_record_regression_invalid_score(self, regression_service):
        """Test recording regression with invalid quality scores"""
        with pytest.raises(ValidationError):
            regression_service.record_regression(
                phase=1,
                prompt_version=1,
                previous_quality_score=1.5,
                current_quality_score=0.70,
            )

        with pytest.raises(ValidationError):
            regression_service.record_regression(
                phase=1,
                prompt_version=1,
                previous_quality_score=0.95,
                current_quality_score=-0.1,
            )

    def test_record_regression_duplicate(self, regression_service, mock_db):
        """Test recording duplicate regression"""
        mock_existing = Mock()
        mock_existing.regression_id = "existing-id"
        mock_existing.phase = 1
        mock_existing.prompt_version = 1
        mock_existing.previous_quality_score = 0.95
        mock_existing.current_quality_score = 0.70
        mock_existing.regression_threshold = 0.85
        mock_existing.is_deployed = False
        mock_existing.alert_sent = False
        mock_existing.created_at = datetime.utcnow()
        mock_existing.resolved_at = None
        mock_existing.resolution_notes = None
        
        mock_db.query.return_value.filter.return_value.first.return_value = mock_existing

        result = regression_service.record_regression(
            phase=1,
            prompt_version=1,
            previous_quality_score=0.95,
            current_quality_score=0.70,
        )

        assert result.regression_id == "existing-id"


class TestCanDeployPromptVersion:
    """Tests for checking deployment eligibility"""

    def test_can_deploy_no_regression(self, regression_service, mock_db):
        """Test deployment allowed when no regression exists"""
        mock_db.query.return_value.filter.return_value.first.return_value = None

        result = regression_service.can_deploy_prompt_version(1, 1)

        assert result is True

    def test_cannot_deploy_unresolved_regression(self, regression_service, mock_db):
        """Test deployment blocked when unresolved regression exists"""
        mock_regression = Mock()
        mock_regression.regression_id = "test-id"
        mock_db.query.return_value.filter.return_value.first.return_value = mock_regression

        result = regression_service.can_deploy_prompt_version(1, 1)

        assert result is False

    def test_can_deploy_invalid_phase(self, regression_service):
        """Test deployment check with invalid phase"""
        with pytest.raises(ValidationError):
            regression_service.can_deploy_prompt_version(0, 1)

        with pytest.raises(ValidationError):
            regression_service.can_deploy_prompt_version(8, 1)


class TestResolveRegression:
    """Tests for resolving regressions"""

    def test_resolve_regression_valid(self, regression_service, mock_db):
        """Test resolving a valid regression"""
        mock_regression = Mock()
        mock_regression.regression_id = "test-id"
        mock_regression.phase = 1
        mock_regression.prompt_version = 1
        mock_regression.previous_quality_score = 0.95
        mock_regression.current_quality_score = 0.70
        mock_regression.regression_threshold = 0.85
        mock_regression.is_deployed = False
        mock_regression.alert_sent = False
        mock_regression.created_at = datetime.utcnow()
        mock_regression.resolved_at = None
        mock_regression.resolution_notes = None

        mock_db.query.return_value.filter.return_value.first.return_value = mock_regression
        mock_db.commit = Mock()

        result = regression_service.resolve_regression(
            "test-id",
            "Rolled back to previous version",
        )

        assert result.regression_id == "test-id"
        assert mock_regression.resolved_at is not None
        assert mock_regression.resolution_notes == "Rolled back to previous version"
        assert mock_db.commit.called

    def test_resolve_regression_not_found(self, regression_service, mock_db):
        """Test resolving non-existent regression"""
        mock_db.query.return_value.filter.return_value.first.return_value = None

        with pytest.raises(NotFoundError):
            regression_service.resolve_regression("non-existent", "Notes")


class TestLogRegressionEvent:
    """Tests for logging regression events"""

    def test_log_regression_event_valid(self, regression_service, mock_db):
        """Test logging a valid regression event"""
        mock_feature = Mock()
        mock_feature.feature_id = "feature-1"

        mock_regression = Mock()
        mock_regression.regression_id = "regression-1"
        mock_regression.prompt_version = 1
        mock_regression.previous_quality_score = 0.95
        mock_regression.current_quality_score = 0.70
        mock_regression.regression_threshold = 0.85

        # Setup mock query chain
        query_mock = Mock()
        query_mock.filter.return_value.first.side_effect = [mock_feature, mock_regression]
        mock_db.query.return_value = query_mock

        mock_db.add = Mock()
        mock_db.commit = Mock()

        regression_service.log_regression_event(
            feature_id="feature-1",
            phase=1,
            regression_id="regression-1",
            user_id="user-1",
        )

        assert mock_db.add.called
        assert mock_db.commit.called

    def test_log_regression_event_invalid_phase(self, regression_service):
        """Test logging event with invalid phase"""
        with pytest.raises(ValidationError):
            regression_service.log_regression_event(
                feature_id="feature-1",
                phase=0,
                regression_id="regression-1",
            )

    def test_log_regression_event_feature_not_found(self, regression_service, mock_db):
        """Test logging event when feature not found"""
        query_mock = Mock()
        query_mock.filter.return_value.first.return_value = None
        mock_db.query.return_value = query_mock

        with pytest.raises(NotFoundError):
            regression_service.log_regression_event(
                feature_id="non-existent",
                phase=1,
                regression_id="regression-1",
            )


class TestSendRegressionAlert:
    """Tests for sending regression alerts"""

    def test_send_regression_alert_no_email_service(self, mock_db):
        """Test alert when email service not configured"""
        service = PromptRegressionService(mock_db, None)

        mock_regression = Mock()
        mock_regression.regression_id = "test-id"
        mock_db.query.return_value.filter.return_value.first.return_value = mock_regression

        # Should not raise error
        service.send_regression_alert("test-id")

    def test_send_regression_alert_with_email_service(self, regression_service, mock_db):
        """Test alert with email service configured"""
        mock_regression = Mock()
        mock_regression.regression_id = "test-id"
        mock_regression.phase = 1
        mock_regression.prompt_version = 1
        mock_regression.previous_quality_score = 0.95
        mock_regression.current_quality_score = 0.70
        mock_regression.regression_threshold = 0.85
        mock_regression.is_deployed = False
        mock_regression.alert_sent = False

        mock_db.query.return_value.filter.return_value.first.return_value = mock_regression
        mock_db.commit = Mock()

        regression_service.send_regression_alert(
            "test-id",
            recipient_emails=["admin@example.com"],
        )

        assert mock_regression.alert_sent is True
        assert mock_db.commit.called

    def test_send_regression_alert_not_found(self, regression_service, mock_db):
        """Test alert for non-existent regression"""
        mock_db.query.return_value.filter.return_value.first.return_value = None

        with pytest.raises(NotFoundError):
            regression_service.send_regression_alert("non-existent")


class TestGetRegression:
    """Tests for retrieving regression details"""

    def test_get_regression_valid(self, regression_service, mock_db):
        """Test getting valid regression"""
        mock_regression = Mock()
        mock_regression.regression_id = "test-id"
        mock_regression.phase = 1
        mock_regression.prompt_version = 1
        mock_regression.previous_quality_score = 0.95
        mock_regression.current_quality_score = 0.70
        mock_regression.regression_threshold = 0.85
        mock_regression.is_deployed = False
        mock_regression.alert_sent = False
        mock_regression.created_at = datetime.utcnow()
        mock_regression.resolved_at = None
        mock_regression.resolution_notes = None

        mock_db.query.return_value.filter.return_value.first.return_value = mock_regression

        result = regression_service.get_regression("test-id")

        assert result.regression_id == "test-id"
        assert result.phase == 1

    def test_get_regression_not_found(self, regression_service, mock_db):
        """Test getting non-existent regression"""
        mock_db.query.return_value.filter.return_value.first.return_value = None

        with pytest.raises(NotFoundError):
            regression_service.get_regression("non-existent")


class TestGetRegressionsByPhase:
    """Tests for retrieving regressions by phase"""

    def test_get_regressions_by_phase_all(self, regression_service, mock_db):
        """Test getting all regressions for a phase"""
        mock_regression1 = Mock()
        mock_regression1.regression_id = "id-1"
        mock_regression1.phase = 1
        mock_regression1.prompt_version = 1
        mock_regression1.previous_quality_score = 0.95
        mock_regression1.current_quality_score = 0.70
        mock_regression1.regression_threshold = 0.85
        mock_regression1.is_deployed = False
        mock_regression1.alert_sent = False
        mock_regression1.created_at = datetime.utcnow()
        mock_regression1.resolved_at = None
        mock_regression1.resolution_notes = None

        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [
            mock_regression1
        ]

        result = regression_service.get_regressions_by_phase(1, unresolved_only=False)

        assert len(result) == 1
        assert result[0].regression_id == "id-1"

    def test_get_regressions_by_phase_unresolved_only(self, regression_service, mock_db):
        """Test getting only unresolved regressions for a phase"""
        mock_regression = Mock()
        mock_regression.regression_id = "id-1"
        mock_regression.phase = 1
        mock_regression.prompt_version = 1
        mock_regression.previous_quality_score = 0.95
        mock_regression.current_quality_score = 0.70
        mock_regression.regression_threshold = 0.85
        mock_regression.is_deployed = False
        mock_regression.alert_sent = False
        mock_regression.created_at = datetime.utcnow()
        mock_regression.resolved_at = None
        mock_regression.resolution_notes = None

        mock_db.query.return_value.filter.return_value.filter.return_value.order_by.return_value.all.return_value = [
            mock_regression
        ]

        result = regression_service.get_regressions_by_phase(1, unresolved_only=True)

        assert len(result) == 1

    def test_get_regressions_by_phase_invalid_phase(self, regression_service):
        """Test getting regressions with invalid phase"""
        with pytest.raises(ValidationError):
            regression_service.get_regressions_by_phase(0)

        with pytest.raises(ValidationError):
            regression_service.get_regressions_by_phase(8)


class TestGetAllUnresolvedRegressions:
    """Tests for retrieving all unresolved regressions"""

    def test_get_all_unresolved_regressions(self, regression_service, mock_db):
        """Test getting all unresolved regressions"""
        mock_regression = Mock()
        mock_regression.regression_id = "id-1"
        mock_regression.phase = 1
        mock_regression.prompt_version = 1
        mock_regression.previous_quality_score = 0.95
        mock_regression.current_quality_score = 0.70
        mock_regression.regression_threshold = 0.85
        mock_regression.is_deployed = False
        mock_regression.alert_sent = False
        mock_regression.created_at = datetime.utcnow()
        mock_regression.resolved_at = None
        mock_regression.resolution_notes = None

        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [
            mock_regression
        ]

        result = regression_service.get_all_unresolved_regressions()

        assert len(result) == 1
        assert result[0].regression_id == "id-1"

    def test_get_all_unresolved_regressions_empty(self, regression_service, mock_db):
        """Test getting unresolved regressions when none exist"""
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []

        result = regression_service.get_all_unresolved_regressions()

        assert len(result) == 0
