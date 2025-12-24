"""
Tests for ChromaDB client and LangChain VectorStore integration.

Tests cover:
- ChromaDB client initialization
- Artifact embedding and storage
- Semantic similarity search
- Artifact retrieval and deletion
- Collection statistics
"""

import pytest
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
from chromadb_client import ChromaDBClient, get_chromadb_client, init_chromadb


@pytest.fixture
def chromadb_client():
    """Create a ChromaDB client instance for testing."""
    client = ChromaDBClient()
    return client


@pytest.fixture
def mock_settings():
    """Create mock settings for ChromaDB."""
    settings = Mock()
    settings.chromadb.host = "localhost"
    settings.chromadb.port = 8000
    return settings


class TestChromaDBClientInitialization:
    """Test ChromaDB client initialization."""

    @patch("chromadb_client.get_settings")
    @patch("chromadb_client.HuggingFaceEmbeddings")
    @patch("chromadb_client.Chroma")
    def test_initialize_success(self, mock_chroma, mock_embeddings, mock_get_settings, mock_settings):
        """Test successful ChromaDB client initialization."""
        mock_get_settings.return_value = mock_settings
        mock_embeddings_instance = Mock()
        mock_embeddings.return_value = mock_embeddings_instance
        mock_vector_store = Mock()
        mock_chroma.return_value = mock_vector_store

        client = ChromaDBClient()
        result = client.initialize()

        assert result is True
        assert client.embeddings is not None
        assert client.vector_store is not None
        mock_embeddings.assert_called_once()
        mock_chroma.assert_called_once()

    @patch("chromadb_client.get_settings")
    @patch("chromadb_client.HuggingFaceEmbeddings")
    def test_initialize_embeddings_failure(self, mock_embeddings, mock_get_settings, mock_settings):
        """Test initialization failure when embeddings model fails to load."""
        mock_get_settings.return_value = mock_settings
        mock_embeddings.side_effect = Exception("Model loading failed")

        client = ChromaDBClient()
        result = client.initialize()

        assert result is False
        assert client.embeddings is None

    @patch("chromadb_client.get_settings")
    @patch("chromadb_client.HuggingFaceEmbeddings")
    @patch("chromadb_client.Chroma")
    def test_initialize_chroma_failure(self, mock_chroma, mock_embeddings, mock_get_settings, mock_settings):
        """Test initialization failure when ChromaDB connection fails."""
        mock_get_settings.return_value = mock_settings
        mock_embeddings_instance = Mock()
        mock_embeddings.return_value = mock_embeddings_instance
        mock_chroma.side_effect = Exception("ChromaDB connection failed")

        client = ChromaDBClient()
        result = client.initialize()

        assert result is False
        assert client.vector_store is None


class TestArtifactEmbedding:
    """Test artifact embedding and storage."""

    @patch("chromadb_client.get_settings")
    @patch("chromadb_client.HuggingFaceEmbeddings")
    @patch("chromadb_client.Chroma")
    def test_add_artifact_success(self, mock_chroma, mock_embeddings, mock_get_settings, mock_settings):
        """Test successful artifact addition to ChromaDB."""
        mock_get_settings.return_value = mock_settings
        mock_embeddings_instance = Mock()
        mock_embeddings.return_value = mock_embeddings_instance
        mock_vector_store = Mock()
        mock_chroma.return_value = mock_vector_store

        client = ChromaDBClient()
        client.initialize()

        artifact_content = "# Requirements\n\nThis is a test artifact."
        result = client.add_artifact(
            artifact_id="art-001",
            artifact_content=artifact_content,
            feature_id="feat-001",
            phase="1",
            version=1,
            artifact_type="markdown",
            timestamp="2024-01-01T00:00:00Z",
        )

        assert result is True
        mock_vector_store.add_texts.assert_called_once()

    def test_add_artifact_not_initialized(self, chromadb_client):
        """Test artifact addition fails when client not initialized."""
        result = chromadb_client.add_artifact(
            artifact_id="art-001",
            artifact_content="test",
            feature_id="feat-001",
            phase="1",
            version=1,
            artifact_type="markdown",
            timestamp="2024-01-01T00:00:00Z",
        )

        assert result is False

    @patch("chromadb_client.get_settings")
    @patch("chromadb_client.HuggingFaceEmbeddings")
    @patch("chromadb_client.Chroma")
    def test_add_artifact_with_metadata(self, mock_chroma, mock_embeddings, mock_get_settings, mock_settings):
        """Test artifact addition includes correct metadata."""
        mock_get_settings.return_value = mock_settings
        mock_embeddings_instance = Mock()
        mock_embeddings.return_value = mock_embeddings_instance
        mock_vector_store = Mock()
        mock_chroma.return_value = mock_vector_store

        client = ChromaDBClient()
        client.initialize()

        client.add_artifact(
            artifact_id="art-001",
            artifact_content="test content",
            feature_id="feat-001",
            phase="2",
            version=3,
            artifact_type="code",
            timestamp="2024-01-01T00:00:00Z",
        )

        # Verify metadata was passed correctly
        call_args = mock_vector_store.add_texts.call_args
        metadatas = call_args[1]["metadatas"][0]
        assert metadatas["artifact_id"] == "art-001"
        assert metadatas["feature_id"] == "feat-001"
        assert metadatas["phase"] == "2"
        assert metadatas["version"] == "3"
        assert metadatas["artifact_type"] == "code"


