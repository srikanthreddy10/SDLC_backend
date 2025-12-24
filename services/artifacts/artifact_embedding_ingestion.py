"""
Artifact Embedding Ingestion Service
Handles async ingestion of artifacts into ChromaDB via Redis queue
Processes embedding tasks asynchronously to avoid blocking artifact commit operations
"""

import logging
import json
import time
from typing import Optional, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session

from clients.redis_client import get_queue, get_redis, DistributedLock
from services.embedding.embedding_service import get_embedding_service
from services.artifacts.artifact_versioning_service import get_artifact_versioning_service
from core.models import Feature, ArtifactVersion
from errors.error_handler import APIError, ErrorCode

logger = logging.getLogger(__name__)


class EmbeddingIngestionError(APIError):
    """Artifact embedding ingestion error"""

    def __init__(
        self,
        message: str,
        error_code: ErrorCode = ErrorCode.INTERNAL_SERVER_ERROR,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            error_code=error_code,
            message=message,
            status_code=500,
            details=details,
        )


class ArtifactEmbeddingIngestionService:
    """
    Service for async artifact embedding ingestion via Redis queue
    
    Workflow:
    1. Artifact is committed to GitHub (Task 22)
    2. Webhook triggers embedding ingestion (enqueue_artifact_embedding)
    3. Background worker processes queue (process_embedding_queue)
    4. Artifact is embedded and stored in ChromaDB
    5. Metadata is stored for semantic search
    """

    def __init__(self):
        """Initialize embedding ingestion service"""
        self.embeddings_queue = get_queue("embeddings")
        self.embedding_service = get_embedding_service()
        self.artifact_versioning_service = get_artifact_versioning_service()
        self.redis_client = get_redis()

    def enqueue_artifact_embedding(
        self,
        artifact_id: str,
        feature_id: str,
        phase: int,
        version: int,
        artifact_type: str,
        priority: int = 0,
    ) -> str:
        """
        Enqueue an artifact for embedding ingestion

        This is called after an artifact is committed to GitHub.
        The artifact is queued for async processing to avoid blocking the commit operation.

        Args:
            artifact_id: Unique artifact identifier
            feature_id: Reference to feature
            phase: Phase number (1-7)
            version: Version number for this phase
            artifact_type: Type of artifact (markdown, plantuml, code, yaml)
            priority: Priority level (higher = more important, default 0)

        Returns:
            Task ID for tracking

        Raises:
            EmbeddingIngestionError: If enqueueing fails
        """
        try:
            task_data = {
                "artifact_id": artifact_id,
                "feature_id": feature_id,
                "phase": phase,
                "version": version,
                "artifact_type": artifact_type,
            }

            task_id = self.embeddings_queue.enqueue(task_data, priority=priority)

            logger.info(
                "Artifact embedding task enqueued",
                extra={
                    "task_id": task_id,
                    "artifact_id": artifact_id,
                    "feature_id": feature_id,
                    "phase": phase,
                    "priority": priority,
                },
            )

            return task_id

        except Exception as e:
            logger.error(
                f"Failed to enqueue artifact embedding: {e}",
                extra={"artifact_id": artifact_id},
                exc_info=True,
            )
            raise EmbeddingIngestionError(
                f"Failed to enqueue artifact embedding: {str(e)}",
                ErrorCode.INTERNAL_SERVER_ERROR,
                {"artifact_id": artifact_id},
            )

    def process_embedding_task(
        self,
        db: Session,
        task: Dict[str, Any],
    ) -> bool:
        """
        Process a single embedding task from the queue

        This is called by the background worker to process queued embedding tasks.
        Retrieves the artifact from PostgreSQL and ingests it into ChromaDB.

        Args:
            db: Database session
            task: Task data from queue

        Returns:
            True if successful, False otherwise
        """
        task_id = task.get("id")
        artifact_id = task.get("data", {}).get("artifact_id")
        feature_id = task.get("data", {}).get("feature_id")
        phase = task.get("data", {}).get("phase")
        version = task.get("data", {}).get("version")
        artifact_type = task.get("data", {}).get("artifact_type")

        try:
            logger.info(
                "Processing embedding task",
                extra={
                    "task_id": task_id,
                    "artifact_id": artifact_id,
                    "feature_id": feature_id,
                    "phase": phase,
                },
            )

            # Retrieve artifact from PostgreSQL
            artifact_version = db.query(ArtifactVersion).filter(
                ArtifactVersion.feature_id == feature_id,
                ArtifactVersion.phase == phase,
                ArtifactVersion.version_number == version,
            ).first()

            if not artifact_version:
                logger.warning(
                    "Artifact version not found",
                    extra={
                        "feature_id": feature_id,
                        "phase": phase,
                        "version": version,
                    },
                )
                self.embeddings_queue.mark_failed(
                    task_id,
                    f"Artifact version not found: {feature_id}/{phase}/{version}",
                )
                return False

            # Ingest artifact into ChromaDB
            success = self.embedding_service.ingest_artifact(
                artifact_id=artifact_id,
                artifact_content=artifact_version.artifact_content,
                feature_id=feature_id,
                phase=str(phase),
                version=version,
                artifact_type=artifact_type,
            )

            if success:
                logger.info(
                    "Artifact embedding ingested successfully",
                    extra={
                        "task_id": task_id,
                        "artifact_id": artifact_id,
                        "feature_id": feature_id,
                        "phase": phase,
                    },
                )
                self.embeddings_queue.mark_completed(task_id)
                return True
            else:
                logger.error(
                    "Failed to ingest artifact embedding",
                    extra={
                        "task_id": task_id,
                        "artifact_id": artifact_id,
                        "feature_id": feature_id,
                    },
                )
                self.embeddings_queue.mark_failed(
                    task_id,
                    "Failed to ingest artifact into ChromaDB",
                )
                return False

        except Exception as e:
            logger.error(
                f"Error processing embedding task: {e}",
                extra={
                    "task_id": task_id,
                    "artifact_id": artifact_id,
                },
                exc_info=True,
            )
            self.embeddings_queue.mark_failed(task_id, str(e))
            return False

    def process_embedding_queue(
        self,
        db: Session,
        batch_size: int = 10,
        timeout: int = 30,
    ) -> Dict[str, Any]:
        """
        Process a batch of embedding tasks from the queue

        This is the main worker loop that processes queued embedding tasks.
        Should be called periodically (e.g., every 5 seconds) or run as a background job.

        Args:
            db: Database session
            batch_size: Number of tasks to process in one batch (default 10)
            timeout: Timeout per task in seconds (default 30)

        Returns:
            Dictionary with processing statistics
        """
        stats = {
            "processed": 0,
            "succeeded": 0,
            "failed": 0,
            "queue_size": 0,
            "processing_size": 0,
            "completed_size": 0,
        }

        try:
            logger.info(
                "Starting embedding queue processing",
                extra={"batch_size": batch_size},
            )

            # Process up to batch_size tasks
            for _ in range(batch_size):
                task = self.embeddings_queue.dequeue()
                if not task:
                    break

                stats["processed"] += 1

                # Process task with timeout
                try:
                    start_time = time.time()
                    success = self.process_embedding_task(db, task)

                    elapsed = time.time() - start_time
                    if success:
                        stats["succeeded"] += 1
                        logger.info(
                            "Embedding task completed",
                            extra={
                                "task_id": task.get("id"),
                                "elapsed_seconds": elapsed,
                            },
                        )
                    else:
                        stats["failed"] += 1

                except Exception as e:
                    stats["failed"] += 1
                    logger.error(
                        f"Error processing embedding task: {e}",
                        extra={"task_id": task.get("id")},
                        exc_info=True,
                    )

            # Get queue statistics
            stats["queue_size"] = self.embeddings_queue.get_queue_size()
            stats["processing_size"] = self.embeddings_queue.get_processing_size()
            stats["completed_size"] = self.embeddings_queue.get_completed_size()

            logger.info(
                "Embedding queue processing completed",
                extra=stats,
            )

            return stats

        except Exception as e:
            logger.error(
                f"Error in embedding queue processing: {e}",
                exc_info=True,
            )
            return stats

    def get_queue_status(self) -> Dict[str, Any]:
        """
        Get current status of the embedding queue

        Returns:
            Dictionary with queue statistics
        """
        try:
            return {
                "queue_size": self.embeddings_queue.get_queue_size(),
                "processing_size": self.embeddings_queue.get_processing_size(),
                "completed_size": self.embeddings_queue.get_completed_size(),
                "timestamp": datetime.utcnow().isoformat() + "Z",
            }
        except Exception as e:
            logger.error(f"Failed to get queue status: {e}", exc_info=True)
            return {}

    def clear_queue(self) -> bool:
        """
        Clear all tasks from the embedding queue

        WARNING: This is destructive and should only be used in development/testing.

        Returns:
            True if successful, False otherwise
        """
        try:
            self.embeddings_queue.clear_queue()
            logger.warning("Embedding queue cleared (all tasks deleted)")
            return True
        except Exception as e:
            logger.error(f"Failed to clear embedding queue: {e}", exc_info=True)
            return False


# Global artifact embedding ingestion service instance
_embedding_ingestion_service: Optional[ArtifactEmbeddingIngestionService] = None


def get_artifact_embedding_ingestion_service() -> ArtifactEmbeddingIngestionService:
    """
    Get or create the global artifact embedding ingestion service instance

    Returns:
        ArtifactEmbeddingIngestionService instance
    """
    global _embedding_ingestion_service
    if _embedding_ingestion_service is None:
        _embedding_ingestion_service = ArtifactEmbeddingIngestionService()
    return _embedding_ingestion_service


def reset_artifact_embedding_ingestion_service() -> None:
    """Reset the global artifact embedding ingestion service instance (for testing)"""
    global _embedding_ingestion_service
    _embedding_ingestion_service = None
