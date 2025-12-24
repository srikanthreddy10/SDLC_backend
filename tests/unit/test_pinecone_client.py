"""
Tests for Pinecone client and policy document loader.

Tests cover:
- Pinecone client initialization
- Policy ingestion and retrieval
- Batch operations
- Index management
- Error handling
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any

from pinecone_client import (
    PineconeClientWrapper,
    get_pinecone_client,
    init_pinecone,
)
from policy_document_loader import (
    PolicyDocumentLoader,
    load_all_policies,
)


class TestPineconeClientInitialization:
    """Test Pinecone client initialization."""

    @patch("pinecone_client.PineconeClient")
    @patch("pinecone_client.HuggingFaceEmbeddings")
    def test_initialize_success(self, mock_embeddings, mock_pinecone):
        """Test successful Pinecone client initialization."""
        # Setup
        mock_embeddings_instance = Mock()
        mock_embeddings.return_value = mock_embeddings_instance

        mock_pinecone_instance = Mock()
        mock_pinecone.return_value = mock_pinecone_instance
        mock_pinecone_instance.list_indexes.return_value = []

        client = PineconeClientWrapper()

        # Mock settings
        with patch("pinecone_client.get_settings") as mock_settings:
            mock_settings.return_value.pinecone.api_key = "test-api-key"
            mock_settings.return_value.pinecone.index_name = "policies"

            # Execute
            result = client.initialize()

        # Assert
        assert result is True
        assert client.embeddings is not None
        assert client.vector_store is not None

    def test_initialize_no_api_key(self):
        """Test initialization fails without API key."""
        client = PineconeClientWrapper()

        with patch("pinecone_client.get_settings") as mock_settings:
            mock_settings.return_value.pinecone.api_key = ""

            result = client.initialize()

        assert result is False

    @patch("pinecone_client.PineconeClient")
    def test_initialize_exception_handling(self, mock_pinecone):
        """Test initialization handles exceptions gracefully."""
        mock_pinecone.side_effect = Exception("Connection failed")

        client = PineconeClientWrapper()

        with patch("pinecone_client.get_settings") as mock_settings:
            mock_settings.return_value.pinecone.api_key = "test-api-key"

            result = client.initialize()

        assert result is False


class TestPolicyIngestion:
    """Test policy ingestion into Pinecone."""

    @patch("pinecone_client.Pinecone")
    def test_add_policy_success(self, mock_vector_store):
        """Test adding a single policy."""
        # Setup
        mock_vs_instance = Mock()
        mock_vector_store.return_value = mock_vs_instance

        client = PineconeClientWrapper()
        client.vector_store = mock_vs_instance
        client.embeddings = Mock()

        # Execute
        result = client.add_policy(
            policy_id="test-policy",
            policy_name="Test Policy",
            policy_content="Test content",
            category="security",
            version="1.0",
        )

        # Assert
        assert result is True
        mock_vs_instance.add_documents.assert_called_once()

    def test_add_policy_not_initialized(self):
        """Test adding policy when client not initialized."""
        client = PineconeClientWrapper()
        client.vector_store = None

        result = client.add_policy(
            policy_id="test-policy",
            policy_name="Test Policy",
            policy_content="Test content",
            category="security",
            version="1.0",
        )

        assert result is False

    @patch("pinecone_client.Pinecone")
    def test_add_policies_batch(self, mock_vector_store):
        """Test batch policy ingestion."""
        # Setup
        mock_vs_instance = Mock()
        mock_vector_store.return_value = mock_vs_instance

        client = PineconeClientWrapper()
        client.vector_store = mock_vs_instance
        client.embeddings = Mock()

        policies = [
            {
                "policy_id": "policy-1",
                "policy_name": "Policy 1",
                "policy_content": "Content 1",
                "category": "security",
                "version": "1.0",
            },
            {
                "policy_id": "policy-2",
                "policy_name": "Policy 2",
                "policy_content": "Content 2",
                "category": "compliance",
                "version": "1.0",
            },
        ]

        # Execute
        successful, failed = client.add_policies_batch(policies)

        # Assert
        assert successful == 2
        assert failed == 0
        assert mock_vs_instance.add_documents.call_count == 2


class TestPolicyRetrieval:
    """Test policy retrieval from Pinecone."""

    @patch("pinecone_client.Pinecone")
    def test_retrieve_policies_success(self, mock_vector_store):
        """Test retrieving policies by query."""
        # Setup
        mock_vs_instance = Mock()
        mock_vector_store.return_value = mock_vs_instance

        # Mock document with metadata
        mock_doc = Mock()
        mock_doc.page_content = "Policy content"
        mock_doc.metadata = {
            "policy_id": "test-policy",
            "policy_name": "Test Policy",
            "category": "security",
            "version": "1.0",
        }

        mock_vs_instance.similarity_search_with_score.return_value = [
            (mock_doc, 0.1)  # score of 0.1 means similarity of 0.9
        ]

        client = PineconeClientWrapper()
        client.vector_store = mock_vs_instance

        # Execute
        results = client.retrieve_policies("authentication guidelines", k=3)

        # Assert
        assert len(results) == 1
        assert results[0][0] == "Policy content"
        assert results[0][1] == 0.9  # 1 - 0.1
        assert results[0][2]["policy_id"] == "test-policy"

    @patch("pinecone_client.Pinecone")
    def test_retrieve_policies_with_category_filter(self, mock_vector_store):
        """Test retrieving policies with category filter."""
        # Setup
        mock_vs_instance = Mock()
        mock_vector_store.return_value = mock_vs_instance

        # Create mock documents
        security_doc = Mock()
        security_doc.page_content = "Security policy"
        security_doc.metadata = {"category": "security"}

        compliance_doc = Mock()
        compliance_doc.page_content = "Compliance policy"
        compliance_doc.metadata = {"category": "compliance"}

        mock_vs_instance.similarity_search_with_score.return_value = [
            (security_doc, 0.1),
            (compliance_doc, 0.2),
        ]

        client = PineconeClientWrapper()
        client.vector_store = mock_vs_instance

        # Execute
        results = client.retrieve_policies(
            "policy query", k=3, category_filter="security"
        )

        # Assert
        assert len(results) == 1
        assert results[0][2]["category"] == "security"

    def test_retrieve_policies_not_initialized(self):
        """Test retrieving policies when client not initialized."""
        client = PineconeClientWrapper()
        client.vector_store = None

        results = client.retrieve_policies("query")

        assert results == []

    @patch("pinecone_client.Pinecone")
    def test_get_policy_by_id(self, mock_vector_store):
        """Test retrieving a specific policy by ID."""
        # Setup
        mock_vs_instance = Mock()
        mock_vector_store.return_value = mock_vs_instance

        mock_vs_instance.get.return_value = {
            "documents": ["Policy content"],
            "metadatas": [{"policy_id": "test-policy", "category": "security"}],
        }

        client = PineconeClientWrapper()
        client.vector_store = mock_vs_instance

        # Execute
        result = client.get_policy_by_id("test-policy")

        # Assert
        assert result is not None
        assert result[0] == "Policy content"
        assert result[1]["policy_id"] == "test-policy"


class TestIndexManagement:
    """Test Pinecone index management."""

    @patch("pinecone_client.PineconeClient")
    def test_ensure_index_exists_already_exists(self, mock_pinecone):
        """Test index creation when index already exists."""
        # Setup
        mock_pinecone_instance = Mock()
        mock_pinecone.return_value = mock_pinecone_instance

        mock_index = Mock()
        mock_index.name = "policies"
        mock_pinecone_instance.list_indexes.return_value = [mock_index]

        client = PineconeClientWrapper()
        client.pinecone_client = mock_pinecone_instance

        # Execute
        result = client._ensure_index_exists()

        # Assert
        assert result is True
        mock_pinecone_instance.create_index.assert_not_called()

    @patch("pinecone_client.PineconeClient")
    def test_ensure_index_exists_creates_new(self, mock_pinecone):
        """Test index creation when index doesn't exist."""
        # Setup
        mock_pinecone_instance = Mock()
        mock_pinecone.return_value = mock_pinecone_instance
        mock_pinecone_instance.list_indexes.return_value = []

        client = PineconeClientWrapper()
        client.pinecone_client = mock_pinecone_instance

        # Execute
        result = client._ensure_index_exists()

        # Assert
        assert result is True
        mock_pinecone_instance.create_index.assert_called_once()

    @patch("pinecone_client.Pinecone")
    def test_get_index_stats(self, mock_vector_store):
        """Test retrieving index statistics."""
        # Setup
        mock_vs_instance = Mock()
        mock_vector_store.return_value = mock_vs_instance

        mock_index = Mock()
        mock_stats = Mock()
        mock_stats.total_vector_count = 42
        mock_index.describe_index_stats.return_value = mock_stats

        mock_pinecone_instance = Mock()
        mock_pinecone_instance.Index.return_value = mock_index

        client = PineconeClientWrapper()
        client.pinecone_client = mock_pinecone_instance
        client.index_name = "policies"

        # Execute
        stats = client.get_index_stats()

        # Assert
        assert stats["total_vector_count"] == 42
        assert stats["embedding_dimension"] == 384
        assert stats["metric"] == "cosine"

    @patch("pinecone_client.Pinecone")
    def test_clear_index(self, mock_vector_store):
        """Test clearing all policies from index."""
        # Setup
        mock_index = Mock()
        mock_pinecone_instance = Mock()
        mock_pinecone_instance.Index.return_value = mock_index

        client = PineconeClientWrapper()
        client.pinecone_client = mock_pinecone_instance
        client.index_name = "policies"

        # Execute
        result = client.clear_index()

        # Assert
        assert result is True
        mock_index.delete.assert_called_once_with(delete_all=True)


