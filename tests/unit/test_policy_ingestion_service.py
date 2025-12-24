"""
Tests for policy ingestion service.

Tests:
- Policy ingestion orchestration
- Policy loading from multiple sources
- Policy versioning and updates
- Policy metadata management
- Error handling
"""

import pytest
from unittest.mock import MagicMock, patch, call
from policy_ingestion_service import (
    PolicyIngestionService,
    get_policy_ingestion_service,
    init_policy_ingestion,
)


class TestPolicyIngestionService:
    """Test PolicyIngestionService class."""

    @pytest.fixture
    def service(self):
        """Create a policy ingestion service instance."""
        return PolicyIngestionService()

    def test_ingest_all_policies_success(self, service):
        """Test successful ingestion of all policies."""
        with patch.object(
            service.loader, "load_predefined_policies", return_value=(4, 0)
        ), patch.object(
            service.loader, "load_policies_from_directory", return_value=(2, 0)
        ):
            successful, failed = service.ingest_all_policies()

            assert successful == 6
            assert failed == 0

    def test_ingest_all_policies_with_failures(self, service):
        """Test policy ingestion with some failures."""
        with patch.object(
            service.loader, "load_predefined_policies", return_value=(4, 0)
        ), patch.object(
            service.loader, "load_policies_from_directory", return_value=(1, 1)
        ):
            successful, failed = service.ingest_all_policies()

            assert successful == 5
            assert failed == 1

    def test_ingest_all_policies_exception(self, service):
        """Test policy ingestion with exception."""
        with patch.object(
            service.loader,
            "load_predefined_policies",
            side_effect=Exception("Test error"),
        ):
            successful, failed = service.ingest_all_policies()

            assert successful == 0
            assert failed == 0

    def test_ingest_policies_from_urls_success(self, service):
        """Test successful ingestion from URLs."""
        urls = ["http://example.com/policy1.md", "http://example.com/policy2.md"]

        with patch.object(
            service.loader, "load_policies_from_urls", return_value=(2, 0)
        ):
            successful, failed = service.ingest_policies_from_urls(urls)

            assert successful == 2
            assert failed == 0
            service.loader.load_policies_from_urls.assert_called_once_with(urls)

    def test_ingest_policies_from_urls_with_failures(self, service):
        """Test URL ingestion with failures."""
        urls = ["http://example.com/policy1.md", "http://example.com/policy2.md"]

        with patch.object(
            service.loader, "load_policies_from_urls", return_value=(1, 1)
        ):
            successful, failed = service.ingest_policies_from_urls(urls)

            assert successful == 1
            assert failed == 1

    def test_ingest_policies_from_urls_exception(self, service):
        """Test URL ingestion with exception."""
        urls = ["http://example.com/policy1.md"]

        with patch.object(
            service.loader,
            "load_policies_from_urls",
            side_effect=Exception("Test error"),
        ):
            successful, failed = service.ingest_policies_from_urls(urls)

            assert successful == 0
            assert failed == 1

    def test_ingest_policies_from_directory_success(self, service):
        """Test successful ingestion from directory."""
        directory = "/path/to/policies"

        with patch.object(
            service.loader, "load_policies_from_directory", return_value=(3, 0)
        ):
            successful, failed = service.ingest_policies_from_directory(directory)

            assert successful == 3
            assert failed == 0
            service.loader.load_policies_from_directory.assert_called_once_with(
                directory
            )

    def test_ingest_policies_from_directory_exception(self, service):
        """Test directory ingestion with exception."""
        directory = "/path/to/policies"

        with patch.object(
            service.loader,
            "load_policies_from_directory",
            side_effect=Exception("Test error"),
        ):
            successful, failed = service.ingest_policies_from_directory(directory)

            assert successful == 0
            assert failed == 0

    def test_add_custom_policy_success(self, service):
        """Test successful custom policy addition."""
        with patch.object(
            service.pinecone_client, "add_policy", return_value=True
        ):
            success = service.add_custom_policy(
                policy_id="custom-1",
                policy_name="Custom Policy",
                policy_content="Policy content",
                category="security",
                version="1.0",
            )

            assert success is True
            service.pinecone_client.add_policy.assert_called_once_with(
                policy_id="custom-1",
                policy_name="Custom Policy",
                policy_content="Policy content",
                category="security",
                version="1.0",
            )

    def test_add_custom_policy_failure(self, service):
        """Test custom policy addition failure."""
        with patch.object(
            service.pinecone_client, "add_policy", return_value=False
        ):
            success = service.add_custom_policy(
                policy_id="custom-1",
                policy_name="Custom Policy",
                policy_content="Policy content",
                category="security",
            )

            assert success is False

    def test_add_custom_policy_exception(self, service):
        """Test custom policy addition with exception."""
        with patch.object(
            service.pinecone_client,
            "add_policy",
            side_effect=Exception("Test error"),
        ):
            success = service.add_custom_policy(
                policy_id="custom-1",
                policy_name="Custom Policy",
                policy_content="Policy content",
                category="security",
            )

            assert success is False

    def test_update_policy_success(self, service):
        """Test successful policy update."""
        with patch.object(
            service.pinecone_client, "delete_policy", return_value=True
        ), patch.object(
            service.pinecone_client, "add_policy", return_value=True
        ):
            success = service.update_policy(
                policy_id="policy-1",
                policy_name="Updated Policy",
                policy_content="Updated content",
                category="security",
                version="2.0",
            )

            assert success is True
            service.pinecone_client.delete_policy.assert_called_once_with("policy-1")
            service.pinecone_client.add_policy.assert_called_once()

    def test_update_policy_delete_failure(self, service):
        """Test policy update with delete failure."""
        with patch.object(
            service.pinecone_client, "delete_policy", return_value=False
        ):
            success = service.update_policy(
                policy_id="policy-1",
                policy_name="Updated Policy",
                policy_content="Updated content",
                category="security",
                version="2.0",
            )

            assert success is False

    def test_update_policy_add_failure(self, service):
        """Test policy update with add failure."""
        with patch.object(
            service.pinecone_client, "delete_policy", return_value=True
        ), patch.object(
            service.pinecone_client, "add_policy", return_value=False
        ):
            success = service.update_policy(
                policy_id="policy-1",
                policy_name="Updated Policy",
                policy_content="Updated content",
                category="security",
                version="2.0",
            )

            assert success is False

    def test_update_policy_exception(self, service):
        """Test policy update with exception."""
        with patch.object(
            service.pinecone_client,
            "delete_policy",
            side_effect=Exception("Test error"),
        ):
            success = service.update_policy(
                policy_id="policy-1",
                policy_name="Updated Policy",
                policy_content="Updated content",
                category="security",
                version="2.0",
            )

            assert success is False

    def test_delete_policy_success(self, service):
        """Test successful policy deletion."""
        with patch.object(
            service.pinecone_client, "delete_policy", return_value=True
        ):
            success = service.delete_policy("policy-1")

            assert success is True
            service.pinecone_client.delete_policy.assert_called_once_with("policy-1")

    def test_delete_policy_failure(self, service):
        """Test policy deletion failure."""
        with patch.object(
            service.pinecone_client, "delete_policy", return_value=False
        ):
            success = service.delete_policy("policy-1")

            assert success is False

    def test_delete_policy_exception(self, service):
        """Test policy deletion with exception."""
        with patch.object(
            service.pinecone_client,
            "delete_policy",
            side_effect=Exception("Test error"),
        ):
            success = service.delete_policy("policy-1")

            assert success is False

    def test_get_policy_stats_success(self, service):
        """Test successful policy statistics retrieval."""
        expected_stats = {
            "index_name": "policies",
            "total_vector_count": 10,
            "embedding_dimension": 384,
            "metric": "cosine",
        }

        with patch.object(
            service.pinecone_client, "get_index_stats", return_value=expected_stats
        ):
            stats = service.get_policy_stats()

            assert stats == expected_stats
            service.pinecone_client.get_index_stats.assert_called_once()

    def test_get_policy_stats_exception(self, service):
        """Test policy statistics retrieval with exception."""
        with patch.object(
            service.pinecone_client,
            "get_index_stats",
            side_effect=Exception("Test error"),
        ):
            stats = service.get_policy_stats()

            assert stats == {}

    def test_clear_all_policies_success(self, service):
        """Test successful policy clearing."""
        with patch.object(
            service.pinecone_client, "clear_index", return_value=True
        ):
            success = service.clear_all_policies()

            assert success is True
            service.pinecone_client.clear_index.assert_called_once()

    def test_clear_all_policies_failure(self, service):
        """Test policy clearing failure."""
        with patch.object(
            service.pinecone_client, "clear_index", return_value=False
        ):
            success = service.clear_all_policies()

            assert success is False

    def test_clear_all_policies_exception(self, service):
        """Test policy clearing with exception."""
        with patch.object(
            service.pinecone_client,
            "clear_index",
            side_effect=Exception("Test error"),
        ):
            success = service.clear_all_policies()

            assert success is False


