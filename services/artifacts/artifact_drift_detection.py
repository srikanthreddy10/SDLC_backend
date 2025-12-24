"""
Artifact Drift Detection Service.

This module provides:
- Drift detection logic comparing new artifact similarity to historical patterns
- Drift alert logging to PostgreSQL
- Email notification for drift alerts
- Statistical analysis of artifact similarity patterns
"""

import logging
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime
import asyncio

from sqlalchemy.orm import Session
from core.models import StateEvent, ArtifactVersion, Feature
from services.semantic.similarity_search import get_semantic_similarity_search_service

logger = logging.getLogger(__name__)

# Drift detection thresholds
DEFAULT_DRIFT_THRESHOLD = 0.65  # Similarity score below this indicates drift
MIN_HISTORICAL_ARTIFACTS = 3  # Minimum artifacts needed for pattern analysis
DRIFT_ALERT_EVENT_TYPE = "drift_alert"


class ArtifactDriftDetectionService:
    """
    Service for detecting artifact drift and alerting the team.

    Provides:
    - Drift detection by comparing new artifact to historical patterns
    - Statistical analysis of similarity patterns
    - Drift alert logging and email notifications
    - Configurable drift thresholds
    """

    def __init__(self, drift_threshold: float = DEFAULT_DRIFT_THRESHOLD) -> None:
        """
        Initialize artifact drift detection service.

        Args:
            drift_threshold: Similarity score threshold for drift detection (0.0-1.0)
        """
        if not 0.0 <= drift_threshold <= 1.0:
            raise ValueError(f"drift_threshold must be between 0.0 and 1.0, got {drift_threshold}")

        self.drift_threshold = drift_threshold
        self.semantic_search_service = get_semantic_similarity_search_service()

    def detect_drift(
        self,
        feature_id: str,
        phase: int,
        artifact_content: str,
        db_session: Session,
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Detect if a new artifact exhibits drift from historical patterns.

        Args:
            feature_id: Feature ID
            phase: Phase number (1-7)
            artifact_content: New artifact content
            db_session: Database session

        Returns:
            Tuple of (is_drift_detected, drift_analysis_dict)
        """
        try:
            logger.info(
                "Starting artifact drift detection",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                    "artifact_length": len(artifact_content),
                },
            )

            # Get historical artifacts for this phase
            historical_artifacts = self._get_historical_artifacts(
                feature_id=feature_id,
                phase=phase,
                db_session=db_session,
            )

            if len(historical_artifacts) < MIN_HISTORICAL_ARTIFACTS:
                logger.info(
                    "Insufficient historical artifacts for drift detection",
                    extra={
                        "feature_id": feature_id,
                        "phase": phase,
                        "historical_count": len(historical_artifacts),
                        "min_required": MIN_HISTORICAL_ARTIFACTS,
                    },
                )
                return False, {
                    "is_drift": False,
                    "reason": "insufficient_historical_data",
                    "historical_count": len(historical_artifacts),
                }

            # Perform semantic similarity search against historical artifacts
            similar_artifacts = self.semantic_search_service.similarity_search(
                query=artifact_content,
                k=len(historical_artifacts),
                phase_filter=str(phase),
            )

            if not similar_artifacts:
                logger.warning(
                    "No similar artifacts found for drift detection",
                    extra={
                        "feature_id": feature_id,
                        "phase": phase,
                    },
                )
                return False, {
                    "is_drift": False,
                    "reason": "no_similar_artifacts_found",
                }

            # Calculate drift metrics
            drift_analysis = self._analyze_drift(
                new_artifact_content=artifact_content,
                similar_artifacts=similar_artifacts,
                historical_artifacts=historical_artifacts,
                phase=phase,
            )

            is_drift = drift_analysis["mean_similarity"] < self.drift_threshold

            logger.info(
                "Artifact drift detection completed",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                    "is_drift": is_drift,
                    "mean_similarity": drift_analysis["mean_similarity"],
                    "drift_threshold": self.drift_threshold,
                },
            )

            return is_drift, drift_analysis

        except Exception as e:
            logger.error(
                f"Artifact drift detection failed: {e}",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                },
                exc_info=True,
            )
            return False, {
                "is_drift": False,
                "reason": "detection_error",
                "error": str(e),
            }

    def _get_historical_artifacts(
        self,
        feature_id: str,
        phase: int,
        db_session: Session,
    ) -> List[ArtifactVersion]:
        """
        Get historical artifacts for a feature and phase.

        Args:
            feature_id: Feature ID
            phase: Phase number
            db_session: Database session

        Returns:
            List of historical artifact versions
        """
        try:
            artifacts = (
                db_session.query(ArtifactVersion)
                .filter(
                    ArtifactVersion.feature_id == feature_id,
                    ArtifactVersion.phase == phase,
                )
                .order_by(ArtifactVersion.created_at.desc())
                .all()
            )

            logger.info(
                "Retrieved historical artifacts",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                    "artifact_count": len(artifacts),
                },
            )

            return artifacts

        except Exception as e:
            logger.error(
                f"Failed to retrieve historical artifacts: {e}",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                },
                exc_info=True,
            )
            return []

    def _analyze_drift(
        self,
        new_artifact_content: str,
        similar_artifacts: List[Dict[str, Any]],
        historical_artifacts: List[ArtifactVersion],
        phase: int,
    ) -> Dict[str, Any]:
        """
        Analyze drift metrics for a new artifact.

        Args:
            new_artifact_content: New artifact content
            similar_artifacts: Similar artifacts from semantic search
            historical_artifacts: Historical artifacts from database
            phase: Phase number

        Returns:
            Dictionary with drift analysis metrics
        """
        try:
            if not similar_artifacts:
                return {
                    "is_drift": False,
                    "mean_similarity": 0.0,
                    "min_similarity": 0.0,
                    "max_similarity": 0.0,
                    "std_dev": 0.0,
                    "similar_count": 0,
                    "historical_count": len(historical_artifacts),
                }

            # Extract similarity scores
            similarity_scores = [
                artifact["similarity_score"] for artifact in similar_artifacts
            ]

            # Calculate statistics
            mean_similarity = sum(similarity_scores) / len(similarity_scores)
            min_similarity = min(similarity_scores)
            max_similarity = max(similarity_scores)

            # Calculate standard deviation
            variance = sum((s - mean_similarity) ** 2 for s in similarity_scores) / len(
                similarity_scores
            )
            std_dev = variance ** 0.5

            analysis = {
                "is_drift": mean_similarity < self.drift_threshold,
                "mean_similarity": mean_similarity,
                "min_similarity": min_similarity,
                "max_similarity": max_similarity,
                "std_dev": std_dev,
                "similar_count": len(similar_artifacts),
                "historical_count": len(historical_artifacts),
                "drift_threshold": self.drift_threshold,
                "phase": phase,
                "new_artifact_length": len(new_artifact_content),
                "timestamp": datetime.utcnow().isoformat(),
            }

            logger.info(
                "Drift analysis completed",
                extra=analysis,
            )

            return analysis

        except Exception as e:
            logger.error(
                f"Drift analysis failed: {e}",
                extra={
                    "phase": phase,
                    "similar_count": len(similar_artifacts),
                },
                exc_info=True,
            )
            return {
                "is_drift": False,
                "error": str(e),
            }

    def log_drift_alert(
        self,
        feature_id: str,
        phase: int,
        drift_analysis: Dict[str, Any],
        db_session: Session,
    ) -> bool:
        """
        Log a drift alert to the state machine.

        Args:
            feature_id: Feature ID
            phase: Phase number
            drift_analysis: Drift analysis results
            db_session: Database session

        Returns:
            True if alert was logged successfully, False otherwise
        """
        try:
            logger.info(
                "Logging drift alert to state machine",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                },
            )

            # Create state event for drift alert
            drift_event = StateEvent(
                feature_id=feature_id,
                phase=phase,
                event_type=DRIFT_ALERT_EVENT_TYPE,
                timestamp=datetime.utcnow(),
                payload={
                    "drift_analysis": drift_analysis,
                    "alert_type": "artifact_drift",
                    "severity": "warning",
                },
            )

            db_session.add(drift_event)
            db_session.commit()

            logger.info(
                "Drift alert logged successfully",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                    "event_id": drift_event.event_id,
                },
            )

            return True

        except Exception as e:
            logger.error(
                f"Failed to log drift alert: {e}",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                },
                exc_info=True,
            )
            db_session.rollback()
            return False

    def send_drift_alert_email(
        self,
        feature_id: str,
        phase: int,
        drift_analysis: Dict[str, Any],
        db_session: Session,
        recipient_email: Optional[str] = None,
    ) -> bool:
        """
        Send email notification for drift alert.

        Args:
            feature_id: Feature ID
            phase: Phase number
            drift_analysis: Drift analysis results
            db_session: Database session
            recipient_email: Optional recipient email (defaults to AI team)

        Returns:
            True if email was sent successfully, False otherwise
        """
        try:
            logger.info(
                "Sending drift alert email",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                    "recipient_email": recipient_email,
                },
            )

            # Get feature details
            feature = db_session.query(Feature).filter(Feature.feature_id == feature_id).first()
            if not feature:
                logger.error(
                    "Feature not found for drift alert email",
                    extra={"feature_id": feature_id},
                )
                return False

            # Prepare email variables
            phase_names = {
                1: "Requirements",
                2: "Architecture",
                3: "Implementation",
                4: "Test Generation",
                5: "CI/CD Pipelines",
                6: "Deployment",
                7: "Monitoring & Ops",
            }

            email_variables = {
                "feature_name": feature.name,
                "feature_id": feature_id,
                "phase_number": phase,
                "phase_name": phase_names.get(phase, f"Phase {phase}"),
                "similarity_score": f"{drift_analysis.get('mean_similarity', 0.0):.2%}",
                "drift_threshold": f"{self.drift_threshold:.2%}",
                "min_similarity": f"{drift_analysis.get('min_similarity', 0.0):.2%}",
                "max_similarity": f"{drift_analysis.get('max_similarity', 0.0):.2%}",
                "std_dev": f"{drift_analysis.get('std_dev', 0.0):.4f}",
                "similar_count": drift_analysis.get("similar_count", 0),
                "historical_count": drift_analysis.get("historical_count", 0),
                "reviewer_name": "AI Team",
                "feature_link": f"http://localhost:3000/features/{feature_id}",
            }

            # Import email service here to avoid circular imports
            from email_service import get_email_service

            email_service = get_email_service()
            if not email_service:
                logger.warning(
                    "Email service not available for drift alert",
                    extra={
                        "feature_id": feature_id,
                        "phase": phase,
                    },
                )
                return False

            # Queue email notification asynchronously
            try:
                task_id = asyncio.run(
                    email_service.send_notification(
                        to_address=recipient_email or "ai-team@example.com",
                        event_type="drift_alert",
                        variables=email_variables,
                    )
                )
                logger.info(
                    "Drift alert email queued successfully",
                    extra={
                        "feature_id": feature_id,
                        "phase": phase,
                        "task_id": task_id,
                    },
                )
                return True
            except Exception as e:
                logger.warning(
                    f"Failed to queue drift alert email: {e}",
                    extra={
                        "feature_id": feature_id,
                        "phase": phase,
                    },
                )
                return False

        except Exception as e:
            logger.error(
                f"Error sending drift alert email: {e}",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                },
                exc_info=True,
            )
            return False

    def get_drift_statistics(
        self,
        feature_id: str,
        phase: int,
        db_session: Session,
    ) -> Dict[str, Any]:
        """
        Get drift statistics for a feature and phase.

        Args:
            feature_id: Feature ID
            phase: Phase number
            db_session: Database session

        Returns:
            Dictionary with drift statistics
        """
        try:
            logger.info(
                "Computing drift statistics",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                },
            )

            # Get all drift alerts for this feature and phase
            drift_alerts = (
                db_session.query(StateEvent)
                .filter(
                    StateEvent.feature_id == feature_id,
                    StateEvent.phase == phase,
                    StateEvent.event_type == DRIFT_ALERT_EVENT_TYPE,
                )
                .order_by(StateEvent.timestamp.desc())
                .all()
            )

            if not drift_alerts:
                logger.info(
                    "No drift alerts found",
                    extra={
                        "feature_id": feature_id,
                        "phase": phase,
                    },
                )
                return {
                    "feature_id": feature_id,
                    "phase": phase,
                    "drift_alert_count": 0,
                    "last_drift_alert": None,
                }

            # Extract similarity scores from drift alerts
            similarity_scores = []
            for alert in drift_alerts:
                drift_analysis = alert.payload.get("drift_analysis", {})
                mean_similarity = drift_analysis.get("mean_similarity")
                if mean_similarity is not None:
                    similarity_scores.append(mean_similarity)

            if not similarity_scores:
                return {
                    "feature_id": feature_id,
                    "phase": phase,
                    "drift_alert_count": len(drift_alerts),
                    "last_drift_alert": drift_alerts[0].timestamp.isoformat(),
                }

            # Calculate statistics
            mean_score = sum(similarity_scores) / len(similarity_scores)
            variance = sum((s - mean_score) ** 2 for s in similarity_scores) / len(
                similarity_scores
            )
            std_dev = variance ** 0.5

            stats = {
                "feature_id": feature_id,
                "phase": phase,
                "drift_alert_count": len(drift_alerts),
                "last_drift_alert": drift_alerts[0].timestamp.isoformat(),
                "mean_similarity_across_alerts": mean_score,
                "min_similarity": min(similarity_scores),
                "max_similarity": max(similarity_scores),
                "std_dev": std_dev,
                "drift_threshold": self.drift_threshold,
            }

            logger.info(
                "Drift statistics computed",
                extra=stats,
            )

            return stats

        except Exception as e:
            logger.error(
                f"Failed to compute drift statistics: {e}",
                extra={
                    "feature_id": feature_id,
                    "phase": phase,
                },
                exc_info=True,
            )
            return {}


# Global artifact drift detection service instance
_drift_detection_service: Optional[ArtifactDriftDetectionService] = None


def get_artifact_drift_detection_service(
    drift_threshold: float = DEFAULT_DRIFT_THRESHOLD,
) -> ArtifactDriftDetectionService:
    """
    Get or create the global artifact drift detection service instance.

    Args:
        drift_threshold: Similarity score threshold for drift detection

    Returns:
        ArtifactDriftDetectionService instance
    """
    global _drift_detection_service
    if _drift_detection_service is None:
        _drift_detection_service = ArtifactDriftDetectionService(drift_threshold)
    return _drift_detection_service