class TestPolicyDocumentLoader:
    """Test policy document loader."""

    def test_load_predefined_policies(self):
        """Test loading predefined policies."""
        loader = PolicyDocumentLoader()

        with patch.object(
            loader.pinecone_client, "add_policies_batch"
        ) as mock_add:
            mock_add.return_value = (4, 0)

            successful, failed = loader.load_predefined_policies()

        assert successful == 4
        assert failed == 0
        mock_add.assert_called_once()

        # Verify policies were created
        call_args = mock_add.call_args[0][0]
        assert len(call_args) == 4
        assert call_args[0]["policy_name"] == "OWASP Top 10"
        assert call_args[1]["policy_name"] == "Secure Coding Guidelines"

    def test_get_owasp_top_10_content(self):
        """Test OWASP Top 10 policy content."""
        loader = PolicyDocumentLoader()
        content = loader._get_owasp_top_10()

        assert "OWASP Top 10" in content
        assert "Broken Access Control" in content
        assert "Cryptographic Failures" in content

    def test_get_secure_coding_guidelines_content(self):
        """Test Secure Coding Guidelines content."""
        loader = PolicyDocumentLoader()
        content = loader._get_secure_coding_guidelines()

        assert "Secure Coding Guidelines" in content
        assert "Input Validation" in content
        assert "Authentication & Authorization" in content

    def test_get_data_protection_policy_content(self):
        """Test Data Protection Policy content."""
        loader = PolicyDocumentLoader()
        content = loader._get_data_protection_policy()

        assert "Data Protection Policy" in content
        assert "Personal Data Handling" in content
        assert "Data Breach Response" in content

    def test_get_api_security_guidelines_content(self):
        """Test API Security Guidelines content."""
        loader = PolicyDocumentLoader()
        content = loader._get_api_security_guidelines()

        assert "API Security Guidelines" in content
        assert "Authentication" in content
        assert "Rate Limiting" in content


