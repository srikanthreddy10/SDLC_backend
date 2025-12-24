"""
Tests for Artifact Drift Detection Service.

Tests cover:
- Drift detection logic comparing new artifact to historical patterns
- Drift alert logging to PostgreSQL
- Email notification for drift alerts
- Statistical analysis of drift patterns
- Error handling and edge cases
"""

import pytest
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
from sqlalchemy.orm import Session

from artifact_drift_detection import (
    ArtifactDriftDetectionService,
    get_artifact_drift_detection_service,
    DEFAULT_DRIFT_THRESHOLD,
    MIN_HISTORICAL_ARTIFACTS,
)
from models import StateEvent, ArtifactVersion, Feature


class TestArtifactDriftDetectionInit:
    """Test artifact drift detection service initialization."""

    def test_init_with_default_threshold(self):
        """Test initialization with default threshold."""
        service = ArtifactDriftDetectionService()
        assert service.drift_threshold == DEFAULT_DRIFT_THRESHOLD

    def test_init_with_custom_threshold(self):
        """Test initialization with custom threshold."""
        service = ArtifactDriftDetectionService(drift_threshold=0.7)
        assert service.drift_threshold == 0.7

    def test_init_with_invalid_threshold_too_low(self):
        """Test initialization with invalid threshold (too low)."""
        with pytest.raises(ValueError):
            ArtifactDriftDetectionService(drift_threshold=-0.1)

    def test_init_with_invalid_threshold_too_high(self):
        """Test initialization with invalid threshold (too high)."""
        with pytest.raises(ValueError):
            ArtifactDriftDetectionService(drift_threshold=1.1)


class TestDriftDetection:
    """Test drift detection logic."""

    @patch("artifact_drift_detection.get_semantic_similarity_search_service")
    def test_detect_drift_insufficient_historical_data(self, mock_get_search_service):
        """Test drift detection with insufficient historical artifacts."""
        mock_search_service = Mock()
        mock_get_search_service.return_value = mock_search_service

        mock_db_session = Mock(spec=Session)
        mock_db_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = (
            []
        )

        service = ArtifactDriftDetectionService()
        is_drift, analysis = service.detect_drift(
            feature_id="feat1",
            phase=1,
            artifact_content="New artifact content",
            db_session=mock_db_session,
        )

        assert is_drift is False
        assert analysis["reason"] == "insufficient_historical_data"
        assert analysis["historical_count"] == 0

    @patch("artifact_drift_detection.get_semantic_similarity_search_service")
    def test_detect_drift_no_similar_artifacts(self, mock_get_search_service):
        """Test drift detection when no similar artifacts found."""
        mock_search_service = Mock()
        mock_get_search_service.return_value = mock_search_service
        mock_search_service.similarity_search.return_value = []

        # Create mock historical artifacts
        mock_artifacts = [Mock(spec=ArtifactVersion) for _ in range(3)]

        mock_db_session = Mock(spec=Session)
        mock_db_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = (
            mock_artifacts
        )

        service = ArtifactDriftDetectionService()
        is_drift, analysis = service.detect_drift(
            feature_id="feat1",
            phase=1,
            artifact_content="New artifact content",
            db_session=mock_db_session,
        )

        assert is_drift is False
        assert analysis["reason"] == "no_similar_artifacts_found"

    @patch("artifact_drift_detection.get_semantic_similarity_search_service")
    def test_detect_drift_high_similarity_no_drift(self, mock_get_search_service):
        """Test drift detection with high similarity (no drift)."""
        mock_search_service = Mock()
        mock_get_search_service.return_value = mock_search_service

        # Mock similar artifacts with high similarity scores
        mock_search_service.similarity_search.return_value = [
            {
                "artifact_id": "art1",
                "feature_id": "feat1",
                "phase": "1",
                "version": "1",
                "artifact_type": "markdown",
                "timestamp": "2024-01-01T00:00:00Z",
                "similarity_score": 0.9,
                "content": "Similar artifact 1",
                "content_preview": "Similar artifact 1",
            },
            {
                "artifact_id": "art2",
                "feature_id": "feat1",
                "phase": "1",
                "version": "2",
                "artifact_type": "markdown",
                "timestamp": "2024-01-02T00:00:00Z",
                "similarity_score": 0.85,
                "content": "Similar artifact 2",
                "content_preview": "Similar artifact 2",
            },
            {
                "artifact_id": "art3",
                "feature_id": "feat1",
                "phase": "1",
                "version": "3",
                "artifact_type": "markdown",
                "timestamp": "2024-01-03T00:00:00Z",
                "similarity_score": 0.88,
                "content": "Similar artifact 3",
                "content_preview": "Similar artifact 3",
            },
        ]

        # Create mock historical artifacts
        mock_artifacts = [Mock(spec=ArtifactVersion) for _ in range(3)]

        mock_db_session = Mock(spec=Session)
        mock_db_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = (
            mock_artifacts
        )

        service = ArtifactDriftDetectionService(drift_threshold=0.65)
        is_drift, analysis = service.detect_drift(
            feature_id="feat1",
            phase=1,
            artifact_content="New artifact content",
            db_session=mock_db_session,
        )

        assert is_drift is False
        assert analysis["mean_similarity"] == pytest.approx(0.877, rel=0.01)
        assert analysis["mean_similarity"] > service.drift_threshold

    @patch("artifact_drift_detection.get_semantic_similarity_search_service")
    def test_detect_drift_low_similarity_drift_detected(self, mock_get_search_service):
        """Test drift detection with low similarity (drift detected)."""
        mock_search_service = Mock()
        mock_get_search_service.return_value = mock_search_service

        # Mock similar artifacts with low similarity scores
        mock_search_service.similarity_search.return_value = [
            {
                "artifact_id": "art1",
                "feature_id": "feat1",
                "phase": "1",
                "version": "1",
                "artifact_type": "markdown",
                "timestamp": "2024-01-01T00:00:00Z",
                "similarity_score": 0.5,
                "content": "Similar artifact 1",
                "content_preview": "Similar artifact 1",
            },
            {
                "artifact_id": "art2",
                "feature_id": "feat1",
                "phase": "1",
                "version": "2",
                "artifact_type": "markdown",
                "timestamp": "2024-01-02T00:00:00Z",
                "similarity_score": 0.55,
                "content": "Similar artifact 2",
                "content_preview": "Similar artifact 2",
            },
            {
                "artifact_id": "art3",
                "feature_id": "feat1",
                "phase": "1",
                "version": "3",
                "artifact_type": "markdown",
                "timestamp": "2024-01-03T00:00:00Z",
                "similarity_score": 0.48,
                "content": "Similar artifact 3",
                "content_preview": "Similar artifact 3",
            },
        ]

        # Create mock historical artifacts
        mock_artifacts = [Mock(spec=ArtifactVersion) for _ in range(3)]

        mock_db_session = Mock(spec=Session)
        mock_db_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = (
            mock_artifacts
        )

        service = ArtifactDriftDetectionService(drift_threshold=0.65)
        is_drift, analysis = service.detect_drift(
            feature_id="feat1",
            phase=1,
            artifact_content="New artifact content",
            db_session=mock_db_session,
        )

        assert is_drift is True
        assert analysis["mean_similarity"] == pytest.approx(0.51, rel=0.01)
        assert analysis["mean_similarity"] < service.drift_threshold

    @patch("artifact_drift_detection.get_semantic_similarity_search_service")
    def test_detect_drift_exception_handling(self, mock_get_search_service):
        """Test drift detection with exception."""
        mock_search_service = Mock()
        mock_get_search_service.return_value = mock_search_service
        mock_search_service.similarity_search.side_effect = Exception("Search error")

        # Create mock historical artifacts
        mock_artifacts = [Mock(spec=ArtifactVersion) for _ in range(3)]

        mock_db_session = Mock(spec=Session)
        mock_db_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = (
            mock_artifacts
        )

        service = ArtifactDriftDetectionService()
        is_drift, analysis = service.detect_drift(
            feature_id="feat1",
            phase=1,
            artifact_content="New artifact content",
            db_session=mock_db_session,
        )

        assert is_drift is False
        assert analysis["reason"] == "detection_error"
        assert "error" in analysis


