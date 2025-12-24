"""
Tests for artifact embedding service.

Tests cover:
- Artifact ingestion
- Semantic similarity search
- LLM context preparation
- Artifact drift detection
- Collection statistics
"""

import pytest
from unittest.mock import Mock, patch
from embedding_service import EmbeddingService, get_embedding_service


@pytest.fixture
def embedding_service():
    """Create an embedding service instance for testing."""
    service = EmbeddingService()
    return service


@pytest.fixture
def mock_chromadb_client():
    """Create a mock ChromaDB client."""
    client = Mock()
    return client


class TestArtifactIngestion:
    """Test artifact ingestion into ChromaDB."""

    @patch("embedding_service.get_chromadb_client")
    def test_ingest_artifact_success(self, mock_get_client, mock_chromadb_client):
        """Test successful artifact ingestion."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.add_artifact.return_value = True

        service = EmbeddingService()
        result = service.ingest_artifact(
            artifact_id="art-001",
            artifact_content="# Requirements\n\nTest artifact",
            feature_id="feat-001",
            phase="1",
            version=1,
            artifact_type="markdown",
        )

        assert result is True
        mock_chromadb_client.add_artifact.assert_called_once()

    @patch("embedding_service.get_chromadb_client")
    def test_ingest_artifact_failure(self, mock_get_client, mock_chromadb_client):
        """Test artifact ingestion failure."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.add_artifact.return_value = False

        service = EmbeddingService()
        result = service.ingest_artifact(
            artifact_id="art-001",
            artifact_content="test",
            feature_id="feat-001",
            phase="1",
            version=1,
            artifact_type="markdown",
        )

        assert result is False

    @patch("embedding_service.get_chromadb_client")
    def test_ingest_artifact_exception(self, mock_get_client, mock_chromadb_client):
        """Test artifact ingestion with exception."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.add_artifact.side_effect = Exception("ChromaDB error")

        service = EmbeddingService()
        result = service.ingest_artifact(
            artifact_id="art-001",
            artifact_content="test",
            feature_id="feat-001",
            phase="1",
            version=1,
            artifact_type="markdown",
        )

        assert result is False


class TestSimilaritySearch:
    """Test semantic similarity search."""

    @patch("embedding_service.get_chromadb_client")
    def test_find_similar_artifacts_success(self, mock_get_client, mock_chromadb_client):
        """Test successful similarity search."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.similarity_search.return_value = [
            (
                "Similar artifact 1",
                0.9,
                {
                    "artifact_id": "art-001",
                    "feature_id": "feat-001",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                },
            ),
            (
                "Similar artifact 2",
                0.8,
                {
                    "artifact_id": "art-002",
                    "feature_id": "feat-002",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                },
            ),
        ]

        service = EmbeddingService()
        results = service.find_similar_artifacts("test query", k=2)

        assert len(results) == 2
        assert results[0]["artifact_id"] == "art-001"
        assert results[0]["similarity_score"] == 0.9
        assert results[1]["artifact_id"] == "art-002"
        assert results[1]["similarity_score"] == 0.8

    @patch("embedding_service.get_chromadb_client")
    def test_find_similar_artifacts_with_phase_filter(self, mock_get_client, mock_chromadb_client):
        """Test similarity search with phase filter."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.similarity_search.return_value = [
            (
                "Phase 1 artifact",
                0.9,
                {
                    "artifact_id": "art-001",
                    "feature_id": "feat-001",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                },
            ),
        ]

        service = EmbeddingService()
        results = service.find_similar_artifacts("test query", k=3, phase_filter="1")

        assert len(results) == 1
        assert results[0]["phase"] == "1"
        mock_chromadb_client.similarity_search.assert_called_once_with(
            query="test query", k=3, phase_filter="1"
        )

    @patch("embedding_service.get_chromadb_client")
    def test_find_similar_artifacts_empty_results(self, mock_get_client, mock_chromadb_client):
        """Test similarity search with no results."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.similarity_search.return_value = []

        service = EmbeddingService()
        results = service.find_similar_artifacts("test query")

        assert results == []

    @patch("embedding_service.get_chromadb_client")
    def test_find_similar_artifacts_exception(self, mock_get_client, mock_chromadb_client):
        """Test similarity search with exception."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.similarity_search.side_effect = Exception("Search error")

        service = EmbeddingService()
        results = service.find_similar_artifacts("test query")

        assert results == []


class TestLLMContextPreparation:
    """Test LLM context preparation from similar artifacts."""

    @patch("embedding_service.get_chromadb_client")
    def test_get_context_for_llm_success(self, mock_get_client, mock_chromadb_client):
        """Test successful LLM context preparation."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.similarity_search.return_value = [
            (
                "Similar artifact 1 content",
                0.9,
                {
                    "artifact_id": "art-001",
                    "feature_id": "feat-001",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                },
            ),
        ]

        service = EmbeddingService()
        context = service.get_context_for_llm(
            feature_description="Test feature",
            phase="1",
            k=3,
        )

        assert "similar artifacts" in context.lower()
        assert "feat-001" in context
        assert "90.00%" in context  # Similarity score formatted as percentage

    @patch("embedding_service.get_chromadb_client")
    def test_get_context_for_llm_no_results(self, mock_get_client, mock_chromadb_client):
        """Test LLM context preparation with no similar artifacts."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.similarity_search.return_value = []

        service = EmbeddingService()
        context = service.get_context_for_llm(
            feature_description="Test feature",
            phase="1",
        )

        assert context == ""

    @patch("embedding_service.get_chromadb_client")
    def test_get_context_for_llm_exception(self, mock_get_client, mock_chromadb_client):
        """Test LLM context preparation with exception."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.similarity_search.side_effect = Exception("Search error")

        service = EmbeddingService()
        context = service.get_context_for_llm(
            feature_description="Test feature",
            phase="1",
        )

        assert context == ""