class TestGlobalFunctions:
    """Test global helper functions."""

    @patch("pinecone_client.PineconeClientWrapper")
    def test_get_pinecone_client_singleton(self, mock_wrapper):
        """Test get_pinecone_client returns singleton."""
        # Reset the global instance
        import pinecone_client

        pinecone_client._pinecone_client = None

        mock_instance = Mock()
        mock_wrapper.return_value = mock_instance

        # First call
        client1 = get_pinecone_client()

        # Second call
        client2 = get_pinecone_client()

        # Assert same instance
        assert client1 is client2

    @patch("pinecone_client.get_pinecone_client")
    def test_init_pinecone_success(self, mock_get_client):
        """Test init_pinecone function."""
        mock_client = Mock()
        mock_client.initialize.return_value = True
        mock_get_client.return_value = mock_client

        result = init_pinecone()

        assert result is True
        mock_client.initialize.assert_called_once()

    @patch("pinecone_client.get_pinecone_client")
    def test_init_pinecone_failure(self, mock_get_client):
        """Test init_pinecone handles initialization failure."""
        mock_client = Mock()
        mock_client.initialize.return_value = False
        mock_get_client.return_value = mock_client

        result = init_pinecone()

        assert result is False


class TestErrorHandling:
    """Test error handling in Pinecone client."""

    @patch("pinecone_client.Pinecone")
    def test_add_policy_exception_handling(self, mock_vector_store):
        """Test add_policy handles exceptions gracefully."""
        mock_vs_instance = Mock()
        mock_vs_instance.add_documents.side_effect = Exception("Add failed")
        mock_vector_store.return_value = mock_vs_instance

        client = PineconeClientWrapper()
        client.vector_store = mock_vs_instance
        client.embeddings = Mock()

        result = client.add_policy(
            policy_id="test",
            policy_name="Test",
            policy_content="Content",
            category="security",
            version="1.0",
        )

        assert result is False

    @patch("pinecone_client.Pinecone")
    def test_retrieve_policies_exception_handling(self, mock_vector_store):
        """Test retrieve_policies handles exceptions gracefully."""
        mock_vs_instance = Mock()
        mock_vs_instance.similarity_search_with_score.side_effect = Exception(
            "Search failed"
        )
        mock_vector_store.return_value = mock_vs_instance

        client = PineconeClientWrapper()
        client.vector_store = mock_vs_instance

        results = client.retrieve_policies("query")

        assert results == []

    @patch("pinecone_client.Pinecone")
    def test_delete_policy_exception_handling(self, mock_vector_store):
        """Test delete_policy handles exceptions gracefully."""
        mock_vs_instance = Mock()
        mock_vs_instance.delete.side_effect = Exception("Delete failed")
        mock_vector_store.return_value = mock_vs_instance

        client = PineconeClientWrapper()
        client.vector_store = mock_vs_instance

        result = client.delete_policy("test-policy")

        assert result is False
