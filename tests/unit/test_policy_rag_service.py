"""
Tests for Policy RAG Service.

Tests:
- Policy retrieval based on feature description and phase
- Policy formatting for prompt injection
- Policy constraint prompt creation
- Policy injection into prompts
- RetrievalQA chain creation
- Metadata tracking
"""

import pytest
from unittest.mock import MagicMock, patch

from policy_rag_service import (
    PolicyRAGService,
    PolicyRetriever,
    get_policy_rag_service,
    init_policy_rag,
)


class TestPolicyRetriever:
    """Tests for PolicyRetriever class."""

    def test_policy_retriever_initialization(self) -> None:
        """Test PolicyRetriever initialization."""
        mock_client = MagicMock()
        retriever = PolicyRetriever(
            pinecone_client=mock_client,
            k=3,
            category_filter="security",
        )

        assert retriever.pinecone_client == mock_client
        assert retriever.k == 3
        assert retriever.category_filter == "security"

    def test_get_relevant_documents_success(self) -> None:
        """Test successful policy document retrieval."""
        mock_client = MagicMock()
        mock_client.retrieve_policies.return_value = [
            (
                "OWASP Top 10 content",
                0.95,
                {
                    "policy_id": "owasp-top-10",
                    "policy_name": "OWASP Top 10",
                    "category": "security",
                    "version": "1.0",
                },
            ),
            (
                "Secure Coding Guidelines",
                0.87,
                {
                    "policy_id": "secure-coding",
                    "policy_name": "Secure Coding",
                    "category": "security",
                    "version": "1.0",
                },
            ),
        ]

        retriever = PolicyRetriever(pinecone_client=mock_client, k=2)
        documents = retriever._get_relevant_documents("authentication requirements")

        assert len(documents) == 2
        assert documents[0].page_content == "OWASP Top 10 content"
        assert documents[0].metadata["similarity_score"] == 0.95
        assert documents[1].page_content == "Secure Coding Guidelines"
        assert documents[1].metadata["similarity_score"] == 0.87

    def test_get_relevant_documents_empty_result(self) -> None:
        """Test policy retrieval with no results."""
        mock_client = MagicMock()
        mock_client.retrieve_policies.return_value = []

        retriever = PolicyRetriever(pinecone_client=mock_client, k=3)
        documents = retriever._get_relevant_documents("nonexistent policy")

        assert len(documents) == 0

    def test_get_relevant_documents_error_handling(self) -> None:
        """Test error handling in policy retrieval."""
        mock_client = MagicMock()
        mock_client.retrieve_policies.side_effect = Exception("Pinecone error")

        retriever = PolicyRetriever(pinecone_client=mock_client, k=3)
        documents = retriever._get_relevant_documents("test query")

        assert len(documents) == 0


