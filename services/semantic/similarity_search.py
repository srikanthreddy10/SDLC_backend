"""
Semantic Similarity Search Service for artifact retrieval and LLM context injection.

This module provides:
- Semantic similarity search using LangChain VectorStore
- Top-N similar artifact retrieval
- Context injection logic for LLM prompts
- Integration with ChromaDB for artifact embeddings
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

from chromadb_client import get_chromadb_client
from embedding_service import get_embedding_service

logger = logging.getLogger(__name__)


class SemanticSimilaritySearchService:
    """
    Service for semantic similarity search and context injection.

    Provides:
    - Semantic similarity search using LangChain VectorStore
    - Top-N similar artifact retrieval with metadata
    - Context injection for LLM prompts
    - Similarity scoring and ranking
    """

    def __init__(self) -> None:
        """Initialize semantic similarity search service."""
        self.chromadb_client = get_chromadb_client()
        self.embedding_service = get_embedding_service()

    def similarity_search(
        self,
        query: str,
        k: int = 3,
        phase_filter: Optional[str] = None,
        min_similarity: float = 0.0,
    ) -> List[Dict[str, Any]]:
        """
        Perform semantic similarity search using LangChain VectorStore.

        Args:
            query: Query text (feature description or artifact content)
            k: Number of results to return (default 3)
            phase_filter: Optional phase filter (e.g., "1" for requirements)
            min_similarity: Minimum similarity score threshold (0.0-1.0)

        Returns:
            List of similar artifacts with metadata and similarity scores
        """
        try:
            if not query or not query.strip():
                logger.warning("Empty query provided for similarity search")
                return []

            if k < 1:
                logger.warning(f"Invalid k value: {k}, using default 3")
                k = 3

            if not 0.0 <= min_similarity <= 1.0:
                logger.warning(f"Invalid min_similarity: {min_similarity}, using 0.0")
                min_similarity = 0.0

            logger.info(
                "Starting semantic similarity search",
                extra={
                    "query_length": len(query),
                    "k": k,
                    "phase_filter": phase_filter,
                    "min_similarity": min_similarity,
                },
            )

            # Perform similarity search using ChromaDB client
            results = self.chromadb_client.similarity_search(
                query=query,
                k=k,
                phase_filter=phase_filter,
            )

            # Filter by minimum similarity threshold
            filtered_results = []
            for content, similarity, metadata in results:
                if similarity >= min_similarity:
                    filtered_results.append(
                        {
                            "artifact_id": metadata.get("artifact_id"),
                            "feature_id": metadata.get("feature_id"),
                            "phase": metadata.get("phase"),
                            "version": metadata.get("version"),
                            "artifact_type": metadata.get("artifact_type"),
                            "timestamp": metadata.get("timestamp"),
                            "similarity_score": similarity,
                            "content": content,
                            "content_preview": content[:500],  # First 500 chars
                        }
                    )

            logger.info(
                "Semantic similarity search completed",
                extra={
                    "query_length": len(query),
                    "k": k,
                    "phase_filter": phase_filter,
                    "results_count": len(filtered_results),
                    "min_similarity": min_similarity,
                },
            )

            return filtered_results

        except Exception as e:
            logger.error(
                f"Semantic similarity search failed: {e}",
                extra={
                    "query_length": len(query) if query else 0,
                    "k": k,
                    "phase_filter": phase_filter,
                },
                exc_info=True,
            )
            return []

    def get_top_n_similar_artifacts(
        self,
        query: str,
        n: int = 3,
        phase: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve top-N similar artifacts for a given query.

        Args:
            query: Query text (feature description or artifact content)
            n: Number of top results to return (default 3)
            phase: Optional phase filter

        Returns:
            List of top-N similar artifacts sorted by similarity score (descending)
        """
        try:
            logger.info(
                "Retrieving top-N similar artifacts",
                extra={
                    "query_length": len(query),
                    "n": n,
                    "phase": phase,
                },
            )

            # Perform similarity search
            results = self.similarity_search(
                query=query,
                k=n,
                phase_filter=phase,
            )

            # Sort by similarity score (descending)
            sorted_results = sorted(
                results,
                key=lambda x: x["similarity_score"],
                reverse=True,
            )

            logger.info(
                "Top-N similar artifacts retrieved",
                extra={
                    "n": n,
                    "phase": phase,
                    "results_count": len(sorted_results),
                },
            )

            return sorted_results

        except Exception as e:
            logger.error(
                f"Failed to retrieve top-N similar artifacts: {e}",
                extra={
                    "query_length": len(query) if query else 0,
                    "n": n,
                    "phase": phase,
                },
                exc_info=True,
            )
            return []

    def inject_context_into_prompt(
        self,
        feature_description: str,
        phase: str,
        k: int = 3,
        include_full_content: bool = False,
    ) -> str:
        """
        Inject context from similar artifacts into LLM prompt.

        Args:
            feature_description: Feature description to search for similar artifacts
            phase: Current phase for filtering
            k: Number of similar artifacts to retrieve (default 3)
            include_full_content: Whether to include full artifact content (default False)

        Returns:
            Formatted context string for LLM prompt injection
        """
        try:
            logger.info(
                "Preparing context for LLM prompt injection",
                extra={
                    "feature_description_length": len(feature_description),
                    "phase": phase,
                    "k": k,
                    "include_full_content": include_full_content,
                },
            )

            # Get similar artifacts
            similar_artifacts = self.get_top_n_similar_artifacts(
                query=feature_description,
                n=k,
                phase=phase,
            )

            if not similar_artifacts:
                logger.info(
                    "No similar artifacts found for context injection",
                    extra={"phase": phase},
                )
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
                context_lines.append(f"   Version: {artifact['version']}")
                context_lines.append(f"   Timestamp: {artifact['timestamp']}")

                if include_full_content:
                    context_lines.append(f"   Content:\n{artifact['content']}")
                else:
                    context_lines.append(f"   Preview: {artifact['content_preview']}...")

            context = "\n".join(context_lines)

            logger.info(
                "LLM context prepared from similar artifacts",
                extra={
                    "phase": phase,
                    "similar_count": len(similar_artifacts),
                    "context_length": len(context),
                    "include_full_content": include_full_content,
                },
            )

            return context

        except Exception as e:
            logger.error(
                f"Failed to prepare LLM context: {e}",
                extra={
                    "feature_description_length": len(feature_description)
                    if feature_description
                    else 0,
                    "phase": phase,
                    "k": k,
                },
                exc_info=True,
            )
            return ""

    def get_similar_artifacts_with_scores(
        self,
        query: str,
        k: int = 3,
        phase_filter: Optional[str] = None,
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Get similar artifacts with raw similarity scores and metadata.

        Args:
            query: Query text
            k: Number of results to return
            phase_filter: Optional phase filter

        Returns:
            List of tuples: (artifact_content, similarity_score, metadata)
        """
        try:
            logger.info(
                "Retrieving similar artifacts with scores",
                extra={
                    "query_length": len(query),
                    "k": k,
                    "phase_filter": phase_filter,
                },
            )

            results = self.chromadb_client.similarity_search(
                query=query,
                k=k,
                phase_filter=phase_filter,
            )

            logger.info(
                "Similar artifacts with scores retrieved",
                extra={
                    "k": k,
                    "phase_filter": phase_filter,
                    "results_count": len(results),
                },
            )

            return results

        except Exception as e:
            logger.error(
                f"Failed to retrieve similar artifacts with scores: {e}",
                extra={
                    "query_length": len(query) if query else 0,
                    "k": k,
                    "phase_filter": phase_filter,
                },
                exc_info=True,
            )
            return []

    def batch_similarity_search(
        self,
        queries: List[str],
        k: int = 3,
        phase_filter: Optional[str] = None,
    ) -> List[List[Dict[str, Any]]]:
        """
        Perform batch similarity search for multiple queries.

        Args:
            queries: List of query texts
            k: Number of results per query
            phase_filter: Optional phase filter

        Returns:
            List of result lists, one per query
        """
        try:
            logger.info(
                "Starting batch similarity search",
                extra={
                    "query_count": len(queries),
                    "k": k,
                    "phase_filter": phase_filter,
                },
            )

            batch_results = []
            for query in queries:
                results = self.similarity_search(
                    query=query,
                    k=k,
                    phase_filter=phase_filter,
                )
                batch_results.append(results)

            logger.info(
                "Batch similarity search completed",
                extra={
                    "query_count": len(queries),
                    "k": k,
                    "phase_filter": phase_filter,
                },
            )

            return batch_results

        except Exception as e:
            logger.error(
                f"Batch similarity search failed: {e}",
                extra={
                    "query_count": len(queries),
                    "k": k,
                    "phase_filter": phase_filter,
                },
                exc_info=True,
            )
            return []

    def get_similarity_statistics(
        self,
        query: str,
        k: int = 10,
        phase_filter: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get statistics about similarity scores for a query.

        Args:
            query: Query text
            k: Number of results to analyze
            phase_filter: Optional phase filter

        Returns:
            Dictionary with similarity statistics
        """
        try:
            logger.info(
                "Computing similarity statistics",
                extra={
                    "query_length": len(query),
                    "k": k,
                    "phase_filter": phase_filter,
                },
            )

            results = self.similarity_search(
                query=query,
                k=k,
                phase_filter=phase_filter,
            )

            if not results:
                logger.info("No results for similarity statistics")
                return {
                    "query_length": len(query),
                    "k": k,
                    "phase_filter": phase_filter,
                    "result_count": 0,
                    "mean_similarity": 0.0,
                    "min_similarity": 0.0,
                    "max_similarity": 0.0,
                    "std_dev": 0.0,
                }

            scores = [r["similarity_score"] for r in results]
            mean_score = sum(scores) / len(scores)

            # Calculate standard deviation
            variance = sum((s - mean_score) ** 2 for s in scores) / len(scores)
            std_dev = variance ** 0.5

            stats = {
                "query_length": len(query),
                "k": k,
                "phase_filter": phase_filter,
                "result_count": len(results),
                "mean_similarity": mean_score,
                "min_similarity": min(scores),
                "max_similarity": max(scores),
                "std_dev": std_dev,
            }

            logger.info(
                "Similarity statistics computed",
                extra=stats,
            )

            return stats

        except Exception as e:
            logger.error(
                f"Failed to compute similarity statistics: {e}",
                extra={
                    "query_length": len(query) if query else 0,
                    "k": k,
                    "phase_filter": phase_filter,
                },
                exc_info=True,
            )
            return {}


# Global semantic similarity search service instance
_semantic_search_service: Optional[SemanticSimilaritySearchService] = None


def get_semantic_similarity_search_service() -> SemanticSimilaritySearchService:
    """
    Get or create the global semantic similarity search service instance.

    Returns:
        SemanticSimilaritySearchService instance
    """
    global _semantic_search_service
    if _semantic_search_service is None:
        _semantic_search_service = SemanticSimilaritySearchService()
    return _semantic_search_service
