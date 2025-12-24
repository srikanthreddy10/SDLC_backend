"""
Tests for Artifact Embedding Ingestion Service
Tests async embedding ingestion via Redis queue, task processing, and queue management
"""

import pytest
import json
from datetime import datetime
from unittest.mock import Mock, MagicMock, patch, call
from sqlalchemy.orm import Session

from artifact_embedding_ingestion import (
    ArtifactEmbeddingIngestionService,
    EmbeddingIngestionError,
    get_artifact_embedding_ingestion_service,
    reset_artifact_embedding_ingestion_service,
)
from models import Feature, ArtifactVersion, User
from error_handler import ErrorCode


@pytest.fixture
def mock_redis_queue():
    """Create mock Redis queue"""
    queue = Mock()
    queue.enqueue = Mock(return_value="task-123")
    queue.dequeue = Mock(return_value=None)
    queue.mark_completed = Mock(return_value=True)
    queue.mark_failed = Mock(return_value=True)
    queue.get_queue_size = Mock(return_value=0)
    queue.get_processing_size = Mock(return_value=0)
    queue.get_completed_size = Mock(return_value=0)
    queue.clear_queue = Mock(return_value=True)
    return queue


@pytest.fixture
def mock_embedding_service():
    """Create mock embedding service"""
    service = Mock()
    service.ingest_artifact = Mock(return_value=True)
    service.find_similar_artifacts = Mock(return_value=[])
    service.get_context_for_llm = Mock(return_value="")
    service.detect_drift = Mock(return_value=(False, 0.9))
    return service


@pytest.fixture
def mock_artifact_versioning_service():
    """Create mock artifact versioning service"""
    service = Mock()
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
def embedding_ingestion_service(
    mock_redis_queue,
    mock_embedding_service,
    mock_artifact_versioning_service,
    monkeypatch,
):
    """Create embedding ingestion service with mocked dependencies"""
    reset_artifact_embedding_ingestion_service()

    # Mock the queue and service constructors
    monkeypatch.setattr(
        "artifact_embedding_ingestion.get_queue",
        lambda queue_name: mock_redis_queue,
    )
    monkeypatch.setattr(
        "artifact_embedding_ingestion.get_embedding_service",
        lambda: mock_embedding_service,
    )
    monkeypatch.setattr(
        "artifact_embedding_ingestion.get_artifact_versioning_service",
        lambda: mock_artifact_versioning_service,
    )

    service = ArtifactEmbeddingIngestionService()
    return service


class TestEnqueueArtifactEmbedding:
    """Tests for enqueueing artifact embedding tasks"""

    def test_enqueue_artifact_embedding_success(
        self,
        embedding_ingestion_service,
        mock_redis_queue,
    ):
        """Test successful artifact embedding enqueueing"""
        task_id = embedding_ingestion_service.enqueue_artifact_embedding(
            artifact_id="art-001",
            feature_id="feat-001",
            phase=1,
            version=1,
            artifact_type="markdown",
            priority=0,
        )

        assert task_id == "task-123"
        mock_redis_queue.enqueue.assert_called_once()

        # Verify task data
        call_args = mock_redis_queue.enqueue.call_args
        task_data = call_args[0][0]
        assert task_data["artifact_id"] == "art-001"
        assert task_data["feature_id"] == "feat-001"
        assert task_data["phase"] == 1
        assert task_data["version"] == 1
        assert task_data["artifact_type"] == "markdown"

    def test_enqueue_artifact_embedding_with_priority(
        self,
        embedding_ingestion_service,
        mock_redis_queue,
    ):
        """Test enqueueing with custom priority"""
        task_id = embedding_ingestion_service.enqueue_artifact_embedding(
            artifact_id="art-001",
            feature_id="feat-001",
            phase=1,
            version=1,
            artifact_type="markdown",
            priority=10,
        )

        assert task_id == "task-123"
        call_args = mock_redis_queue.enqueue.call_args
        assert call_args[1]["priority"] == 10

    def test_enqueue_artifact_embedding_queue_error(
        self,
        embedding_ingestion_service,
        mock_redis_queue,
    ):
        """Test enqueueing with queue error"""
        mock_redis_queue.enqueue.side_effect = Exception("Queue error")

        with pytest.raises(EmbeddingIngestionError) as exc_info:
            embedding_ingestion_service.enqueue_artifact_embedding(
                artifact_id="art-001",
                feature_id="feat-001",
                phase=1,
                version=1,
                artifact_type="markdown",
            )

        assert exc_info.value.error_code == ErrorCode.INTERNAL_SERVER_ERROR

    def test_enqueue_multiple_artifacts(
        self,
        embedding_ingestion_service,
        mock_redis_queue,
    ):
        """Test enqueueing multiple artifacts"""
        mock_redis_queue.enqueue.side_effect = ["task-1", "task-2", "task-3"]

        task_ids = []
        for i in range(3):
            task_id = embedding_ingestion_service.enqueue_artifact_embedding(
                artifact_id=f"art-{i:03d}",
                feature_id="feat-001",
                phase=1,
                version=i + 1,
                artifact_type="markdown",
            )
            task_ids.append(task_id)

        assert task_ids == ["task-1", "task-2", "task-3"]
        assert mock_redis_queue.enqueue.call_count == 3