class TestPolicyRAGService:
    """Tests for PolicyRAGService class."""

    def test_service_initialization(self) -> None:
        """Test PolicyRAGService initialization."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client

            service = PolicyRAGService(k=5)

            assert service.k == 5
            assert service.pinecone_client == mock_client

    def test_initialize_success(self) -> None:
        """Test successful service initialization."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client

            service = PolicyRAGService()
            result = service.initialize()

            assert result is True
            assert service.retriever is not None

    def test_retrieve_policies_success(self) -> None:
        """Test successful policy retrieval."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.retrieve_policies.return_value = [
                (
                    "Policy content 1",
                    0.92,
                    {
                        "policy_id": "policy-1",
                        "policy_name": "Policy 1",
                        "category": "security",
                        "version": "1.0",
                    },
                ),
            ]
            mock_get_client.return_value = mock_client

            service = PolicyRAGService()
            service.initialize()

            results = service.retrieve_policies(
                query="authentication",
                phase=1,
                k=3,
            )

            assert len(results) == 1
            assert results[0][0] == "Policy content 1"
            assert results[0][1] == 0.92

    def test_retrieve_policies_empty_query(self) -> None:
        """Test policy retrieval with empty query."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client

            service = PolicyRAGService()
            service.initialize()

            results = service.retrieve_policies(query="")

            assert len(results) == 0

    def test_format_policies_for_prompt(self) -> None:
        """Test policy formatting for prompt injection."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client

            service = PolicyRAGService()
            service.initialize()

            policies = [
                (
                    "OWASP Top 10 Guidelines",
                    0.95,
                    {
                        "policy_id": "owasp",
                        "policy_name": "OWASP Top 10",
                        "category": "security",
                        "version": "1.0",
                    },
                ),
            ]

            formatted = service.format_policies_for_prompt(policies)

            assert "OWASP Top 10" in formatted
            assert "OWASP Top 10 Guidelines" in formatted
            assert "95.00%" in formatted
            assert "security" in formatted

    def test_format_policies_empty_list(self) -> None:
        """Test formatting with empty policy list."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client

            service = PolicyRAGService()
            service.initialize()

            formatted = service.format_policies_for_prompt([])

            assert formatted == ""

    def test_create_policy_constraint_prompt(self) -> None:
        """Test creation of policy constraint prompt."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client

            service = PolicyRAGService()
            service.initialize()

            policies = [
                (
                    "Implement strong authentication",
                    0.92,
                    {
                        "policy_id": "auth",
                        "policy_name": "Authentication Policy",
                        "category": "security",
                        "version": "1.0",
                    },
                ),
            ]

            constraint = service.create_policy_constraint_prompt(policies)

            assert "Compliance Requirements" in constraint
            assert "Authentication Policy" in constraint
            assert "Implement strong authentication" in constraint
            assert "92.00%" in constraint

    def test_inject_policies_into_prompt_before(self) -> None:
        """Test policy injection before base prompt."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client

            service = PolicyRAGService()
            service.initialize()

            base_prompt = "Generate a requirements document"
            policies = [
                (
                    "Security policy content",
                    0.90,
                    {
                        "policy_id": "sec",
                        "policy_name": "Security Policy",
                        "category": "security",
                        "version": "1.0",
                    },
                ),
            ]

            injected = service.inject_policies_into_prompt(
                base_prompt=base_prompt,
                policies=policies,
                position="before",
            )

            assert "Compliance Requirements" in injected
            assert "Generate a requirements document" in injected
            # Compliance section should come before base prompt
            assert injected.index("Compliance") < injected.index("Generate")

    def test_inject_policies_into_prompt_after(self) -> None:
        """Test policy injection after base prompt."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client

            service = PolicyRAGService()
            service.initialize()

            base_prompt = "Generate a requirements document"
            policies = [
                (
                    "Security policy content",
                    0.90,
                    {
                        "policy_id": "sec",
                        "policy_name": "Security Policy",
                        "category": "security",
                        "version": "1.0",
                    },
                ),
            ]

            injected = service.inject_policies_into_prompt(
                base_prompt=base_prompt,
                policies=policies,
                position="after",
            )

            assert "Compliance Requirements" in injected
            assert "Generate a requirements document" in injected
            # Base prompt should come before compliance section
            assert injected.index("Generate") < injected.index("Compliance")

    def test_inject_policies_empty_list(self) -> None:
        """Test policy injection with empty policy list."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client

            service = PolicyRAGService()
            service.initialize()

            base_prompt = "Generate a requirements document"
            injected = service.inject_policies_into_prompt(
                base_prompt=base_prompt,
                policies=[],
            )

            assert injected == base_prompt

    def test_get_retriever(self) -> None:
        """Test retriever getter."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client

            service = PolicyRAGService()
            service.initialize()

            retriever = service.get_retriever()

            assert retriever is not None
            assert isinstance(retriever, PolicyRetriever)

    def test_retrieve_and_format_policies(self) -> None:
        """Test combined retrieval and formatting."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.retrieve_policies.return_value = [
                (
                    "Policy content",
                    0.88,
                    {
                        "policy_id": "policy-1",
                        "policy_name": "Test Policy",
                        "category": "security",
                        "version": "1.0",
                    },
                ),
            ]
            mock_get_client.return_value = mock_client

            service = PolicyRAGService()
            service.initialize()

            formatted, metadata = service.retrieve_and_format_policies(
                query="test query",
                phase=1,
            )

            assert len(formatted) > 0
            assert len(metadata) == 1
            assert metadata[0]["policy_name"] == "Test Policy"
            assert metadata[0]["similarity_score"] == 0.88

    def test_retrieve_and_format_policies_no_results(self) -> None:
        """Test combined retrieval with no results."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_client.retrieve_policies.return_value = []
            mock_get_client.return_value = mock_client

            service = PolicyRAGService()
            service.initialize()

            formatted, metadata = service.retrieve_and_format_policies(
                query="nonexistent",
            )

            assert formatted == ""
            assert len(metadata) == 0


class TestGlobalFunctions:
    """Tests for global service functions."""

    def test_get_policy_rag_service_singleton(self) -> None:
        """Test that get_policy_rag_service returns singleton."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client

            service1 = get_policy_rag_service()
            service2 = get_policy_rag_service()

            assert service1 is service2

    def test_init_policy_rag_success(self) -> None:
        """Test successful policy RAG initialization."""
        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client

            result = init_policy_rag()

            assert result is True

    def test_init_policy_rag_error_handling(self) -> None:
        """Test error handling in policy RAG initialization."""
        import policy_rag_service

        # Reset global state
        policy_rag_service._policy_rag_service = None

        with patch("policy_rag_service.get_pinecone_client") as mock_get_client:
            mock_get_client.side_effect = Exception("Initialization error")

            result = init_policy_rag()

            assert result is False