class TestGlobalFunctions:
    """Test global functions."""

    def test_get_policy_ingestion_service_singleton(self):
        """Test singleton pattern for policy ingestion service."""
        service1 = get_policy_ingestion_service()
        service2 = get_policy_ingestion_service()

        assert service1 is service2

    def test_init_policy_ingestion_success(self):
        """Test successful policy ingestion initialization."""
        with patch(
            "policy_ingestion_service.get_policy_ingestion_service"
        ) as mock_get_service:
            mock_service = MagicMock()
            mock_service.ingest_all_policies.return_value = (5, 0)
            mock_get_service.return_value = mock_service

            successful, failed = init_policy_ingestion()

            assert successful == 5
            assert failed == 0
            mock_service.ingest_all_policies.assert_called_once()

    def test_init_policy_ingestion_with_failures(self):
        """Test policy ingestion initialization with failures."""
        with patch(
            "policy_ingestion_service.get_policy_ingestion_service"
        ) as mock_get_service:
            mock_service = MagicMock()
            mock_service.ingest_all_policies.return_value = (3, 2)
            mock_get_service.return_value = mock_service

            successful, failed = init_policy_ingestion()

            assert successful == 3
            assert failed == 2

    def test_init_policy_ingestion_exception(self):
        """Test policy ingestion initialization with exception."""
        with patch(
            "policy_ingestion_service.get_policy_ingestion_service",
            side_effect=Exception("Test error"),
        ):
            successful, failed = init_policy_ingestion()

            assert successful == 0
            assert failed == 0


