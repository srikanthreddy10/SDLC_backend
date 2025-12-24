"""
Integration between Artifact Commit Service and Embedding Ingestion
Triggers async embedding ingestion when artifacts are committed to GitHub
"""

import logging
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from core.models import Feature, ArtifactVersion
from services.artifacts.artifact_embedding_ingestion import (
    get_artifact_embedding_ingestion_service,
)
from errors.error_handler import APIError, ErrorCode

logger = logging.getLogger(__name__)


class ArtifactCommitEmbeddingIntegration:
    """
    Integration service that triggers embedding ingestion after artifact commits
    
    Workflow:
    1. Artifact is committed to GitHub (artifact_commit_service)
    2. This service is called to trigger embedding ingestion
    3. Embedding task is enqueued to Redis
    4. Background worker processes the task asynchronously
    """

    def __init__(self):
        """Initialize integration service"""
        self.embedding_ingestion_service = get_artifact_embedding_ingestion_service()

    def trigger_embedding_ingestion(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        artifact_type: str,
        priority: int = 0,
    ) -> Optional[str]:
        """
        Trigger async embedding ingestion for an artifact

        This should be called after an artifact is successfully committed to GitHub.
        The artifact is queued for async processing to avoid blocking the commit operation.

        Args:
            db: Database session
            feature: Feature object
            phase: Phase number (1-7)
            artifact_type: Type of artifact (markdown, plantuml, code, yaml)
            priority: Priority level for the embedding task (default 0)

        Returns:
            Task ID if successful, None if failed

        Raises:
            APIError: If enqueueing fails
        """
        try:
            # Get the latest artifact version for this phase
            artifact_version = (
                db.query(ArtifactVersion)
                .filter(
                    ArtifactVersion.feature_id == feature.feature_id,
                    ArtifactVersion.phase == phase,
                )
                .order_by(ArtifactVersion.version_number.desc())
                .first()
            )

            if not artifact_version:
                logger.warning(
                    "No artifact version found for embedding ingestion",
                    extra={
                        "feature_id": feature.feature_id,
                        "phase": phase,
                    },
                )
                return None

            # Generate artifact ID (feature_id:phase:version)
            artifact_id = f"{feature.feature_id}:phase-{phase}:v{artifact_version.version_number}"

            # Enqueue embedding task
            task_id = self.embedding_ingestion_service.enqueue_artifact_embedding(
                artifact_id=artifact_id,
                feature_id=feature.feature_id,
                phase=phase,
                version=artifact_version.version_number,
                artifact_type=artifact_type,
                priority=priority,
            )

            logger.info(
                "Embedding ingestion triggered",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "artifact_id": artifact_id,
                    "task_id": task_id,
                    "priority": priority,
                },
            )

            return task_id

        except Exception as e:
            logger.error(
                f"Failed to trigger embedding ingestion: {e}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                },
                exc_info=True,
            )
            return None

    def trigger_embedding_ingestion_for_artifact_version(
        self,
        artifact_version: ArtifactVersion,
        feature_id: str,
        priority: int = 0,
    ) -> Optional[str]:
        """
        Trigger async embedding ingestion for a specific artifact version

        Args:
            artifact_version: ArtifactVersion object
            feature_id: Feature ID
            priority: Priority level for the embedding task (default 0)

        Returns:
            Task ID if successful, None if failed
        """
        try:
            # Generate artifact ID
            artifact_id = f"{feature_id}:phase-{artifact_version.phase}:v{artifact_version.version_number}"

            # Enqueue embedding task
            task_id = self.embedding_ingestion_service.enqueue_artifact_embedding(
                artifact_id=artifact_id,
                feature_id=feature_id,
                phase=artifact_version.phase,
                version=artifact_version.version_number,
                artifact_type=artifact_version.artifact_type,
                priority=priority,
            )

            logger.info(
                "Embedding ingestion triggered for artifact version",
                extra={
                    "feature_id": feature_id,
                    "phase": artifact_version.phase,
                    "version": artifact_version.version_number,
                    "artifact_id": artifact_id,
                    "task_id": task_id,
                },
            )

            return task_id

        except Exception as e:
            logger.error(
                f"Failed to trigger embedding ingestion: {e}",
                extra={
                    "feature_id": feature_id,
                    "phase": artifact_version.phase,
                },
                exc_info=True,
            )
            return None

    def get_embedding_queue_status(self) -> Dict[str, Any]:
        """
        Get current status of the embedding queue

        Returns:
            Dictionary with queue statistics
        """
        try:
            return self.embedding_ingestion_service.get_queue_status()
        except Exception as e:
            logger.error(f"Failed to get embedding queue status: {e}", exc_info=True)
            return {}


# Global integration service instance
_integration_service: Optional[ArtifactCommitEmbeddingIntegration] = None


def get_artifact_commit_embedding_integration() -> ArtifactCommitEmbeddingIntegration:
    """
    Get or create the global artifact commit embedding integration service instance

    Returns:
        ArtifactCommitEmbeddingIntegration instance
    """
    global _integration_service
    if _integration_service is None:
        _integration_service = ArtifactCommitEmbeddingIntegration()
    return _integration_service


def reset_artifact_commit_embedding_integration() -> None:
    """Reset the global integration service instance (for testing)"""
    global _integration_service
    _integration_service = None