class TestSemanticSearch:
    """Test semantic similarity search."""

    @patch("chromadb_client.get_settings")
    @patch("chromadb_client.HuggingFaceEmbeddings")
    @patch("chromadb_client.Chroma")
    def test_similarity_search_success(self, mock_chroma, mock_embeddings, mock_get_settings, mock_settings):
        """Test successful similarity search."""
        mock_get_settings.return_value = mock_settings
        mock_embeddings_instance = Mock()
        mock_embeddings.return_value = mock_embeddings_instance
        mock_vector_store = Mock()
        mock_chroma.return_value = mock_vector_store

        # Mock search results
        mock_doc1 = Mock()
        mock_doc1.page_content = "Similar artifact 1"
        mock_doc1.metadata = {
            "artifact_id": "art-001",
            "feature_id": "feat-001",
            "phase": "1",
            "version": "1",
        }

        mock_doc2 = Mock()
        mock_doc2.page_content = "Similar artifact 2"
        mock_doc2.metadata = {
            "artifact_id": "art-002",
            "feature_id": "feat-002",
            "phase": "1",
            "version": "1",
        }

        mock_vector_store.similarity_search_with_score.return_value = [
            (mock_doc1, 0.1),  # Lower distance = higher similarity
            (mock_doc2, 0.2),
        ]

        client = ChromaDBClient()
        client.initialize()

        results = client.similarity_search("test query", k=2)

        assert len(results) == 2
        assert results[0][0] == "Similar artifact 1"
        assert results[0][1] == 0.9  # 1 - 0.1 = 0.9 similarity
        assert results[1][0] == "Similar artifact 2"
        assert results[1][1] == 0.8  # 1 - 0.2 = 0.8 similarity

    @patch("chromadb_client.get_settings")
    @patch("chromadb_client.HuggingFaceEmbeddings")
    @patch("chromadb_client.Chroma")
    def test_similarity_search_with_phase_filter(self, mock_chroma, mock_embeddings, mock_get_settings, mock_settings):
        """Test similarity search with phase filter."""
        mock_get_settings.return_value = mock_settings
        mock_embeddings_instance = Mock()
        mock_embeddings.return_value = mock_embeddings_instance
        mock_vector_store = Mock()
        mock_chroma.return_value = mock_vector_store

        # Mock search results with different phases
        mock_doc1 = Mock()
        mock_doc1.page_content = "Phase 1 artifact"
        mock_doc1.metadata = {"phase": "1"}

        mock_doc2 = Mock()
        mock_doc2.page_content = "Phase 2 artifact"
        mock_doc2.metadata = {"phase": "2"}

        mock_vector_store.similarity_search_with_score.return_value = [
            (mock_doc1, 0.1),
            (mock_doc2, 0.2),
        ]

        client = ChromaDBClient()
        client.initialize()

        results = client.similarity_search("test query", k=2, phase_filter="1")

        # Should only return phase 1 results
        assert len(results) == 1
        assert results[0][2]["phase"] == "1"

    def test_similarity_search_not_initialized(self, chromadb_client):
        """Test similarity search fails when client not initialized."""
        results = chromadb_client.similarity_search("test query")

        assert results == []