class TestDriftDetection:
    """Test artifact drift detection."""

    @patch("embedding_service.get_chromadb_client")
    def test_detect_drift_no_drift(self, mock_get_client, mock_chromadb_client):
        """Test drift detection when no drift is detected."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.similarity_search.return_value = [
            (
                "Similar artifact",
                0.85,
                {
                    "artifact_id": "art-001",
                    "feature_id": "feat-001",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                },
            ),
            (
                "Similar artifact 2",
                0.80,
                {
                    "artifact_id": "art-002",
                    "feature_id": "feat-002",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                },
            ),
        ]

        service = EmbeddingService()
        is_drift, avg_similarity = service.detect_drift(
            new_artifact_content="New artifact content",
            phase="1",
            similarity_threshold=0.7,
        )

        assert is_drift is False
        assert avg_similarity == 0.825  # (0.85 + 0.80) / 2

    @patch("embedding_service.get_chromadb_client")
    def test_detect_drift_detected(self, mock_get_client, mock_chromadb_client):
        """Test drift detection when drift is detected."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.similarity_search.return_value = [
            (
                "Similar artifact",
                0.5,
                {
                    "artifact_id": "art-001",
                    "feature_id": "feat-001",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                },
            ),
        ]

        service = EmbeddingService()
        is_drift, avg_similarity = service.detect_drift(
            new_artifact_content="Completely different artifact",
            phase="1",
            similarity_threshold=0.7,
        )

        assert is_drift is True
        assert avg_similarity == 0.5

    @patch("embedding_service.get_chromadb_client")
    def test_detect_drift_no_historical_artifacts(self, mock_get_client, mock_chromadb_client):
        """Test drift detection with no historical artifacts."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.similarity_search.return_value = []

        service = EmbeddingService()
        is_drift, avg_similarity = service.detect_drift(
            new_artifact_content="New artifact",
            phase="1",
        )

        assert is_drift is False
        assert avg_similarity == 0.0

    @patch("embedding_service.get_chromadb_client")
    def test_detect_drift_exception(self, mock_get_client, mock_chromadb_client):
        """Test drift detection with exception."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.similarity_search.side_effect = Exception("Search error")

        service = EmbeddingService()
        is_drift, avg_similarity = service.detect_drift(
            new_artifact_content="New artifact",
            phase="1",
        )

        assert is_drift is False
        assert avg_similarity == 0.0


class TestCollectionStats:
    """Test collection statistics."""

    @patch("embedding_service.get_chromadb_client")
    def test_get_collection_stats_success(self, mock_get_client, mock_chromadb_client):
        """Test successful collection stats retrieval."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.get_collection_stats.return_value = {
            "collection_name": "artifacts",
            "artifact_count": 42,
            "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
            "embedding_dimension": 384,
        }

        service = EmbeddingService()
        stats = service.get_collection_stats()

        assert stats["artifact_count"] == 42
        assert stats["embedding_dimension"] == 384

    @patch("embedding_service.get_chromadb_client")
    def test_get_collection_stats_exception(self, mock_get_client, mock_chromadb_client):
        """Test collection stats retrieval with exception."""
        mock_get_client.return_value = mock_chromadb_client
        mock_chromadb_client.get_collection_stats.side_effect = Exception("Stats error")

        service = EmbeddingService()
        stats = service.get_collection_stats()

        assert stats == {}


class TestGlobalService:
    """Test global service instance management."""

    @patch("embedding_service.EmbeddingService")
    def test_get_embedding_service_singleton(self, mock_service_class):
        """Test that get_embedding_service returns singleton instance."""
        # Reset the global instance
        import embedding_service as module

        module._embedding_service = None

        mock_instance = Mock()
        mock_service_class.return_value = mock_instance

        service1 = get_embedding_service()
        service2 = get_embedding_service()

        assert service1 is service2
        mock_service_class.assert_called_once()