class TestProcessEmbeddingTask:
    """Tests for processing individual embedding tasks"""

    def test_process_embedding_task_success(
        self,
        embedding_ingestion_service,
        mock_db,
        mock_redis_queue,
        mock_embedding_service,
        sample_artifact_version,
    ):
        """Test successful embedding task processing"""
        # Mock database query
        mock_db.query.return_value.filter.return_value.first.return_value = (
            sample_artifact_version
        )

        task = {
            "id": "task-123",
            "data": {
                "artifact_id": "art-001",
                "feature_id": "feat-001",
                "phase": 1,
                "version": 1,
                "artifact_type": "markdown",
            },
        }

        result = embedding_ingestion_service.process_embedding_task(mock_db, task)

        assert result is True
        mock_embedding_service.ingest_artifact.assert_called_once()
        mock_redis_queue.mark_completed.assert_called_once_with("task-123")

    def test_process_embedding_task_artifact_not_found(
        self,
        embedding_ingestion_service,
        mock_db,
        mock_redis_queue,
    ):
        """Test processing when artifact version not found"""
        # Mock database query to return None
        mock_db.query.return_value.filter.return_value.first.return_value = None

        task = {
            "id": "task-123",
            "data": {
                "artifact_id": "art-001",
                "feature_id": "feat-001",
                "phase": 1,
                "version": 1,
                "artifact_type": "markdown",
            },
        }

        result = embedding_ingestion_service.process_embedding_task(mock_db, task)

        assert result is False
        mock_redis_queue.mark_failed.assert_called_once()

    def test_process_embedding_task_ingestion_failure(
        self,
        embedding_ingestion_service,
        mock_db,
        mock_redis_queue,
        mock_embedding_service,
        sample_artifact_version,
    ):
        """Test processing when embedding ingestion fails"""
        # Mock database query
        mock_db.query.return_value.filter.return_value.first.return_value = (
            sample_artifact_version
        )

        # Mock embedding service to fail
        mock_embedding_service.ingest_artifact.return_value = False

        task = {
            "id": "task-123",
            "data": {
                "artifact_id": "art-001",
                "feature_id": "feat-001",
                "phase": 1,
                "version": 1,
                "artifact_type": "markdown",
            },
        }

        result = embedding_ingestion_service.process_embedding_task(mock_db, task)

        assert result is False
        mock_redis_queue.mark_failed.assert_called_once()

    def test_process_embedding_task_exception(
        self,
        embedding_ingestion_service,
        mock_db,
        mock_redis_queue,
    ):
        """Test processing with exception"""
        # Mock database query to raise exception
        mock_db.query.side_effect = Exception("Database error")

        task = {
            "id": "task-123",
            "data": {
                "artifact_id": "art-001",
                "feature_id": "feat-001",
                "phase": 1,
                "version": 1,
                "artifact_type": "markdown",
            },
        }

        result = embedding_ingestion_service.process_embedding_task(mock_db, task)

        assert result is False
        mock_redis_queue.mark_failed.assert_called_once()


