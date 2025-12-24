"""
Tests for Embedding Worker
Tests background worker for processing artifact embedding tasks
"""

import pytest
import time
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime

from embedding_worker import EmbeddingWorker
from models import ArtifactVersion


@pytest.fixture
def mock_embedding_service():
    """Create mock embedding ingestion service"""
    service = Mock()
    service.process_embedding_queue = Mock(
        return_value={
            "processed": 0,
            "succeeded": 0,
            "failed": 0,
            "queue_size": 0,
            "processing_size": 0,
            "completed_size": 0,
        }
    )
    return service


@pytest.fixture
def mock_db():
    """Create mock database session"""
    db = Mock()
    return db


@pytest.fixture
def embedding_worker(mock_embedding_service, monkeypatch):
    """Create embedding worker with mocked dependencies"""
    monkeypatch.setattr(
        "embedding_worker.get_artifact_embedding_ingestion_service",
        lambda: mock_embedding_service,
    )

    worker = EmbeddingWorker(
        batch_size=10,
        poll_interval=1,  # Short interval for testing
    )
    return worker


class TestEmbeddingWorkerInitialization:
    """Tests for embedding worker initialization"""

    def test_worker_initialization(self, embedding_worker):
        """Test worker initialization"""
        assert embedding_worker.batch_size == 10
        assert embedding_worker.poll_interval == 1
        assert embedding_worker.max_retries == 3
        assert embedding_worker.running is False
        assert embedding_worker.total_processed == 0
        assert embedding_worker.total_succeeded == 0
        assert embedding_worker.total_failed == 0

    def test_worker_custom_parameters(self, mock_embedding_service, monkeypatch):
        """Test worker with custom parameters"""
        monkeypatch.setattr(
            "embedding_worker.get_artifact_embedding_ingestion_service",
            lambda: mock_embedding_service,
        )

        worker = EmbeddingWorker(
            batch_size=20,
            poll_interval=10,
            max_retries=5,
        )

        assert worker.batch_size == 20
        assert worker.poll_interval == 10
        assert worker.max_retries == 5


class TestProcessBatch:
    """Tests for batch processing"""

    def test_process_batch_empty_queue(
        self,
        embedding_worker,
        mock_embedding_service,
        mock_db,
    ):
        """Test processing empty queue"""
        mock_embedding_service.process_embedding_queue.return_value = {
            "processed": 0,
            "succeeded": 0,
            "failed": 0,
            "queue_size": 0,
            "processing_size": 0,
            "completed_size": 0,
        }

        result = embedding_worker.process_batch(mock_db)

        assert result is False
        assert embedding_worker.total_processed == 0

    def test_process_batch_with_tasks(
        self,
        embedding_worker,
        mock_embedding_service,
        mock_db,
    ):
        """Test processing batch with tasks"""
        mock_embedding_service.process_embedding_queue.return_value = {
            "processed": 5,
            "succeeded": 5,
            "failed": 0,
            "queue_size": 0,
            "processing_size": 0,
            "completed_size": 5,
        }

        result = embedding_worker.process_batch(mock_db)

        assert result is True
        assert embedding_worker.total_processed == 5
        assert embedding_worker.total_succeeded == 5
        assert embedding_worker.total_failed == 0

    def test_process_batch_with_failures(
        self,
        embedding_worker,
        mock_embedding_service,
        mock_db,
    ):
        """Test processing batch with some failures"""
        mock_embedding_service.process_embedding_queue.return_value = {
            "processed": 10,
            "succeeded": 8,
            "failed": 2,
            "queue_size": 5,
            "processing_size": 0,
            "completed_size": 8,
        }

        result = embedding_worker.process_batch(mock_db)

        assert result is True
        assert embedding_worker.total_processed == 10
        assert embedding_worker.total_succeeded == 8
        assert embedding_worker.total_failed == 2

    def test_process_batch_multiple_calls(
        self,
        embedding_worker,
        mock_embedding_service,
        mock_db,
    ):
        """Test multiple batch processing calls"""
        mock_embedding_service.process_embedding_queue.side_effect = [
            {
                "processed": 5,
                "succeeded": 5,
                "failed": 0,
                "queue_size": 5,
                "processing_size": 0,
                "completed_size": 5,
            },
            {
                "processed": 3,
                "succeeded": 3,
                "failed": 0,
                "queue_size": 2,
                "processing_size": 0,
                "completed_size": 8,
            },
        ]

        result1 = embedding_worker.process_batch(mock_db)
        result2 = embedding_worker.process_batch(mock_db)

        assert result1 is True
        assert result2 is True
        assert embedding_worker.total_processed == 8
        assert embedding_worker.total_succeeded == 8

    def test_process_batch_error(
        self,
        embedding_worker,
        mock_embedding_service,
        mock_db,
    ):
        """Test batch processing with error"""
        mock_embedding_service.process_embedding_queue.side_effect = Exception(
            "Processing error"
        )

        result = embedding_worker.process_batch(mock_db)

        assert result is False
        assert embedding_worker.total_processed == 0