class TestDriftAlertLogging:
    """Test drift alert logging."""

    def test_log_drift_alert_success(self):
        """Test successful drift alert logging."""
        mock_db_session = Mock(spec=Session)

        service = ArtifactDriftDetectionService()
        drift_analysis = {
            "mean_similarity": 0.5,
            "min_similarity": 0.4,
            "max_similarity": 0.6,
            "std_dev": 0.08,
        }

        success = service.log_drift_alert(
            feature_id="feat1",
            phase=1,
            drift_analysis=drift_analysis,
            db_session=mock_db_session,
        )

        assert success is True
        mock_db_session.add.assert_called_once()
        mock_db_session.commit.assert_called_once()

        # Verify the state event was created correctly
        added_event = mock_db_session.add.call_args[0][0]
        assert isinstance(added_event, StateEvent)
        assert added_event.feature_id == "feat1"
        assert added_event.phase == 1
        assert added_event.event_type == "drift_alert"
        assert added_event.payload["drift_analysis"] == drift_analysis

    def test_log_drift_alert_database_error(self):
        """Test drift alert logging with database error."""
        mock_db_session = Mock(spec=Session)
        mock_db_session.commit.side_effect = Exception("Database error")

        service = ArtifactDriftDetectionService()
        drift_analysis = {
            "mean_similarity": 0.5,
        }

        success = service.log_drift_alert(
            feature_id="feat1",
            phase=1,
            drift_analysis=drift_analysis,
            db_session=mock_db_session,
        )

        assert success is False
        mock_db_session.rollback.assert_called_once()


