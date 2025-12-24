"""
Policy ingestion service for managing policy document loading and storage.

This module provides:
- Centralized policy ingestion orchestration
- Policy loading from multiple sources
- Policy versioning and updates
- Policy metadata management
- Integration with Pinecone for storage
"""

import logging
from typing import Dict, List, Optional, Tuple

from pinecone_client import get_pinecone_client
from policy_document_loader import PolicyDocumentLoader

logger = logging.getLogger(__name__)


class PolicyIngestionService:
    """
    Service for managing policy document ingestion and storage.

    Provides:
    - Centralized policy loading orchestration
    - Policy versioning
    - Policy metadata management
    - Integration with Pinecone
    """

    def __init__(self) -> None:
        """Initialize policy ingestion service."""
        self.pinecone_client = get_pinecone_client()
        self.loader = PolicyDocumentLoader()

    def ingest_all_policies(self) -> Tuple[int, int]:
        """
        Ingest all policies (predefined + from directory).

        Returns:
            Tuple of (total_successful, total_failed)
        """
        logger.info("Starting policy ingestion...")

        try:
            # Load predefined policies
            logger.info("Loading predefined policies...")
            pred_success, pred_failed = self.loader.load_predefined_policies()
            logger.info(
                f"Predefined policies loaded: {pred_success} successful, {pred_failed} failed"
            )

            # Load policies from directory if it exists
            logger.info("Loading policies from directory...")
            dir_success, dir_failed = self.loader.load_policies_from_directory()
            logger.info(
                f"Directory policies loaded: {dir_success} successful, {dir_failed} failed"
            )

            total_success = pred_success + dir_success
            total_failed = pred_failed + dir_failed

            logger.info(
                "Policy ingestion completed",
                extra={
                    "total_successful": total_success,
                    "total_failed": total_failed,
                },
            )

            return (total_success, total_failed)

        except Exception as e:
            logger.error(f"Policy ingestion failed: {e}", exc_info=True)
            return (0, 0)

    def ingest_policies_from_urls(self, urls: List[str]) -> Tuple[int, int]:
        """
        Ingest policies from external URLs.

        Args:
            urls: List of URLs to policy documents

        Returns:
            Tuple of (successful_count, failed_count)
        """
        logger.info(f"Loading policies from {len(urls)} URLs...")

        try:
            successful, failed = self.loader.load_policies_from_urls(urls)

            logger.info(
                f"URL policies loaded: {successful} successful, {failed} failed"
            )

            return (successful, failed)

        except Exception as e:
            logger.error(f"Failed to load policies from URLs: {e}", exc_info=True)
            return (0, len(urls))

    def ingest_policies_from_directory(
        self, directory: str
    ) -> Tuple[int, int]:
        """
        Ingest policies from a specific directory.

        Args:
            directory: Directory path containing policy files

        Returns:
            Tuple of (successful_count, failed_count)
        """
        logger.info(f"Loading policies from directory: {directory}")

        try:
            successful, failed = self.loader.load_policies_from_directory(directory)

            logger.info(
                f"Directory policies loaded: {successful} successful, {failed} failed"
            )

            return (successful, failed)

        except Exception as e:
            logger.error(
                f"Failed to load policies from directory: {e}", exc_info=True
            )
            return (0, 0)

    def add_custom_policy(
        self,
        policy_id: str,
        policy_name: str,
        policy_content: str,
        category: str,
        version: str = "1.0",
    ) -> bool:
        """
        Add a custom policy document.

        Args:
            policy_id: Unique policy identifier
            policy_name: Name of the policy
            policy_content: Policy document content
            category: Policy category (security, compliance, regulatory, etc.)
            version: Policy version (default: 1.0)

        Returns:
            True if successful, False otherwise
        """
        logger.info(
            f"Adding custom policy: {policy_name}",
            extra={
                "policy_id": policy_id,
                "category": category,
                "version": version,
            },
        )

        try:
            success = self.pinecone_client.add_policy(
                policy_id=policy_id,
                policy_name=policy_name,
                policy_content=policy_content,
                category=category,
                version=version,
            )

            if success:
                logger.info(f"Custom policy added successfully: {policy_id}")
            else:
                logger.error(f"Failed to add custom policy: {policy_id}")

            return success

        except Exception as e:
            logger.error(f"Error adding custom policy: {e}", exc_info=True)
            return False

    def update_policy(
        self,
        policy_id: str,
        policy_name: str,
        policy_content: str,
        category: str,
        version: str,
    ) -> bool:
        """
        Update an existing policy document.

        Args:
            policy_id: Unique policy identifier
            policy_name: Name of the policy
            policy_content: Updated policy content
            category: Policy category
            version: New policy version

        Returns:
            True if successful, False otherwise
        """
        logger.info(
            f"Updating policy: {policy_name}",
            extra={
                "policy_id": policy_id,
                "version": version,
            },
        )

        try:
            # Delete old policy
            self.pinecone_client.delete_policy(policy_id)

            # Add updated policy
            success = self.pinecone_client.add_policy(
                policy_id=policy_id,
                policy_name=policy_name,
                policy_content=policy_content,
                category=category,
                version=version,
            )

            if success:
                logger.info(f"Policy updated successfully: {policy_id}")
            else:
                logger.error(f"Failed to update policy: {policy_id}")

            return success

        except Exception as e:
            logger.error(f"Error updating policy: {e}", exc_info=True)
            return False

    def delete_policy(self, policy_id: str) -> bool:
        """
        Delete a policy document.

        Args:
            policy_id: Unique policy identifier

        Returns:
            True if successful, False otherwise
        """
        logger.info(f"Deleting policy: {policy_id}")

        try:
            success = self.pinecone_client.delete_policy(policy_id)

            if success:
                logger.info(f"Policy deleted successfully: {policy_id}")
            else:
                logger.error(f"Failed to delete policy: {policy_id}")

            return success

        except Exception as e:
            logger.error(f"Error deleting policy: {e}", exc_info=True)
            return False

    def get_policy_stats(self) -> Dict[str, any]:
        """
        Get statistics about stored policies.

        Returns:
            Dictionary with policy statistics
        """
        logger.info("Retrieving policy statistics...")

        try:
            stats = self.pinecone_client.get_index_stats()

            logger.info(
                "Policy statistics retrieved",
                extra={"total_policies": stats.get("total_vector_count", 0)},
            )

            return stats

        except Exception as e:
            logger.error(f"Failed to get policy statistics: {e}", exc_info=True)
            return {}

    def clear_all_policies(self) -> bool:
        """
        Clear all policies from Pinecone.

        WARNING: This is destructive and should only be used in development/testing.

        Returns:
            True if successful, False otherwise
        """
        logger.warning("Clearing all policies from Pinecone...")

        try:
            success = self.pinecone_client.clear_index()

            if success:
                logger.warning("All policies cleared from Pinecone")
            else:
                logger.error("Failed to clear policies from Pinecone")

            return success

        except Exception as e:
            logger.error(f"Error clearing policies: {e}", exc_info=True)
            return False


# Global policy ingestion service instance
_policy_ingestion_service: Optional[PolicyIngestionService] = None


def get_policy_ingestion_service() -> PolicyIngestionService:
    """
    Get or create the global policy ingestion service instance.

    Returns:
        PolicyIngestionService instance
    """
    global _policy_ingestion_service
    if _policy_ingestion_service is None:
        _policy_ingestion_service = PolicyIngestionService()
    return _policy_ingestion_service


def init_policy_ingestion() -> Tuple[int, int]:
    """
    Initialize policy ingestion and load all policies.

    Returns:
        Tuple of (total_successful, total_failed)
    """
    try:
        service = get_policy_ingestion_service()
        successful, failed = service.ingest_all_policies()
        logger.info(
            "Policy ingestion initialized",
            extra={"successful": successful, "failed": failed},
        )
        return (successful, failed)
    except Exception as e:
        logger.error(f"Error initializing policy ingestion: {e}", exc_info=True)
        return (0, 0)