class TestProcessEmbeddingQueue:
    """Tests for processing embedding queue in batches"""

    def test_process_embedding_queue_empty(
        self,
        embedding_ingestion_service,
        mock_db,
        mock_redis_queue,
    ):
        """Test processing empty queue"""
        mock_redis_queue.dequeue.return_value = None
        mock_redis_queue.get_queue_size.return_value = 0
        mock_redis_queue.get_processing_size.return_value = 0
        mock_redis_queue.get_completed_size.return_value = 0

        stats = embedding_ingestion_service.process_embedding_queue(mock_db)

        assert stats["processed"] == 0
        assert stats["succeeded"] == 0
        assert stats["failed"] == 0
        assert stats["queue_size"] == 0

    def test_process_embedding_queue_single_task(
        self,
        embedding_ingestion_service,
        mock_db,
        mock_redis_queue,
        mock_embedding_service,
        sample_artifact_version,
    ):
        """Test processing queue with single task"""
        # Mock database query
        mock_db.query.return_value.filter.return_value.first.return_value = (
            sample_artifact_version
        )

        # Mock queue to return one task then None
        task = {
            "id": "task-123",
            "data": {
                "artifact_id": "art-001",
                "feature_id": "feat-001",
                "phase": 1,
                "version": 1,
                "artifact_type": "markdown",
            },
        }
        mock_redis_queue.dequeue.side_effect = [task, None]
        mock_redis_queue.get_queue_size.return_value = 0
        mock_redis_queue.get_processing_size.return_value = 0
        mock_redis_queue.get_completed_size.return_value = 1

        stats = embedding_ingestion_service.process_embedding_queue(mock_db)

        assert stats["processed"] == 1
        assert stats["succeeded"] == 1
        assert stats["failed"] == 0
        assert stats["completed_size"] == 1

    def test_process_embedding_queue_batch(
        self,
        embedding_ingestion_service,
        mock_db,
        mock_redis_queue,
        mock_embedding_service,
        sample_artifact_version,
    ):
        """Test processing queue with multiple tasks"""
        # Mock database query
        mock_db.query.return_value.filter.return_value.first.return_value = (
            sample_artifact_version
        )

        # Mock queue to return 3 tasks then None
        tasks = [
            {
                "id": f"task-{i:03d}",
                "data": {
                    "artifact_id": f"art-{i:03d}",
                    "feature_id": "feat-001",
                    "phase": 1,
                    "version": i + 1,
                    "artifact_type": "markdown",
                },
            }
            for i in range(3)
        ]
        mock_redis_queue.dequeue.side_effect = tasks + [None]
        mock_redis_queue.get_queue_size.return_value = 0
        mock_redis_queue.get_processing_size.return_value = 0
        mock_redis_queue.get_completed_size.return_value = 3

        stats = embedding_ingestion_service.process_embedding_queue(
            mock_db,
            batch_size=10,
        )

        assert stats["processed"] == 3
        assert stats["succeeded"] == 3
        assert stats["failed"] == 0
        assert stats["completed_size"] == 3

    def test_process_embedding_queue_with_failures(
        self,
        embedding_ingestion_service,
        mock_db,
        mock_redis_queue,
        mock_embedding_service,
        sample_artifact_version,
    ):
        """Test processing queue with some failures"""
        # Mock database query
        mock_db.query.return_value.filter.return_value.first.return_value = (
            sample_artifact_version
        )

        # Mock embedding service to fail on second task
        mock_embedding_service.ingest_artifact.side_effect = [True, False, True]

        # Mock queue to return 3 tasks then None
        tasks = [
            {
                "id": f"task-{i:03d}",
                "data": {
                    "artifact_id": f"art-{i:03d}",
                    "feature_id": "feat-001",
                    "phase": 1,
                    "version": i + 1,
                    "artifact_type": "markdown",
                },
            }
            for i in range(3)
        ]
        mock_redis_queue.dequeue.side_effect = tasks + [None]
        mock_redis_queue.get_queue_size.return_value = 0
        mock_redis_queue.get_processing_size.return_value = 0
        mock_redis_queue.get_completed_size.return_value = 2

        stats = embedding_ingestion_service.process_embedding_queue(
            mock_db,
            batch_size=10,
        )

        assert stats["processed"] == 3
        assert stats["succeeded"] == 2
        assert stats["failed"] == 1

    def test_process_embedding_queue_batch_size_limit(
        self,
        embedding_ingestion_service,
        mock_db,
        mock_redis_queue,
        mock_embedding_service,
        sample_artifact_version,
    ):
        """Test that batch size limit is respected"""
        # Mock database query
        mock_db.query.return_value.filter.return_value.first.return_value = (
            sample_artifact_version
        )

        # Mock queue to return many tasks
        tasks = [
            {
                "id": f"task-{i:03d}",
                "data": {
                    "artifact_id": f"art-{i:03d}",
                    "feature_id": "feat-001",
                    "phase": 1,
                    "version": i + 1,
                    "artifact_type": "markdown",
                },
            }
            for i in range(20)
        ]
        mock_redis_queue.dequeue.side_effect = tasks + [None]
        mock_redis_queue.get_queue_size.return_value = 10
        mock_redis_queue.get_processing_size.return_value = 0
        mock_redis_queue.get_completed_size.return_value = 10

        stats = embedding_ingestion_service.process_embedding_queue(
            mock_db,
            batch_size=5,
        )

        # Should only process 5 tasks due to batch_size limit
        assert stats["processed"] == 5
        assert stats["succeeded"] == 5


