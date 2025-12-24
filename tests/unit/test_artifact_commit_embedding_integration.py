"""
Tests for Artifact Commit Embedding Integration
Tests triggering embedding ingestion after artifact commits
"""

import pytest
from datetime import datetime
from unittest.mock import Mock, MagicMock, patch
from sqlalchemy.orm import Session

from artifact_commit_embedding_integration import (
    ArtifactCommitEmbeddingIntegration,
    get_artifact_commit_embedding_integration,
    reset_artifact_commit_embedding_integration,
)
from models import Feature, ArtifactVersion


@pytest.fixture
def mock_embedding_ingestion_service():
    """Create mock embedding ingestion service"""
    service = Mock()
    service.enqueue_artifact_embedding = Mock(return_value="task-123")
    service.get_queue_status = Mock(
        return_value={
            "queue_size": 0,
            "processing_size": 0,
            "completed_size": 0,
        }
    )
    return service


@pytest.fixture
def mock_db():
    """Create mock database session"""
    db = Mock(spec=Session)
    return db


@pytest.fixture
def sample_feature():
    """Create sample feature for testing"""
    return Feature(
        feature_id="feat-001",
        name="User Authentication",
        description="Implement user authentication system",
        current_phase=1,
        status="phase-1-in-progress",
        owner_id="user-001",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )


@pytest.fixture
def sample_artifact_version():
    """Create sample artifact version for testing"""
    return ArtifactVersion(
        version_id="av-001",
        feature_id="feat-001",
        phase=1,
        artifact_content="# Requirements\n\nUser authentication system",
        artifact_type="markdown",
        version_number=1,
        created_at=datetime.utcnow(),
    )


@pytest.fixture
def integration_service(mock_embedding_ingestion_service, monkeypatch):
    """Create integration service with mocked dependencies"""
    reset_artifact_commit_embedding_integration()

    monkeypatch.setattr(
        "artifact_commit_embedding_integration.get_artifact_embedding_ingestion_service",
        lambda: mock_embedding_ingestion_service,
    )

    service = ArtifactCommitEmbeddingIntegration()
    return service


class TestTriggerEmbeddingIngestion:
    """Tests for triggering embedding ingestion"""

    def test_trigger_embedding_ingestion_success(
        self,
        integration_service,
        mock_db,
        mock_embedding_ingestion_service,
        sample_feature,
        sample_artifact_version,
    ):
        """Test successful embedding ingestion trigger"""
        # Mock database query
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = (
            sample_artifact_version
        )

        task_id = integration_service.trigger_embedding_ingestion(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            artifact_type="markdown",
            priority=0,
        )

        assert task_id == "task-123"
        mock_embedding_ingestion_service.enqueue_artifact_embedding.assert_called_once()

        # Verify call arguments
        call_args = mock_embedding_ingestion_service.enqueue_artifact_embedding.call_args
        assert call_args[1]["feature_id"] == "feat-001"
        assert call_args[1]["phase"] == 1
        assert call_args[1]["artifact_type"] == "markdown"

    def test_trigger_embedding_ingestion_with_priority(
        self,
        integration_service,
        mock_db,
        mock_embedding_ingestion_service,
        sample_feature,
        sample_artifact_version,
    ):
        """Test triggering with custom priority"""
        # Mock database query
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = (
            sample_artifact_version
        )

        task_id = integration_service.trigger_embedding_ingestion(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            artifact_type="markdown",
            priority=10,
        )

        assert task_id == "task-123"
        call_args = mock_embedding_ingestion_service.enqueue_artifact_embedding.call_args
        assert call_args[1]["priority"] == 10

    def test_trigger_embedding_ingestion_artifact_not_found(
        self,
        integration_service,
        mock_db,
        sample_feature,
    ):
        """Test triggering when artifact version not found"""
        # Mock database query to return None
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = (
            None
        )

        task_id = integration_service.trigger_embedding_ingestion(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            artifact_type="markdown",
        )

        assert task_id is None

    def test_trigger_embedding_ingestion_error(
        self,
        integration_service,
        mock_db,
        mock_embedding_ingestion_service,
        sample_feature,
        sample_artifact_version,
    ):
        """Test triggering with error"""
        # Mock database query
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = (
            sample_artifact_version
        )

        # Mock embedding service to raise error
        mock_embedding_ingestion_service.enqueue_artifact_embedding.side_effect = (
            Exception("Enqueue error")
        )

        task_id = integration_service.trigger_embedding_ingestion(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            artifact_type="markdown",
        )

        assert task_id is None

    def test_trigger_embedding_ingestion_multiple_phases(
        self,
        integration_service,
        mock_db,
        mock_embedding_ingestion_service,
        sample_feature,
        sample_artifact_version,
    ):
        """Test triggering for multiple phases"""
        # Mock database query
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = (
            sample_artifact_version
        )

        mock_embedding_ingestion_service.enqueue_artifact_embedding.side_effect = [
            "task-1",
            "task-2",
            "task-3",
        ]

        task_ids = []
        for phase in range(1, 4):
            task_id = integration_service.trigger_embedding_ingestion(
                db=mock_db,
                feature=sample_feature,
                phase=phase,
                artifact_type="markdown",
            )
            task_ids.append(task_id)

        assert task_ids == ["task-1", "task-2", "task-3"]
        assert mock_embedding_ingestion_service.enqueue_artifact_embedding.call_count == 3