class TestArtifactRetrieval:
    """Test artifact retrieval and deletion."""

    @patch("chromadb_client.get_settings")
    @patch("chromadb_client.HuggingFaceEmbeddings")
    @patch("chromadb_client.Chroma")
    def test_get_artifact_by_id_success(self, mock_chroma, mock_embeddings, mock_get_settings, mock_settings):
        """Test successful artifact retrieval by ID."""
        mock_get_settings.return_value = mock_settings
        mock_embeddings_instance = Mock()
        mock_embeddings.return_value = mock_embeddings_instance
        mock_vector_store = Mock()
        mock_chroma.return_value = mock_vector_store

        # Mock get results
        mock_vector_store.get.return_value = {
            "documents": ["artifact content"],
            "metadatas": [{"artifact_id": "art-001", "phase": "1"}],
        }

        client = ChromaDBClient()
        client.initialize()

        result = client.get_artifact_by_id("art-001")

        assert result is not None
        assert result[0] == "artifact content"
        assert result[1]["artifact_id"] == "art-001"

    @patch("chromadb_client.get_settings")
    @patch("chromadb_client.HuggingFaceEmbeddings")
    @patch("chromadb_client.Chroma")
    def test_get_artifact_by_id_not_found(self, mock_chroma, mock_embeddings, mock_get_settings, mock_settings):
        """Test artifact retrieval when artifact not found."""
        mock_get_settings.return_value = mock_settings
        mock_embeddings_instance = Mock()
        mock_embeddings.return_value = mock_embeddings_instance
        mock_vector_store = Mock()
        mock_chroma.return_value = mock_vector_store

        # Mock empty get results
        mock_vector_store.get.return_value = {"documents": []}

        client = ChromaDBClient()
        client.initialize()

        result = client.get_artifact_by_id("art-nonexistent")

        assert result is None

    @patch("chromadb_client.get_settings")
    @patch("chromadb_client.HuggingFaceEmbeddings")
    @patch("chromadb_client.Chroma")
    def test_delete_artifact_success(self, mock_chroma, mock_embeddings, mock_get_settings, mock_settings):
        """Test successful artifact deletion."""
        mock_get_settings.return_value = mock_settings
        mock_embeddings_instance = Mock()
        mock_embeddings.return_value = mock_embeddings_instance
        mock_vector_store = Mock()
        mock_chroma.return_value = mock_vector_store

        client = ChromaDBClient()
        client.initialize()

        result = client.delete_artifact("art-001")

        assert result is True
        mock_vector_store.delete.assert_called_once_with(ids=["art-001"])

    def test_delete_artifact_not_initialized(self, chromadb_client):
        """Test artifact deletion fails when client not initialized."""
        result = chromadb_client.delete_artifact("art-001")

        assert result is False


class TestCollectionStats:
    """Test collection statistics."""

    @patch("chromadb_client.get_settings")
    @patch("chromadb_client.HuggingFaceEmbeddings")
    @patch("chromadb_client.Chroma")
    def test_get_collection_stats_success(self, mock_chroma, mock_embeddings, mock_get_settings, mock_settings):
        """Test successful collection statistics retrieval."""
        mock_get_settings.return_value = mock_settings
        mock_embeddings_instance = Mock()
        mock_embeddings.return_value = mock_embeddings_instance
        mock_vector_store = Mock()
        mock_chroma.return_value = mock_vector_store

        # Mock collection
        mock_collection = Mock()
        mock_collection.count.return_value = 42
        mock_vector_store._collection = mock_collection

        client = ChromaDBClient()
        client.initialize()

        stats = client.get_collection_stats()

        assert stats["collection_name"] == "artifacts"
        assert stats["artifact_count"] == 42
        assert stats["embedding_model"] == "sentence-transformers/all-MiniLM-L6-v2"
        assert stats["embedding_dimension"] == 384

    def test_get_collection_stats_not_initialized(self, chromadb_client):
        """Test collection stats fails when client not initialized."""
        stats = chromadb_client.get_collection_stats()

        assert stats == {}


class TestGlobalClient:
    """Test global client instance management."""

    def test_get_chromadb_client_singleton(self):
        """Test that get_chromadb_client returns singleton instance."""
        # Reset the global instance
        import chromadb_client as module

        module._chromadb_client = None

        client1 = get_chromadb_client()
        client2 = get_chromadb_client()

        assert client1 is client2
        assert isinstance(client1, ChromaDBClient)

    @patch("chromadb_client.get_chromadb_client")
    def test_init_chromadb_success(self, mock_get_client):
        """Test successful ChromaDB initialization."""
        mock_client = Mock()
        mock_client.initialize.return_value = True
        mock_get_client.return_value = mock_client

        result = init_chromadb()

        assert result is True
        mock_client.initialize.assert_called_once()

    @patch("chromadb_client.get_chromadb_client")
    def test_init_chromadb_failure(self, mock_get_client):
        """Test ChromaDB initialization failure."""
        mock_client = Mock()
        mock_client.initialize.return_value = False
        mock_get_client.return_value = mock_client

        result = init_chromadb()

        assert result is False
