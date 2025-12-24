"""Persistence service for user story generation.

Single Responsibility: Coordinate persistence operations using repository layer.
"""

from typing import Dict, Tuple
from uuid import UUID

from sqlalchemy.orm import Session

from core.models import QualityScore, UserStoryFeedback
from log_config import get_logger
from repositories.user_story_repository import UserStoryRepository

logger = get_logger(__name__)


class PersistenceService:
    """Service for persisting user story generation results.
    
    Single Responsibility: Coordinate persistence operations using repository layer.
    """

    def __init__(self, db: Session):
        """Initialize persistence service.

        Args:
            db: Database session
        """
        self.db = db
        self.repository = UserStoryRepository(db)

    def store_generation_result(
        self,
        requirement_text: str,
        user_story: str,
        quality_scores: Dict,
        user_id: str,
        domain: str,
        complexity: str,
        requirement_type: str,
        model_version: str,
    ) -> Tuple[UserStoryFeedback, QualityScore]:
        """Store generation result in database.

        Args:
            requirement_text: Original requirement text
            user_story: Generated user story
            quality_scores: Quality scoring results
            user_id: User ID
            domain: Requirement domain
            complexity: Requirement complexity
            requirement_type: Requirement type
            model_version: LLM model version used

        Returns:
            Tuple of (UserStoryFeedback, QualityScore) records

        Raises:
            Exception: If database operation fails
        """
        logger.info(
            "Starting to store generation result",
            extra={"context": {"user_id": str(user_id)}},
        )

        try:
            # Call repository to create records and flush
            feedback, quality_score = self.repository.save_generation_result(
                requirement_text=requirement_text,
                user_story=user_story,
                quality_scores=quality_scores,
                user_id=user_id,
                domain=domain,
                complexity=complexity,
                requirement_type=requirement_type,
                model_version=model_version,
            )

            # Commit transaction at service layer
            self.db.commit()

            logger.info(
                "Generation result stored successfully",
                extra={
                    "context": {
                        "feedback_id": str(feedback.id),
                        "quality_score_id": str(quality_score.id),
                        "user_id": str(user_id),
                    }
                },
            )

            return feedback, quality_score

        except Exception as e:
            # Rollback on error
            self.db.rollback()
            logger.error(
                "Failed to store generation result",
                extra={
                    "context": {
                        "error": str(e),
                        "user_id": str(user_id),
                        "operation": "store_generation_result",
                    }
                },
            )
            raise