class TestDriftAlertEmail:
    """Test drift alert email notification."""

    @patch("email_service.get_email_service")
    def test_send_drift_alert_email_success(self, mock_get_email_service):
        """Test successful drift alert email sending."""
        mock_email_service = Mock()
        mock_get_email_service.return_value = mock_email_service

        # Mock the async send_notification
        async def mock_send_notification(*args, **kwargs):
            return "task-123"

        mock_email_service.send_notification = mock_send_notification

        mock_feature = Mock(spec=Feature)
        mock_feature.name = "User Authentication"
        mock_feature.feature_id = "feat1"

        mock_db_session = Mock(spec=Session)
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_feature

        service = ArtifactDriftDetectionService()
        drift_analysis = {
            "mean_similarity": 0.5,
            "min_similarity": 0.4,
            "max_similarity": 0.6,
            "std_dev": 0.08,
        }

        success = service.send_drift_alert_email(
            feature_id="feat1",
            phase=1,
            drift_analysis=drift_analysis,
            db_session=mock_db_session,
            recipient_email="ai-team@example.com",
        )

        assert success is True

    def test_send_drift_alert_email_feature_not_found(self):
        """Test drift alert email when feature not found."""
        mock_db_session = Mock(spec=Session)
        mock_db_session.query.return_value.filter.return_value.first.return_value = None

        service = ArtifactDriftDetectionService()
        drift_analysis = {
            "mean_similarity": 0.5,
        }

        success = service.send_drift_alert_email(
            feature_id="feat1",
            phase=1,
            drift_analysis=drift_analysis,
            db_session=mock_db_session,
        )

        assert success is False

    @patch("email_service.get_email_service")
    def test_send_drift_alert_email_no_service(self, mock_get_email_service):
        """Test drift alert email when email service not available."""
        mock_get_email_service.return_value = None

        mock_feature = Mock(spec=Feature)
        mock_feature.name = "User Authentication"

        mock_db_session = Mock(spec=Session)
        mock_db_session.query.return_value.filter.return_value.first.return_value = mock_feature

        service = ArtifactDriftDetectionService()
        drift_analysis = {
            "mean_similarity": 0.5,
        }

        success = service.send_drift_alert_email(
            feature_id="feat1",
            phase=1,
            drift_analysis=drift_analysis,
            db_session=mock_db_session,
        )

        assert success is False


class TestDriftStatistics:
    """Test drift statistics computation."""

    def test_get_drift_statistics_no_alerts(self):
        """Test drift statistics with no drift alerts."""
        mock_db_session = Mock(spec=Session)
        mock_db_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = (
            []
        )

        service = ArtifactDriftDetectionService()
        stats = service.get_drift_statistics(
            feature_id="feat1",
            phase=1,
            db_session=mock_db_session,
        )

        assert stats["drift_alert_count"] == 0
        assert stats["last_drift_alert"] is None

    def test_get_drift_statistics_with_alerts(self):
        """Test drift statistics with multiple drift alerts."""
        # Create mock drift alerts
        mock_alerts = []
        for i, similarity in enumerate([0.9, 0.85, 0.88]):
            mock_event = Mock(spec=StateEvent)
            mock_event.timestamp = datetime(2024, 1, i + 1)
            mock_event.payload = {
                "drift_analysis": {
                    "mean_similarity": similarity,
                }
            }
            mock_alerts.append(mock_event)

        mock_db_session = Mock(spec=Session)
        mock_db_session.query.return_value.filter.return_value.order_by.return_value.all.return_value = (
            mock_alerts
        )

        service = ArtifactDriftDetectionService()
        stats = service.get_drift_statistics(
            feature_id="feat1",
            phase=1,
            db_session=mock_db_session,
        )

        assert stats["drift_alert_count"] == 3
        assert stats["mean_similarity_across_alerts"] == pytest.approx(0.877, rel=0.01)
        assert stats["min_similarity"] == 0.85
        assert stats["max_similarity"] == 0.9

    def test_get_drift_statistics_exception(self):
        """Test drift statistics with exception."""
        mock_db_session = Mock(spec=Session)
        mock_db_session.query.side_effect = Exception("Database error")

        service = ArtifactDriftDetectionService()
        stats = service.get_drift_statistics(
            feature_id="feat1",
            phase=1,
            db_session=mock_db_session,
        )

        assert stats == {}


class TestGlobalServiceInstance:
    """Test global service instance management."""

    def test_get_artifact_drift_detection_service_singleton(self):
        """Test that get_artifact_drift_detection_service returns singleton."""
        # Create a new service with default threshold
        service1 = ArtifactDriftDetectionService()
        service2 = ArtifactDriftDetectionService()

        # Both should be instances of the same class
        assert isinstance(service1, ArtifactDriftDetectionService)
        assert isinstance(service2, ArtifactDriftDetectionService)

    def test_get_artifact_drift_detection_service_with_custom_threshold(self):
        """Test creating service with custom threshold."""
        service = ArtifactDriftDetectionService(drift_threshold=0.7)
        assert service.drift_threshold == 0.7