class TestQueueStatus:
    """Tests for queue status and management"""

    def test_get_queue_status(
        self,
        embedding_ingestion_service,
        mock_redis_queue,
    ):
        """Test getting queue status"""
        mock_redis_queue.get_queue_size.return_value = 5
        mock_redis_queue.get_processing_size.return_value = 2
        mock_redis_queue.get_completed_size.return_value = 10

        status = embedding_ingestion_service.get_queue_status()

        assert status["queue_size"] == 5
        assert status["processing_size"] == 2
        assert status["completed_size"] == 10
        assert "timestamp" in status

    def test_get_queue_status_error(
        self,
        embedding_ingestion_service,
        mock_redis_queue,
    ):
        """Test getting queue status with error"""
        mock_redis_queue.get_queue_size.side_effect = Exception("Redis error")

        status = embedding_ingestion_service.get_queue_status()

        assert status == {}

    def test_clear_queue(
        self,
        embedding_ingestion_service,
        mock_redis_queue,
    ):
        """Test clearing queue"""
        result = embedding_ingestion_service.clear_queue()

        assert result is True
        mock_redis_queue.clear_queue.assert_called_once()

    def test_clear_queue_error(
        self,
        embedding_ingestion_service,
        mock_redis_queue,
    ):
        """Test clearing queue with error"""
        mock_redis_queue.clear_queue.side_effect = Exception("Redis error")

        result = embedding_ingestion_service.clear_queue()

        assert result is False


class TestGlobalServiceInstance:
    """Tests for global service instance management"""

    def test_get_artifact_embedding_ingestion_service(self):
        """Test getting global service instance"""
        reset_artifact_embedding_ingestion_service()

        service1 = get_artifact_embedding_ingestion_service()
        service2 = get_artifact_embedding_ingestion_service()

        # Should return same instance
        assert service1 is service2

    def test_reset_artifact_embedding_ingestion_service(self):
        """Test resetting global service instance"""
        reset_artifact_embedding_ingestion_service()

        service1 = get_artifact_embedding_ingestion_service()
        reset_artifact_embedding_ingestion_service()
        service2 = get_artifact_embedding_ingestion_service()

        # Should be different instances
        assert service1 is not service2
