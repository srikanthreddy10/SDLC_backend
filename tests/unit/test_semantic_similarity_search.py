"""
Tests for Semantic Similarity Search Service.

Tests cover:
- Semantic similarity search with LangChain VectorStore
- Top-N similar artifact retrieval
- Context injection for LLM prompts
- Batch similarity search
- Similarity statistics
- Error handling and edge cases
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from semantic_similarity_search import (
    SemanticSimilaritySearchService,
    get_semantic_similarity_search_service,
)


class TestSemanticSimilaritySearch:
    """Test semantic similarity search functionality."""

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_similarity_search_success(self, mock_get_embedding, mock_get_chromadb):
        """Test successful similarity search."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        # Mock ChromaDB similarity search results
        mock_chromadb_client.similarity_search.return_value = [
            (
                "Similar artifact 1 content",
                0.85,
                {
                    "artifact_id": "art1",
                    "feature_id": "feat1",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-01T00:00:00Z",
                },
            ),
            (
                "Similar artifact 2 content",
                0.75,
                {
                    "artifact_id": "art2",
                    "feature_id": "feat2",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-02T00:00:00Z",
                },
            ),
        ]

        service = SemanticSimilaritySearchService()
        results = service.similarity_search("test query", k=2)

        assert len(results) == 2
        assert results[0]["similarity_score"] == 0.85
        assert results[0]["artifact_id"] == "art1"
        assert results[1]["similarity_score"] == 0.75
        assert results[1]["artifact_id"] == "art2"
        mock_chromadb_client.similarity_search.assert_called_once_with(
            query="test query", k=2, phase_filter=None
        )

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_similarity_search_with_phase_filter(self, mock_get_embedding, mock_get_chromadb):
        """Test similarity search with phase filter."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        mock_chromadb_client.similarity_search.return_value = [
            (
                "Phase 1 artifact",
                0.9,
                {
                    "artifact_id": "art1",
                    "feature_id": "feat1",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-01T00:00:00Z",
                },
            ),
        ]

        service = SemanticSimilaritySearchService()
        results = service.similarity_search("test query", k=3, phase_filter="1")

        assert len(results) == 1
        assert results[0]["phase"] == "1"
        mock_chromadb_client.similarity_search.assert_called_once_with(
            query="test query", k=3, phase_filter="1"
        )

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_similarity_search_with_min_similarity_threshold(
        self, mock_get_embedding, mock_get_chromadb
    ):
        """Test similarity search with minimum similarity threshold."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        mock_chromadb_client.similarity_search.return_value = [
            (
                "High similarity artifact",
                0.9,
                {
                    "artifact_id": "art1",
                    "feature_id": "feat1",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-01T00:00:00Z",
                },
            ),
            (
                "Low similarity artifact",
                0.5,
                {
                    "artifact_id": "art2",
                    "feature_id": "feat2",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-02T00:00:00Z",
                },
            ),
        ]

        service = SemanticSimilaritySearchService()
        results = service.similarity_search("test query", k=2, min_similarity=0.7)

        assert len(results) == 1
        assert results[0]["similarity_score"] == 0.9

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_similarity_search_empty_query(self, mock_get_embedding, mock_get_chromadb):
        """Test similarity search with empty query."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        service = SemanticSimilaritySearchService()
        results = service.similarity_search("", k=3)

        assert results == []
        mock_chromadb_client.similarity_search.assert_not_called()

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_similarity_search_no_results(self, mock_get_embedding, mock_get_chromadb):
        """Test similarity search with no results."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        mock_chromadb_client.similarity_search.return_value = []

        service = SemanticSimilaritySearchService()
        results = service.similarity_search("test query", k=3)

        assert results == []

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_similarity_search_exception(self, mock_get_embedding, mock_get_chromadb):
        """Test similarity search with exception."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        mock_chromadb_client.similarity_search.side_effect = Exception("Search error")

        service = SemanticSimilaritySearchService()
        results = service.similarity_search("test query", k=3)

        assert results == []


class TestTopNSimilarArtifacts:
    """Test top-N similar artifact retrieval."""

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_get_top_n_similar_artifacts_sorted(self, mock_get_embedding, mock_get_chromadb):
        """Test that top-N artifacts are sorted by similarity score."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        # Return unsorted results
        mock_chromadb_client.similarity_search.return_value = [
            (
                "Medium similarity",
                0.7,
                {
                    "artifact_id": "art2",
                    "feature_id": "feat2",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-02T00:00:00Z",
                },
            ),
            (
                "High similarity",
                0.9,
                {
                    "artifact_id": "art1",
                    "feature_id": "feat1",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-01T00:00:00Z",
                },
            ),
        ]

        service = SemanticSimilaritySearchService()
        results = service.get_top_n_similar_artifacts("test query", n=2)

        # Should be sorted by similarity score (descending)
        assert len(results) == 2
        assert results[0]["similarity_score"] == 0.9
        assert results[1]["similarity_score"] == 0.7

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_get_top_n_similar_artifacts_with_phase(self, mock_get_embedding, mock_get_chromadb):
        """Test top-N retrieval with phase filter."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        mock_chromadb_client.similarity_search.return_value = [
            (
                "Phase 2 artifact",
                0.85,
                {
                    "artifact_id": "art1",
                    "feature_id": "feat1",
                    "phase": "2",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-01T00:00:00Z",
                },
            ),
        ]

        service = SemanticSimilaritySearchService()
        results = service.get_top_n_similar_artifacts("test query", n=3, phase="2")

        assert len(results) == 1
        assert results[0]["phase"] == "2"


class TestContextInjection:
    """Test context injection for LLM prompts."""

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_inject_context_into_prompt_success(self, mock_get_embedding, mock_get_chromadb):
        """Test successful context injection."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        mock_chromadb_client.similarity_search.return_value = [
            (
                "Similar artifact 1 content",
                0.85,
                {
                    "artifact_id": "art1",
                    "feature_id": "feat1",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-01T00:00:00Z",
                },
            ),
            (
                "Similar artifact 2 content",
                0.75,
                {
                    "artifact_id": "art2",
                    "feature_id": "feat2",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-02T00:00:00Z",
                },
            ),
        ]

        service = SemanticSimilaritySearchService()
        context = service.inject_context_into_prompt("test feature", phase="1", k=2)

        assert "similar artifacts from past features" in context.lower()
        assert "feat1" in context
        assert "feat2" in context
        assert "85" in context
        assert "75" in context

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_inject_context_with_full_content(self, mock_get_embedding, mock_get_chromadb):
        """Test context injection with full artifact content."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        mock_chromadb_client.similarity_search.return_value = [
            (
                "Full artifact content here",
                0.9,
                {
                    "artifact_id": "art1",
                    "feature_id": "feat1",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-01T00:00:00Z",
                },
            ),
        ]

        service = SemanticSimilaritySearchService()
        context = service.inject_context_into_prompt(
            "test feature", phase="1", k=1, include_full_content=True
        )

        assert "Full artifact content here" in context

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_inject_context_no_similar_artifacts(self, mock_get_embedding, mock_get_chromadb):
        """Test context injection with no similar artifacts."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        mock_chromadb_client.similarity_search.return_value = []

        service = SemanticSimilaritySearchService()
        context = service.inject_context_into_prompt("test feature", phase="1", k=3)

        assert context == ""


