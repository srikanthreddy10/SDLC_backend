"""
Pinecone client configuration and LangChain VectorStore integration for policy embeddings.

This module provides:
- Pinecone client initialization and connection management
- LangChain VectorStore wrapper for Pinecone
- Policy document embedding and storage
- Policy retrieval for RAG (Retrieval-Augmented Generation)
- Policy document loading from files or external sources
"""

import logging
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from core.config import get_settings
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Pinecone
from langchain_core.documents import Document

logger = logging.getLogger(__name__)

try:
    from pinecone import Pinecone as PineconeClient
    from pinecone import ServerlessSpec
except Exception as e:
    # Handle both ImportError and the exception from new pinecone package
    logger.warning(f"Failed to import from pinecone: {e}")
    PineconeClient = None
    ServerlessSpec = None


class PineconeClientWrapper:
    """
    Pinecone client wrapper for policy embeddings and RAG.

    Provides:
    - Connection management to Pinecone
    - LangChain VectorStore integration
    - Embedding model configuration
    - Policy document ingestion and storage
    - Policy retrieval for RAG
    - Metadata storage and filtering
    """

    def __init__(self) -> None:
        """Initialize Pinecone client."""
        self.settings = get_settings()
        self.embeddings: Optional[HuggingFaceEmbeddings] = None
        self.vector_store: Optional[Pinecone] = None
        self.pinecone_client: Optional[PineconeClient] = None
        self.index_name = self.settings.pinecone.index_name

    def initialize(self) -> bool:
        """
        Initialize Pinecone client and embeddings model.

        Returns:
            True if initialization successful, False otherwise
        """
        try:
            # Check if Pinecone is available
            if PineconeClient is None:
                logger.warning(
                    "Pinecone client not available - policy RAG will be unavailable"
                )
                return False

            # Validate API key
            if not self.settings.pinecone.api_key:
                logger.warning(
                    "Pinecone API key not configured - policy RAG will be unavailable"
                )
                return False

            # Initialize embeddings model (sentence-transformers)
            logger.info("Initializing embeddings model (sentence-transformers)...")
            self.embeddings = HuggingFaceEmbeddings(
                model_name="sentence-transformers/all-MiniLM-L6-v2",
                model_kwargs={"device": "cpu"},
                encode_kwargs={"normalize_embeddings": True},
            )
            logger.info("Embeddings model initialized successfully")

            # Initialize Pinecone client
            logger.info(
                "Initializing Pinecone client",
                extra={
                    "environment": self.settings.pinecone.environment,
                    "index_name": self.index_name,
                },
            )

            # Create Pinecone client
            self.pinecone_client = PineconeClient(
                api_key=self.settings.pinecone.api_key,
            )

            # Create or get index
            self._ensure_index_exists()

            # Initialize LangChain VectorStore
            self.vector_store = Pinecone(
                index_name=self.index_name,
                embedding=self.embeddings,
            )

            logger.info("Pinecone VectorStore initialized successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize Pinecone client: {e}", exc_info=True)
            return False

    def _ensure_index_exists(self) -> bool:
        """
        Ensure Pinecone index exists, create if necessary.

        Returns:
            True if index exists or was created, False otherwise
        """
        if not self.pinecone_client:
            logger.error("Pinecone client not initialized")
            return False

        try:
            # List existing indexes
            indexes = self.pinecone_client.list_indexes()
            index_names = [idx.name for idx in indexes]

            if self.index_name in index_names:
                logger.info(f"Pinecone index already exists: {self.index_name}")
                return True

            # Create index if it doesn't exist
            logger.info(f"Creating Pinecone index: {self.index_name}")
            self.pinecone_client.create_index(
                name=self.index_name,
                dimension=384,  # all-MiniLM-L6-v2 produces 384-dim embeddings
                metric="cosine",
                spec=ServerlessSpec(cloud="aws", region="us-west-1"),
            )

            logger.info(f"Pinecone index created successfully: {self.index_name}")
            return True

        except Exception as e:
            logger.error(f"Failed to ensure Pinecone index exists: {e}", exc_info=True)
            return False

    def add_policy(
        self,
        policy_id: str,
        policy_name: str,
        policy_content: str,
        category: str,
        version: str,
    ) -> bool:
        """
        Add a policy document to Pinecone with metadata.

        Args:
            policy_id: Unique policy identifier
            policy_name: Name of the policy (e.g., "OWASP Top-10")
            policy_content: The policy document content
            category: Category of policy (e.g., "security", "compliance", "regulatory")
            version: Version of the policy

        Returns:
            True if successful, False otherwise
        """
        if not self.vector_store or not self.embeddings:
            logger.error("Pinecone client not initialized")
            return False

        try:
            # Prepare metadata
            metadata = {
                "policy_id": policy_id,
                "policy_name": policy_name,
                "category": category,
                "version": version,
            }

            # Create document
            doc = Document(page_content=policy_content, metadata=metadata)

            # Add to Pinecone
            self.vector_store.add_documents([doc], ids=[policy_id])

            logger.info(
                "Policy added to Pinecone",
                extra={
                    "policy_id": policy_id,
                    "policy_name": policy_name,
                    "category": category,
                    "version": version,
                },
            )
            return True

        except Exception as e:
            logger.error(
                f"Failed to add policy to Pinecone: {e}",
                extra={"policy_id": policy_id},
                exc_info=True,
            )
            return False

    def add_policies_batch(
        self, policies: List[Dict[str, str]]
    ) -> Tuple[int, int]:
        """
        Add multiple policies to Pinecone in batch.

        Args:
            policies: List of policy dicts with keys:
                - policy_id: Unique identifier
                - policy_name: Policy name
                - policy_content: Policy content
                - category: Policy category
                - version: Policy version

        Returns:
            Tuple of (successful_count, failed_count)
        """
        if not self.vector_store:
            logger.error("Pinecone client not initialized")
            return (0, len(policies))

        successful = 0
        failed = 0

        for policy in policies:
            if self.add_policy(
                policy_id=policy.get("policy_id", ""),
                policy_name=policy.get("policy_name", ""),
                policy_content=policy.get("policy_content", ""),
                category=policy.get("category", ""),
                version=policy.get("version", ""),
            ):
                successful += 1
            else:
                failed += 1

        logger.info(
            "Batch policy ingestion completed",
            extra={"successful": successful, "failed": failed},
        )

        return (successful, failed)

    def retrieve_policies(
        self,
        query: str,
        k: int = 3,
        category_filter: Optional[str] = None,
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Retrieve relevant policies based on query using semantic search.

        Args:
            query: Query text (feature description or artifact content)
            k: Number of policies to retrieve (default 3)
            category_filter: Optional category filter (e.g., "security")

        Returns:
            List of tuples: (policy_content, similarity_score, metadata)
        """
        if not self.vector_store:
            logger.error("Pinecone client not initialized")
            return []

        try:
            # Perform similarity search with metadata
            results = self.vector_store.similarity_search_with_score(query, k=k)

            # Filter by category if specified
            filtered_results = []
            for doc, score in results:
                metadata = doc.metadata
                if category_filter and metadata.get("category") != category_filter:
                    continue

                # Convert score to similarity (1 - distance for cosine)
                similarity = 1 - score

                filtered_results.append((doc.page_content, similarity, metadata))

            logger.info(
                "Policy retrieval completed",
                extra={
                    "query_length": len(query),
                    "k": k,
                    "category_filter": category_filter,
                    "results_count": len(filtered_results),
                },
            )

            return filtered_results

        except Exception as e:
            logger.error(f"Policy retrieval failed: {e}", exc_info=True)
            return []

    def get_policy_by_id(self, policy_id: str) -> Optional[Tuple[str, Dict[str, Any]]]:
        """
        Retrieve a policy by ID from Pinecone.

        Args:
            policy_id: Policy identifier

        Returns:
            Tuple of (policy_content, metadata) or None if not found
        """
        if not self.vector_store:
            logger.error("Pinecone client not initialized")
            return None

        try:
            # Get policy by ID
            results = self.vector_store.get(ids=[policy_id])

            if not results or not results.get("documents"):
                logger.warning(f"Policy not found: {policy_id}")
                return None

            policy_content = results["documents"][0]
            metadata = results["metadatas"][0] if results.get("metadatas") else {}

            logger.info(f"Retrieved policy from Pinecone: {policy_id}")
            return (policy_content, metadata)

        except Exception as e:
            logger.error(f"Failed to retrieve policy: {e}", exc_info=True)
            return None

    def delete_policy(self, policy_id: str) -> bool:
        """
        Delete a policy from Pinecone.

        Args:
            policy_id: Policy identifier

        Returns:
            True if successful, False otherwise
        """
        if not self.vector_store:
            logger.error("Pinecone client not initialized")
            return False

        try:
            self.vector_store.delete(ids=[policy_id])
            logger.info(f"Policy deleted from Pinecone: {policy_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to delete policy: {e}", exc_info=True)
            return False

    def get_index_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the Pinecone index.

        Returns:
            Dictionary with index statistics
        """
        if not self.pinecone_client:
            logger.error("Pinecone client not initialized")
            return {}

        try:
            # Get index stats
            index = self.pinecone_client.Index(self.index_name)
            stats = index.describe_index_stats()

            logger.info(
                "Retrieved Pinecone index stats",
                extra={
                    "index_name": self.index_name,
                    "total_vector_count": stats.total_vector_count,
                },
            )

            return {
                "index_name": self.index_name,
                "total_vector_count": stats.total_vector_count,
                "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
                "embedding_dimension": 384,  # all-MiniLM-L6-v2 produces 384-dim embeddings
                "metric": "cosine",
            }

        except Exception as e:
            logger.error(f"Failed to get index stats: {e}", exc_info=True)
            return {}

    def clear_index(self) -> bool:
        """
        Clear all policies from the Pinecone index.

        WARNING: This is destructive and should only be used in development/testing.

        Returns:
            True if successful, False otherwise
        """
        if not self.pinecone_client:
            logger.error("Pinecone client not initialized")
            return False

        try:
            # Delete all vectors in index
            index = self.pinecone_client.Index(self.index_name)
            index.delete(delete_all=True)

            logger.warning("Pinecone index cleared (all policies deleted)")
            return True

        except Exception as e:
            logger.error(f"Failed to clear index: {e}", exc_info=True)
            return False


# Global Pinecone client instance
_pinecone_client: Optional[PineconeClientWrapper] = None


@lru_cache(maxsize=1)
def get_pinecone_client() -> PineconeClientWrapper:
    """
    Get or create the global Pinecone client instance.

    Returns:
        PineconeClientWrapper instance
    """
    global _pinecone_client
    if _pinecone_client is None:
        _pinecone_client = PineconeClientWrapper()
    return _pinecone_client


def init_pinecone() -> bool:
    """
    Initialize Pinecone client and embeddings.

    Returns:
        True if initialization successful, False otherwise
    """
    try:
        client = get_pinecone_client()
        if client.initialize():
            logger.info("Pinecone client initialized successfully")
            return True
        else:
            logger.warning("Pinecone client initialization returned False")
            return False
    except Exception as e:
        logger.error(f"Error initializing Pinecone: {e}", exc_info=True)
        return False