class TestPolicyIngestionIntegration:
    """Integration tests for policy ingestion."""

    def test_full_ingestion_workflow(self):
        """Test full policy ingestion workflow."""
        service = PolicyIngestionService()

        with patch.object(
            service.loader, "load_predefined_policies", return_value=(4, 0)
        ), patch.object(
            service.loader, "load_policies_from_directory", return_value=(2, 0)
        ):
            # Ingest all policies
            successful, failed = service.ingest_all_policies()
            assert successful == 6
            assert failed == 0

            # Add custom policy
            with patch.object(
                service.pinecone_client, "add_policy", return_value=True
            ):
                success = service.add_custom_policy(
                    policy_id="custom-1",
                    policy_name="Custom Policy",
                    policy_content="Content",
                    category="security",
                )
                assert success is True

            # Get stats
            with patch.object(
                service.pinecone_client,
                "get_index_stats",
                return_value={"total_vector_count": 7},
            ):
                stats = service.get_policy_stats()
                assert stats["total_vector_count"] == 7

    def test_policy_update_workflow(self):
        """Test policy update workflow."""
        service = PolicyIngestionService()

        with patch.object(
            service.pinecone_client, "delete_policy", return_value=True
        ), patch.object(
            service.pinecone_client, "add_policy", return_value=True
        ):
            # Update policy
            success = service.update_policy(
                policy_id="policy-1",
                policy_name="Updated Policy",
                policy_content="Updated content",
                category="security",
                version="2.0",
            )
            assert success is True

            # Verify delete and add were called
            service.pinecone_client.delete_policy.assert_called_once_with("policy-1")
            service.pinecone_client.add_policy.assert_called_once()
