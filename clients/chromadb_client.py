"""
ChromaDB client configuration and LangChain VectorStore integration.

This module provides:
- ChromaDB client initialization and connection management
- LangChain VectorStore wrapper for ChromaDB
- Embedding model configuration (sentence-transformers)
- Artifact embedding ingestion and semantic search
"""

import logging
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from core.config import get_settings
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma

logger = logging.getLogger(__name__)


class ChromaDBClient:
    """
    ChromaDB client wrapper for artifact embeddings and semantic search.

    Provides:
    - Connection management to ChromaDB
    - LangChain VectorStore integration
    - Embedding model configuration
    - Semantic similarity search
    - Artifact metadata storage
    """

    def __init__(self) -> None:
        """Initialize ChromaDB client."""
        self.settings = get_settings()
        self.embeddings: Optional[HuggingFaceEmbeddings] = None
        self.vector_store: Optional[Chroma] = None
        self.collection_name = "artifacts"

    def initialize(self) -> bool:
        """
        Initialize ChromaDB client and embeddings model.

        Returns:
            True if initialization successful, False otherwise
        """
        try:
            # Initialize embeddings model (sentence-transformers)
            logger.info("Initializing embeddings model (sentence-transformers)...")
            self.embeddings = HuggingFaceEmbeddings(
                model_name="sentence-transformers/all-MiniLM-L6-v2",
                model_kwargs={"device": "cpu"},
                encode_kwargs={"normalize_embeddings": True},
            )
            logger.info("Embeddings model initialized successfully")

            # Initialize ChromaDB VectorStore
            logger.info(
                "Initializing ChromaDB VectorStore",
                extra={
                    "host": self.settings.chromadb.host,
                    "port": self.settings.chromadb.port,
                    "collection": self.collection_name,
                },
            )

            # Create ChromaDB client with HTTP connection
            self.vector_store = Chroma(
                collection_name=self.collection_name,
                embedding_function=self.embeddings,
                client_type="http",
                host=self.settings.chromadb.host,
                port=self.settings.chromadb.port,
                persist_directory=None,  # Use HTTP client, not persistent
            )

            logger.info("ChromaDB VectorStore initialized successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB client: {e}", exc_info=True)
            return False

    def add_artifact(
        self,
        artifact_id: str,
        artifact_content: str,
        feature_id: str,
        phase: str,
        version: int,
        artifact_type: str,
        timestamp: str,
    ) -> bool:
        """
        Add an artifact to ChromaDB with metadata.

        Args:
            artifact_id: Unique artifact identifier
            artifact_content: The artifact content (Markdown, code, etc.)
            feature_id: Reference to feature
            phase: Phase number (1-7)
            version: Version number for this phase
            artifact_type: Type of artifact (markdown, plantuml, code, yaml)
            timestamp: Creation timestamp (ISO format)

        Returns:
            True if successful, False otherwise
        """
        if not self.vector_store or not self.embeddings:
            logger.error("ChromaDB client not initialized")
            return False

        try:
            # Prepare metadata
            metadata = {
                "artifact_id": artifact_id,
                "feature_id": feature_id,
                "phase": str(phase),
                "version": str(version),
                "artifact_type": artifact_type,
                "timestamp": timestamp,
            }

            # Add to ChromaDB with metadata
            self.vector_store.add_texts(
                texts=[artifact_content],
                metadatas=[metadata],
                ids=[artifact_id],
            )

            logger.info(
                "Artifact added to ChromaDB",
                extra={
                    "artifact_id": artifact_id,
                    "feature_id": feature_id,
                    "phase": phase,
                    "version": version,
                },
            )
            return True

        except Exception as e:
            logger.error(
                f"Failed to add artifact to ChromaDB: {e}",
                extra={"artifact_id": artifact_id},
                exc_info=True,
            )
            return False

    def similarity_search(
        self,
        query: str,
        k: int = 3,
        phase_filter: Optional[str] = None,
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Perform semantic similarity search in ChromaDB.

        Args:
            query: Query text (feature description or artifact content)
            k: Number of results to return (default 3)
            phase_filter: Optional phase filter (e.g., "1" for requirements)

        Returns:
            List of tuples: (artifact_content, similarity_score, metadata)
        """
        if not self.vector_store:
            logger.error("ChromaDB client not initialized")
            return []

        try:
            # Perform similarity search with metadata
            results = self.vector_store.similarity_search_with_score(query, k=k)

            # Filter by phase if specified
            filtered_results = []
            for doc, score in results:
                metadata = doc.metadata
                if phase_filter and metadata.get("phase") != phase_filter:
                    continue

                # Convert score to similarity (1 - distance)
                similarity = 1 - score

                filtered_results.append((doc.page_content, similarity, metadata))

            logger.info(
                "Similarity search completed",
                extra={
                    "query_length": len(query),
                    "k": k,
                    "phase_filter": phase_filter,
                    "results_count": len(filtered_results),
                },
            )

            return filtered_results

        except Exception as e:
            logger.error(f"Similarity search failed: {e}", exc_info=True)
            return []

    def get_artifact_by_id(self, artifact_id: str) -> Optional[Tuple[str, Dict[str, Any]]]:
        """
        Retrieve an artifact by ID from ChromaDB.

        Args:
            artifact_id: Artifact identifier

        Returns:
            Tuple of (artifact_content, metadata) or None if not found
        """
        if not self.vector_store:
            logger.error("ChromaDB client not initialized")
            return None

        try:
            # Get artifact by ID
            results = self.vector_store.get(ids=[artifact_id])

            if not results or not results.get("documents"):
                logger.warning(f"Artifact not found: {artifact_id}")
                return None

            artifact_content = results["documents"][0]
            metadata = results["metadatas"][0] if results.get("metadatas") else {}

            logger.info(f"Retrieved artifact from ChromaDB: {artifact_id}")
            return (artifact_content, metadata)

        except Exception as e:
            logger.error(f"Failed to retrieve artifact: {e}", exc_info=True)
            return None

    def delete_artifact(self, artifact_id: str) -> bool:
        """
        Delete an artifact from ChromaDB.

        Args:
            artifact_id: Artifact identifier

        Returns:
            True if successful, False otherwise
        """
        if not self.vector_store:
            logger.error("ChromaDB client not initialized")
            return False

        try:
            self.vector_store.delete(ids=[artifact_id])
            logger.info(f"Artifact deleted from ChromaDB: {artifact_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to delete artifact: {e}", exc_info=True)
            return False

    def get_collection_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the ChromaDB collection.

        Returns:
            Dictionary with collection statistics
        """
        if not self.vector_store:
            logger.error("ChromaDB client not initialized")
            return {}

        try:
            # Get collection info
            collection = self.vector_store._collection
            count = collection.count()

            logger.info(
                "Retrieved ChromaDB collection stats",
                extra={"collection_name": self.collection_name, "artifact_count": count},
            )

            return {
                "collection_name": self.collection_name,
                "artifact_count": count,
                "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
                "embedding_dimension": 384,  # all-MiniLM-L6-v2 produces 384-dim embeddings
            }

        except Exception as e:
            logger.error(f"Failed to get collection stats: {e}", exc_info=True)
            return {}

    def clear_collection(self) -> bool:
        """
        Clear all artifacts from the ChromaDB collection.

        WARNING: This is destructive and should only be used in development/testing.

        Returns:
            True if successful, False otherwise
        """
        if not self.vector_store:
            logger.error("ChromaDB client not initialized")
            return False

        try:
            # Delete all documents in collection
            collection = self.vector_store._collection
            collection.delete(where={})  # Delete all documents

            logger.warning("ChromaDB collection cleared (all artifacts deleted)")
            return True

        except Exception as e:
            logger.error(f"Failed to clear collection: {e}", exc_info=True)
            return False


# Global ChromaDB client instance
_chromadb_client: Optional[ChromaDBClient] = None


@lru_cache(maxsize=1)
def get_chromadb_client() -> ChromaDBClient:
    """
    Get or create the global ChromaDB client instance.

    Returns:
        ChromaDBClient instance
    """
    global _chromadb_client
    if _chromadb_client is None:
        _chromadb_client = ChromaDBClient()
    return _chromadb_client


def init_chromadb() -> bool:
    """
    Initialize ChromaDB client and embeddings.

    Returns:
        True if initialization successful, False otherwise
    """
    try:
        client = get_chromadb_client()
        if client.initialize():
            logger.info("ChromaDB client initialized successfully")
            return True
        else:
            logger.error("Failed to initialize ChromaDB client")
            return False
    except Exception as e:
        logger.error(f"Error initializing ChromaDB: {e}", exc_info=True)
        return False
