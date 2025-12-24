"""
Artifact embedding service for semantic search and similarity matching.

This module provides:
- Artifact embedding ingestion into ChromaDB
- Semantic similarity search
- Artifact drift detection
- Integration with LLM context injection
"""

import logging
from typing import List, Optional, Tuple, Dict, Any
from datetime import datetime
from chromadb_client import get_chromadb_client

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Service for managing artifact embeddings and semantic search.

    Provides:
    - Artifact embedding ingestion
    - Semantic similarity search
    - Drift detection
    - Context injection for LLM prompts
    """

    def __init__(self) -> None:
        """Initialize embedding service."""
        self.chromadb_client = get_chromadb_client()

    def ingest_artifact(
        self,
        artifact_id: str,
        artifact_content: str,
        feature_id: str,
        phase: str,
        version: int,
        artifact_type: str,
    ) -> bool:
        """
        Ingest an artifact into ChromaDB for semantic search.

        Args:
            artifact_id: Unique artifact identifier
            artifact_content: The artifact content
            feature_id: Reference to feature
            phase: Phase number (1-7)
            version: Version number for this phase
            artifact_type: Type of artifact (markdown, plantuml, code, yaml)

        Returns:
            True if successful, False otherwise
        """
        try:
            timestamp = datetime.utcnow().isoformat() + "Z"

            result = self.chromadb_client.add_artifact(
                artifact_id=artifact_id,
                artifact_content=artifact_content,
                feature_id=feature_id,
                phase=phase,
                version=version,
                artifact_type=artifact_type,
                timestamp=timestamp,
            )

            if result:
                logger.info(
                    "Artifact ingested for semantic search",
                    extra={
                        "artifact_id": artifact_id,
                        "feature_id": feature_id,
                        "phase": phase,
                        "content_length": len(artifact_content),
                    },
                )
            return result

        except Exception as e:
            logger.error(
                f"Failed to ingest artifact: {e}",
                extra={"artifact_id": artifact_id},
                exc_info=True,
            )
            return False

    def find_similar_artifacts(
        self,
        query: str,
        k: int = 3,
        phase_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Find semantically similar artifacts.

        Args:
            query: Query text (feature description or artifact content)
            k: Number of results to return (default 3)
            phase_filter: Optional phase filter

        Returns:
            List of similar artifacts with metadata and similarity scores
        """
        try:
            results = self.chromadb_client.similarity_search(
                query=query,
                k=k,
                phase_filter=phase_filter,
            )

            similar_artifacts = []
            for content, similarity, metadata in results:
                similar_artifacts.append(
                    {
                        "artifact_id": metadata.get("artifact_id"),
                        "feature_id": metadata.get("feature_id"),
                        "phase": metadata.get("phase"),
                        "version": metadata.get("version"),
                        "artifact_type": metadata.get("artifact_type"),
                        "similarity_score": similarity,
                        "content_preview": content[:500],  # First 500 chars
                    }
                )

            logger.info(
                "Similar artifacts found",
                extra={
                    "query_length": len(query),
                    "k": k,
                    "phase_filter": phase_filter,
                    "results_count": len(similar_artifacts),
                },
            )

            return similar_artifacts

        except Exception as e:
            logger.error(f"Failed to find similar artifacts: {e}", exc_info=True)
            return []

    def get_context_for_llm(
        self,
        feature_description: str,
        phase: str,
        k: int = 3,
    ) -> str:
        """
        Get context from similar artifacts for LLM prompt injection.

        Args:
            feature_description: Feature description to search for similar artifacts
            phase: Current phase for filtering
            k: Number of similar artifacts to retrieve

        Returns:
            Formatted context string for LLM prompt
        """
        try:
            similar_artifacts = self.find_similar_artifacts(
                query=feature_description,
                k=k,
                phase_filter=phase,
            )

            if not similar_artifacts:
                logger.info("No similar artifacts found for context injection")
                return ""

            # Format context for LLM prompt
            context_lines = [
                "Here are similar artifacts from past features that can guide your generation:\n"
            ]

            for i, artifact in enumerate(similar_artifacts, 1):
                context_lines.append(
                    f"\n{i}. Feature {artifact['feature_id']} - Phase {artifact['phase']} "
                    f"(Similarity: {artifact['similarity_score']:.2%})"
                )
                context_lines.append(f"   Type: {artifact['artifact_type']}")
                context_lines.append(f"   Preview: {artifact['content_preview']}...")

            context = "\n".join(context_lines)

            logger.info(
                "LLM context prepared from similar artifacts",
                extra={
                    "phase": phase,
                    "similar_count": len(similar_artifacts),
                    "context_length": len(context),
                },
            )

            return context

        except Exception as e:
            logger.error(f"Failed to prepare LLM context: {e}", exc_info=True)
            return ""

    def detect_drift(
        self,
        new_artifact_content: str,
        phase: str,
        similarity_threshold: float = 0.7,
    ) -> Tuple[bool, float]:
        """
        Detect artifact drift by comparing to historical patterns.

        Args:
            new_artifact_content: New artifact content
            phase: Phase number
            similarity_threshold: Threshold for drift detection (default 0.7)

        Returns:
            Tuple of (is_drift_detected, average_similarity)
        """
        try:
            # Find similar artifacts from the same phase
            similar_artifacts = self.find_similar_artifacts(
                query=new_artifact_content,
                k=5,
                phase_filter=phase,
            )

            if not similar_artifacts:
                logger.info(
                    "No historical artifacts found for drift detection",
                    extra={"phase": phase},
                )
                return False, 0.0

            # Calculate average similarity
            similarities = [a["similarity_score"] for a in similar_artifacts]
            avg_similarity = sum(similarities) / len(similarities)

            # Detect drift if average similarity is below threshold
            is_drift = avg_similarity < similarity_threshold

            if is_drift:
                logger.warning(
                    "Artifact drift detected",
                    extra={
                        "phase": phase,
                        "avg_similarity": avg_similarity,
                        "threshold": similarity_threshold,
                    },
                )
            else:
                logger.info(
                    "Artifact drift check passed",
                    extra={
                        "phase": phase,
                        "avg_similarity": avg_similarity,
                    },
                )

            return is_drift, avg_similarity

        except Exception as e:
            logger.error(f"Failed to detect drift: {e}", exc_info=True)
            return False, 0.0

    def get_collection_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the embedding collection.

        Returns:
            Dictionary with collection statistics
        """
        try:
            stats = self.chromadb_client.get_collection_stats()
            logger.info("Retrieved embedding collection stats", extra=stats)
            return stats
        except Exception as e:
            logger.error(f"Failed to get collection stats: {e}", exc_info=True)
            return {}


# Global embedding service instance
_embedding_service: Optional[EmbeddingService] = None


def get_embedding_service() -> EmbeddingService:
    """
    Get or create the global embedding service instance.

    Returns:
        EmbeddingService instance
    """
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service