class TestTriggerEmbeddingIngestionForArtifactVersion:
    """Tests for triggering embedding ingestion for specific artifact version"""

    def test_trigger_for_artifact_version_success(
        self,
        integration_service,
        mock_embedding_ingestion_service,
        sample_artifact_version,
    ):
        """Test successful trigger for artifact version"""
        task_id = integration_service.trigger_embedding_ingestion_for_artifact_version(
            artifact_version=sample_artifact_version,
            feature_id="feat-001",
            priority=0,
        )

        assert task_id == "task-123"
        mock_embedding_ingestion_service.enqueue_artifact_embedding.assert_called_once()

    def test_trigger_for_artifact_version_with_priority(
        self,
        integration_service,
        mock_embedding_ingestion_service,
        sample_artifact_version,
    ):
        """Test trigger with custom priority"""
        task_id = integration_service.trigger_embedding_ingestion_for_artifact_version(
            artifact_version=sample_artifact_version,
            feature_id="feat-001",
            priority=5,
        )

        assert task_id == "task-123"
        call_args = mock_embedding_ingestion_service.enqueue_artifact_embedding.call_args
        assert call_args[1]["priority"] == 5

    def test_trigger_for_artifact_version_error(
        self,
        integration_service,
        mock_embedding_ingestion_service,
        sample_artifact_version,
    ):
        """Test trigger with error"""
        mock_embedding_ingestion_service.enqueue_artifact_embedding.side_effect = (
            Exception("Enqueue error")
        )

        task_id = integration_service.trigger_embedding_ingestion_for_artifact_version(
            artifact_version=sample_artifact_version,
            feature_id="feat-001",
        )

        assert task_id is None

    def test_trigger_for_multiple_versions(
        self,
        integration_service,
        mock_embedding_ingestion_service,
    ):
        """Test trigger for multiple artifact versions"""
        mock_embedding_ingestion_service.enqueue_artifact_embedding.side_effect = [
            "task-1",
            "task-2",
            "task-3",
        ]

        task_ids = []
        for version in range(1, 4):
            artifact_version = ArtifactVersion(
                version_id=f"av-{version:03d}",
                feature_id="feat-001",
                phase=1,
                artifact_content=f"# Version {version}",
                artifact_type="markdown",
                version_number=version,
                created_at=datetime.utcnow(),
            )

            task_id = integration_service.trigger_embedding_ingestion_for_artifact_version(
                artifact_version=artifact_version,
                feature_id="feat-001",
            )
            task_ids.append(task_id)

        assert task_ids == ["task-1", "task-2", "task-3"]
        assert mock_embedding_ingestion_service.enqueue_artifact_embedding.call_count == 3


class TestQueueStatus:
    """Tests for queue status"""

    def test_get_embedding_queue_status(
        self,
        integration_service,
        mock_embedding_ingestion_service,
    ):
        """Test getting embedding queue status"""
        mock_embedding_ingestion_service.get_queue_status.return_value = {
            "queue_size": 5,
            "processing_size": 2,
            "completed_size": 10,
        }

        status = integration_service.get_embedding_queue_status()

        assert status["queue_size"] == 5
        assert status["processing_size"] == 2
        assert status["completed_size"] == 10

    def test_get_embedding_queue_status_error(
        self,
        integration_service,
        mock_embedding_ingestion_service,
    ):
        """Test getting queue status with error"""
        mock_embedding_ingestion_service.get_queue_status.side_effect = Exception(
            "Status error"
        )

        status = integration_service.get_embedding_queue_status()

        assert status == {}


class TestGlobalServiceInstance:
    """Tests for global service instance management"""

    def test_get_artifact_commit_embedding_integration(self):
        """Test getting global integration service instance"""
        reset_artifact_commit_embedding_integration()

        service1 = get_artifact_commit_embedding_integration()
        service2 = get_artifact_commit_embedding_integration()

        # Should return same instance
        assert service1 is service2

    def test_reset_artifact_commit_embedding_integration(self):
        """Test resetting global integration service instance"""
        reset_artifact_commit_embedding_integration()

        service1 = get_artifact_commit_embedding_integration()
        reset_artifact_commit_embedding_integration()
        service2 = get_artifact_commit_embedding_integration()

        # Should be different instances
        assert service1 is not service2