class TestBatchSimilaritySearch:
    """Test batch similarity search."""

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_batch_similarity_search_success(self, mock_get_embedding, mock_get_chromadb):
        """Test successful batch similarity search."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        # Mock results for each query
        mock_chromadb_client.similarity_search.side_effect = [
            [
                (
                    "Result 1",
                    0.9,
                    {
                        "artifact_id": "art1",
                        "feature_id": "feat1",
                        "phase": "1",
                        "version": "1",
                        "artifact_type": "markdown",
                        "timestamp": "2024-01-01T00:00:00Z",
                    },
                ),
            ],
            [
                (
                    "Result 2",
                    0.85,
                    {
                        "artifact_id": "art2",
                        "feature_id": "feat2",
                        "phase": "1",
                        "version": "1",
                        "artifact_type": "markdown",
                        "timestamp": "2024-01-02T00:00:00Z",
                    },
                ),
            ],
        ]

        service = SemanticSimilaritySearchService()
        results = service.batch_similarity_search(["query1", "query2"], k=3)

        assert len(results) == 2
        assert len(results[0]) == 1
        assert len(results[1]) == 1
        assert results[0][0]["artifact_id"] == "art1"
        assert results[1][0]["artifact_id"] == "art2"

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_batch_similarity_search_empty_queries(self, mock_get_embedding, mock_get_chromadb):
        """Test batch similarity search with empty queries list."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        service = SemanticSimilaritySearchService()
        results = service.batch_similarity_search([], k=3)

        assert results == []


class TestSimilarityStatistics:
    """Test similarity statistics computation."""

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_get_similarity_statistics_success(self, mock_get_embedding, mock_get_chromadb):
        """Test successful similarity statistics computation."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        mock_chromadb_client.similarity_search.return_value = [
            (
                "Artifact 1",
                0.9,
                {
                    "artifact_id": "art1",
                    "feature_id": "feat1",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-01T00:00:00Z",
                },
            ),
            (
                "Artifact 2",
                0.8,
                {
                    "artifact_id": "art2",
                    "feature_id": "feat2",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-02T00:00:00Z",
                },
            ),
            (
                "Artifact 3",
                0.7,
                {
                    "artifact_id": "art3",
                    "feature_id": "feat3",
                    "phase": "1",
                    "version": "1",
                    "artifact_type": "markdown",
                    "timestamp": "2024-01-03T00:00:00Z",
                },
            ),
        ]

        service = SemanticSimilaritySearchService()
        stats = service.get_similarity_statistics("test query", k=10)

        assert stats["result_count"] == 3
        assert stats["mean_similarity"] == pytest.approx(0.8, rel=0.01)
        assert stats["min_similarity"] == 0.7
        assert stats["max_similarity"] == 0.9
        assert stats["std_dev"] > 0

    @patch("semantic_similarity_search.get_chromadb_client")
    @patch("semantic_similarity_search.get_embedding_service")
    def test_get_similarity_statistics_no_results(self, mock_get_embedding, mock_get_chromadb):
        """Test similarity statistics with no results."""
        mock_chromadb_client = Mock()
        mock_get_chromadb.return_value = mock_chromadb_client

        mock_embedding_service = Mock()
        mock_get_embedding.return_value = mock_embedding_service

        mock_chromadb_client.similarity_search.return_value = []

        service = SemanticSimilaritySearchService()
        stats = service.get_similarity_statistics("test query", k=10)

        assert stats["result_count"] == 0
        assert stats["mean_similarity"] == 0.0
        assert stats["min_similarity"] == 0.0
        assert stats["max_similarity"] == 0.0


class TestGlobalServiceInstance:
    """Test global service instance management."""

    def test_get_semantic_similarity_search_service_singleton(self):
        """Test that get_semantic_similarity_search_service returns singleton."""
        service1 = get_semantic_similarity_search_service()
        service2 = get_semantic_similarity_search_service()

        assert service1 is service2