class TestWorkerStats:
    """Tests for worker statistics"""

    def test_get_stats_initial(self, embedding_worker):
        """Test getting initial stats"""
        stats = embedding_worker.get_stats()

        assert stats["total_processed"] == 0
        assert stats["total_succeeded"] == 0
        assert stats["total_failed"] == 0
        assert stats["running"] is False

    def test_get_stats_after_processing(
        self,
        embedding_worker,
        mock_embedding_service,
        mock_db,
    ):
        """Test getting stats after processing"""
        mock_embedding_service.process_embedding_queue.return_value = {
            "processed": 10,
            "succeeded": 8,
            "failed": 2,
            "queue_size": 0,
            "processing_size": 0,
            "completed_size": 8,
        }

        embedding_worker.process_batch(mock_db)
        stats = embedding_worker.get_stats()

        assert stats["total_processed"] == 10
        assert stats["total_succeeded"] == 8
        assert stats["total_failed"] == 2
        assert stats["running"] is False


class TestWorkerControl:
    """Tests for worker control (start/stop)"""

    def test_worker_stop(self, embedding_worker):
        """Test stopping worker"""
        embedding_worker.running = True
        embedding_worker.stop()

        assert embedding_worker.running is False

    def test_worker_run_with_timeout(
        self,
        embedding_worker,
        mock_embedding_service,
        mock_db,
        monkeypatch,
    ):
        """Test worker run with timeout"""
        # Mock SessionLocal to return mock_db
        mock_session_local = Mock(return_value=mock_db)
        monkeypatch.setattr("embedding_worker.SessionLocal", mock_session_local)

        # Mock process_embedding_queue to return empty queue after first call
        mock_embedding_service.process_embedding_queue.side_effect = [
            {
                "processed": 0,
                "succeeded": 0,
                "failed": 0,
                "queue_size": 0,
                "processing_size": 0,
                "completed_size": 0,
            }
        ]

        # Run worker with timeout
        import threading

        def run_worker():
            embedding_worker.run()

        thread = threading.Thread(target=run_worker, daemon=True)
        thread.start()

        # Give worker time to start
        time.sleep(0.1)

        # Stop worker
        embedding_worker.stop()

        # Wait for thread to finish
        thread.join(timeout=2)

        assert embedding_worker.running is False

    def test_worker_run_multiple_batches(
        self,
        embedding_worker,
        mock_embedding_service,
        mock_db,
        monkeypatch,
    ):
        """Test worker processing multiple batches"""
        # Mock SessionLocal to return mock_db
        mock_session_local = Mock(return_value=mock_db)
        monkeypatch.setattr("embedding_worker.SessionLocal", mock_session_local)

        # Mock process_embedding_queue to return tasks then empty
        mock_embedding_service.process_embedding_queue.side_effect = [
            {
                "processed": 5,
                "succeeded": 5,
                "failed": 0,
                "queue_size": 5,
                "processing_size": 0,
                "completed_size": 5,
            },
            {
                "processed": 3,
                "succeeded": 3,
                "failed": 0,
                "queue_size": 0,
                "processing_size": 0,
                "completed_size": 8,
            },
        ]

        # Run worker with timeout
        import threading

        def run_worker():
            embedding_worker.run()

        thread = threading.Thread(target=run_worker, daemon=True)
        thread.start()

        # Give worker time to process
        time.sleep(0.5)

        # Stop worker
        embedding_worker.stop()

        # Wait for thread to finish
        thread.join(timeout=2)

        assert embedding_worker.total_processed == 8
        assert embedding_worker.total_succeeded == 8


class TestWorkerIntegration:
    """Integration tests for worker"""

    def test_worker_batch_size_parameter(
        self,
        embedding_worker,
        mock_embedding_service,
        mock_db,
    ):
        """Test that batch size is passed to service"""
        mock_embedding_service.process_embedding_queue.return_value = {
            "processed": 0,
            "succeeded": 0,
            "failed": 0,
            "queue_size": 0,
            "processing_size": 0,
            "completed_size": 0,
        }

        embedding_worker.process_batch(mock_db)

        # Verify batch_size was passed
        call_args = mock_embedding_service.process_embedding_queue.call_args
        assert call_args[1]["batch_size"] == 10

    def test_worker_accumulates_stats(
        self,
        embedding_worker,
        mock_embedding_service,
        mock_db,
    ):
        """Test that worker accumulates statistics across batches"""
        mock_embedding_service.process_embedding_queue.side_effect = [
            {
                "processed": 5,
                "succeeded": 4,
                "failed": 1,
                "queue_size": 5,
                "processing_size": 0,
                "completed_size": 4,
            },
            {
                "processed": 3,
                "succeeded": 3,
                "failed": 0,
                "queue_size": 2,
                "processing_size": 0,
                "completed_size": 7,
            },
            {
                "processed": 2,
                "succeeded": 1,
                "failed": 1,
                "queue_size": 0,
                "processing_size": 0,
                "completed_size": 8,
            },
        ]

        embedding_worker.process_batch(mock_db)
        embedding_worker.process_batch(mock_db)
        embedding_worker.process_batch(mock_db)

        assert embedding_worker.total_processed == 10
        assert embedding_worker.total_succeeded == 8
        assert embedding_worker.total_failed == 2
