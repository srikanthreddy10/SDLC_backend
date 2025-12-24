"""User story repository for data access operations.

Single Responsibility: Provide data access operations for user story entities.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import and_, desc, func, or_
from sqlalchemy.orm import Session

from core.models import QualityScore, UserStoryFeedback
from log_config import get_logger
from repositories.base_repository import BaseRepository

logger = get_logger(__name__)


class UserStoryRepository:
    """Repository for user story data access operations.
    
    Single Responsibility: Provide data access for user story and quality score entities.
    """

    def __init__(self, db: Session):
        """Initialize user story repository.

        Args:
            db: Database session
        """
        self.db = db
        self.feedback_repo = BaseRepository(db, UserStoryFeedback)
        self.quality_score_repo = BaseRepository(db, QualityScore)

    def create_feedback(
        self,
        requirement_text: str,
        user_story: str,
        user_id: str,
        domain: str,
        complexity: str,
        requirement_type: str,
        model_version: str,
    ) -> UserStoryFeedback:
        """Create user story feedback record.

        Args:
            requirement_text: Original requirement text
            user_story: Generated user story
            user_id: User ID
            domain: Requirement domain
            complexity: Requirement complexity
            requirement_type: Requirement type
            model_version: LLM model version used

        Returns:
            Created UserStoryFeedback record

        Raises:
            Exception: If creation fails
        """
        logger.info(
            "Creating user story feedback record",
            extra={"context": {"user_id": str(user_id), "domain": domain}},
        )

        feedback = self.feedback_repo.create(
            requirement_text=requirement_text,
            generated_user_story=user_story,
            clarity_score="0",  # Will be filled by user feedback
            completeness_score="0",
            accuracy_score="0",
            actionability_score="0",
            scope_score="0",
            user_id=user_id,
            model_version=model_version,
            prompt_version="user-story-prompt-v1",
            requirement_domain=domain,
            requirement_complexity=complexity,
            requirement_type=requirement_type,
        )

        logger.debug(
            "User story feedback record created",
            extra={"context": {"feedback_id": str(feedback.id)}},
        )

        return feedback

    def create_quality_score(
        self,
        user_story_id: str,
        quality_scores: Dict,
    ) -> QualityScore:
        """Create quality score record.

        Args:
            user_story_id: User story ID
            quality_scores: Quality scoring results

        Returns:
            Created QualityScore record

        Raises:
            Exception: If creation fails
        """
        logger.info(
            "Creating quality score record",
            extra={
                "context": {
                    "user_story_id": str(user_story_id),
                    "overall_score": quality_scores["overall_quality_score"],
                }
            },
        )

        quality_score = self.quality_score_repo.create(
            user_story_id=user_story_id,
            ears_compliance_score=str(quality_scores["ears_compliance_score"]),
            semantic_coherence_score=str(quality_scores["semantic_coherence_score"]),
            specificity_score=str(quality_scores["specificity_score"]),
            completeness_score=str(quality_scores["completeness_score"]),
            overall_quality_score=str(quality_scores["overall_quality_score"]),
            confidence_score=str(quality_scores["confidence_score"]),
        )

        logger.debug(
            "Quality score record created",
            extra={"context": {"quality_score_id": str(quality_score.id)}},
        )

        return quality_score

    def save_generation_result(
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
        """Save complete generation result (feedback + quality scores).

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
            Exception: If save fails
        """
        logger.info(
            "Starting to save generation result",
            extra={"context": {"user_id": str(user_id)}},
        )

        # Create feedback record
        feedback = self.create_feedback(
            requirement_text=requirement_text,
            user_story=user_story,
            user_id=user_id,
            domain=domain,
            complexity=complexity,
            requirement_type=requirement_type,
            model_version=model_version,
        )

        # Create quality score record
        quality_score = self.create_quality_score(
            user_story_id=feedback.id,
            quality_scores=quality_scores,
        )

        # Flush to get IDs without committing
        self.feedback_repo.flush()

        logger.debug(
            "Generation result flushed (IDs obtained)",
            extra={
                "context": {
                    "feedback_id": str(feedback.id),
                    "quality_score_id": str(quality_score.id),
                    "user_id": str(user_id),
                }
            },
        )

        return feedback, quality_score

    def get_feedback_by_id(self, feedback_id: UUID) -> Optional[UserStoryFeedback]:
        """Get feedback record by ID.

        Args:
            feedback_id: Feedback ID

        Returns:
            UserStoryFeedback record or None if not found
        """
        return self.feedback_repo.get_by_id(feedback_id)

    def get_quality_score_by_id(self, quality_score_id: UUID) -> Optional[QualityScore]:
        """Get quality score record by ID.

        Args:
            quality_score_id: Quality score ID

        Returns:
            QualityScore record or None if not found
        """
        return self.quality_score_repo.get_by_id(quality_score_id)

    def get_feedback_by_user_id(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> List[UserStoryFeedback]:
        """Get feedback records by user ID with pagination.

        Args:
            user_id: User ID
            skip: Number of records to skip
            limit: Maximum number of records to return

        Returns:
            List of UserStoryFeedback records
        """
        try:
            logger.info(
                "Retrieving feedback records by user ID",
                extra={"context": {"user_id": str(user_id), "skip": skip, "limit": limit}},
            )

            feedbacks = (
                self.db.query(UserStoryFeedback)
                .filter(UserStoryFeedback.user_id == user_id)
                .offset(skip)
                .limit(limit)
                .all()
            )

            logger.debug(
                f"Retrieved {len(feedbacks)} feedback records",
                extra={"context": {"user_id": str(user_id)}},
            )

            return feedbacks
        except Exception as e:
            logger.error(
                "Failed to retrieve feedback records",
                extra={"context": {"error": str(e), "user_id": str(user_id)}},
            )
            raise

    def get_feedback_by_domain(
        self,
        domain: str,
        skip: int = 0,
        limit: int = 20,
    ) -> List[UserStoryFeedback]:
        """Get feedback records by domain with pagination.

        Args:
            domain: Requirement domain
            skip: Number of records to skip
            limit: Maximum number of records to return

        Returns:
            List of UserStoryFeedback records
        """
        try:
            logger.info(
                "Retrieving feedback records by domain",
                extra={"context": {"domain": domain, "skip": skip, "limit": limit}},
            )

            feedbacks = (
                self.db.query(UserStoryFeedback)
                .filter(UserStoryFeedback.requirement_domain == domain)
                .offset(skip)
                .limit(limit)
                .all()
            )

            logger.debug(
                f"Retrieved {len(feedbacks)} feedback records",
                extra={"context": {"domain": domain}},
            )

            return feedbacks
        except Exception as e:
            logger.error(
                "Failed to retrieve feedback records",
                extra={"context": {"error": str(e), "domain": domain}},
            )
            raise

    def get_quality_scores_by_user_id(
        self,
        user_id: UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> List[QualityScore]:
        """Get quality score records by user ID with pagination.

        Args:
            user_id: User ID
            skip: Number of records to skip
            limit: Maximum number of records to return

        Returns:
            List of QualityScore records
        """
        try:
            logger.info(
                "Retrieving quality scores by user ID",
                extra={"context": {"user_id": str(user_id), "skip": skip, "limit": limit}},
            )

            quality_scores = (
                self.db.query(QualityScore)
                .join(UserStoryFeedback)
                .filter(UserStoryFeedback.user_id == user_id)
                .offset(skip)
                .limit(limit)
                .all()
            )

            logger.debug(
                f"Retrieved {len(quality_scores)} quality score records",
                extra={"context": {"user_id": str(user_id)}},
            )

            return quality_scores
        except Exception as e:
            logger.error(
                "Failed to retrieve quality score records",
                extra={"context": {"error": str(e), "user_id": str(user_id)}},
            )
            raise

    def get_user_stories_with_filters(
        self,
        user_id: Optional[UUID] = None,
        domain: Optional[str] = None,
        complexity: Optional[str] = None,
        requirement_type: Optional[str] = None,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        sort_by: str = "created_at",
        sort_order: str = "desc",
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[Tuple[UserStoryFeedback, QualityScore]], int]:
        """Get user stories with filters, pagination, and sorting.

        Args:
            user_id: Filter by user ID (optional)
            domain: Filter by domain (optional)
            complexity: Filter by complexity (optional)
            requirement_type: Filter by requirement type (optional)
            date_from: Filter by start date (optional)
            date_to: Filter by end date (optional)
            sort_by: Sort field (created_at or quality_score)
            sort_order: Sort order (asc or desc)
            skip: Number of records to skip
            limit: Maximum number of records to return

        Returns:
            Tuple of (list of (UserStoryFeedback, QualityScore) tuples, total count)
        """
        try:
            logger.info(
                "Retrieving user stories with filters",
                extra={
                    "context": {
                        "user_id": str(user_id) if user_id else None,
                        "domain": domain,
                        "complexity": complexity,
                        "skip": skip,
                        "limit": limit,
                    }
                },
            )

            # Build base query with join
            query = self.db.query(UserStoryFeedback, QualityScore).join(
                QualityScore, UserStoryFeedback.id == QualityScore.user_story_id
            )

            # Apply filters
            filters = []
            if user_id:
                filters.append(UserStoryFeedback.user_id == user_id)
            if domain:
                filters.append(UserStoryFeedback.requirement_domain == domain)
            if complexity:
                filters.append(UserStoryFeedback.requirement_complexity == complexity)
            if requirement_type:
                filters.append(UserStoryFeedback.requirement_type == requirement_type)
            if date_from:
                filters.append(UserStoryFeedback.created_at >= date_from)
            if date_to:
                filters.append(UserStoryFeedback.created_at <= date_to)

            if filters:
                query = query.filter(and_(*filters))

            # Get total count before pagination
            total = query.count()

            # Apply sorting
            if sort_by == "quality_score":
                sort_column = QualityScore.overall_quality_score
            else:
                sort_column = UserStoryFeedback.created_at

            if sort_order == "asc":
                query = query.order_by(sort_column.asc())
            else:
                query = query.order_by(sort_column.desc())

            # Apply pagination
            results = query.offset(skip).limit(limit).all()

            logger.debug(
                f"Retrieved {len(results)} user stories (total: {total})",
                extra={"context": {"total": total}},
            )

            return results, total

        except Exception as e:
            logger.error(
                "Failed to retrieve user stories with filters",
                extra={"context": {"error": str(e)}},
            )
            raise

    def get_recent_user_stories(
        self,
        user_id: UUID,
        limit: int = 5,
    ) -> List[Tuple[UserStoryFeedback, QualityScore]]:
        """Get recent user stories for a user.

        Args:
            user_id: User ID (can be UUID or String)
            limit: Maximum number of records to return (max 20)

        Returns:
            List of (UserStoryFeedback, QualityScore) tuples
        """
        try:
            logger.info(
                "Retrieving recent user stories",
                extra={"context": {"user_id": str(user_id), "limit": limit}},
            )

            # Limit to max 20
            limit = min(limit, 20)

            # Convert UUID to string for comparison (UserStoryFeedback.user_id is String type)
            user_id_str = str(user_id) if isinstance(user_id, UUID) else user_id

            results = (
                self.db.query(UserStoryFeedback, QualityScore)
                .join(QualityScore, UserStoryFeedback.id == QualityScore.user_story_id)
                .filter(UserStoryFeedback.user_id == user_id_str)
                .order_by(desc(UserStoryFeedback.created_at))
                .limit(limit)
                .all()
            )

            logger.debug(
                f"Retrieved {len(results)} recent user stories",
                extra={"context": {"user_id": str(user_id)}},
            )

            return results

        except Exception as e:
            logger.error(
                "Failed to retrieve recent user stories",
                extra={"context": {"error": str(e), "user_id": str(user_id)}},
            )
            raise

    def get_user_story_stats(
        self,
        user_id: UUID,
    ) -> Dict:
        """Get user story statistics for a user.

        Args:
            user_id: User ID (can be UUID or String)

        Returns:
            Dictionary with statistics
        """
        try:
            logger.info(
                "Retrieving user story statistics",
                extra={"context": {"user_id": str(user_id)}},
            )

            # Convert UUID to string for comparison (UserStoryFeedback.user_id is String type)
            user_id_str = str(user_id) if isinstance(user_id, UUID) else user_id

            # Total stories
            total_stories = (
                self.db.query(func.count(UserStoryFeedback.id))
                .filter(UserStoryFeedback.user_id == user_id_str)
                .scalar()
            )

            # Average quality score
            # Note: QualityScore.overall_quality_score is stored as String, need to cast to numeric
            try:
                from sqlalchemy import Float
                avg_quality_score = (
                    self.db.query(func.avg(func.cast(QualityScore.overall_quality_score, Float)))
                    .join(UserStoryFeedback, QualityScore.user_story_id == UserStoryFeedback.id)
                    .filter(UserStoryFeedback.user_id == user_id_str)
                    .scalar()
                )
            except Exception as cast_error:
                logger.warning(
                    "Failed to calculate average quality score with cast, trying without",
                    extra={"context": {"error": str(cast_error)}},
                )
                # Fallback: get all scores and calculate average in Python
                scores = (
                    self.db.query(QualityScore.overall_quality_score)
                    .join(UserStoryFeedback, QualityScore.user_story_id == UserStoryFeedback.id)
                    .filter(UserStoryFeedback.user_id == user_id_str)
                    .all()
                )
                if scores:
                    valid_scores = [float(s[0]) for s in scores if s[0] and s[0] != '0']
                    avg_quality_score = sum(valid_scores) / len(valid_scores) if valid_scores else 0.0
                else:
                    avg_quality_score = 0.0

            # Stories this week (last 7 days)
            week_ago = datetime.utcnow() - timedelta(days=7)
            stories_this_week = (
                self.db.query(func.count(UserStoryFeedback.id))
                .filter(
                    and_(
                        UserStoryFeedback.user_id == user_id_str,
                        UserStoryFeedback.created_at >= week_ago,
                    )
                )
                .scalar()
            )

            # Feedback provided (count of stories with non-zero feedback scores)
            feedback_provided = (
                self.db.query(func.count(UserStoryFeedback.id))
                .filter(
                    and_(
                        UserStoryFeedback.user_id == user_id_str,
                        or_(
                            UserStoryFeedback.clarity_score != "0",
                            UserStoryFeedback.completeness_score != "0",
                            UserStoryFeedback.accuracy_score != "0",
                            UserStoryFeedback.actionability_score != "0",
                            UserStoryFeedback.scope_score != "0",
                        ),
                    )
                )
                .scalar()
            )

            stats = {
                "total_stories": total_stories or 0,
                "avg_quality_score": float(avg_quality_score) if avg_quality_score else 0.0,
                "stories_this_week": stories_this_week or 0,
                "feedback_provided": feedback_provided or 0,
            }

            logger.debug(
                "Retrieved user story statistics",
                extra={"context": {"user_id": str(user_id), "stats": stats}},
            )

            return stats

        except Exception as e:
            import traceback
            logger.error(
                "Failed to retrieve user story statistics",
                extra={
                    "context": {
                        "error": str(e),
                        "error_type": type(e).__name__,
                        "traceback": traceback.format_exc(),
                        "user_id": str(user_id),
                        "user_id_str": user_id_str if 'user_id_str' in locals() else None,
                    }
                },
            )
            raise

    def get_user_story_with_quality_score(
        self,
        story_id: str,
    ) -> Optional[Tuple[UserStoryFeedback, QualityScore]]:
        """Get user story with quality score by ID.

        Args:
            story_id: User story ID (string format)

        Returns:
            Tuple of (UserStoryFeedback, QualityScore) or None if not found
        """
        try:
            logger.info(
                "Retrieving user story with quality score",
                extra={"context": {"story_id": str(story_id), "story_id_type": type(story_id).__name__}},
            )

            # Ensure story_id is a string (UserStoryFeedback.id is String type)
            story_id_str = str(story_id) if story_id else None
            
            if not story_id_str:
                logger.warning(
                    "Empty story ID provided",
                    extra={"context": {"story_id": story_id}},
                )
                return None

            logger.debug(
                "Querying for feedback record",
                extra={"context": {"story_id_str": story_id_str, "story_id_str_type": type(story_id_str).__name__}},
            )

            # First, try to get the feedback record
            feedback = self.db.query(UserStoryFeedback).filter(
                UserStoryFeedback.id == story_id_str
            ).first()
            
            if not feedback:
                logger.debug(
                    "User story feedback not found",
                    extra={"context": {"story_id": str(story_id), "story_id_str": story_id_str}},
                )
                return None
            
            logger.debug(
                "Feedback found, querying for quality score",
                extra={"context": {"feedback_id": str(feedback.id)}},
            )

            # Then get the quality score
            quality_score = self.db.query(QualityScore).filter(
                QualityScore.user_story_id == story_id_str
            ).first()
            
            if not quality_score:
                logger.warning(
                    "Quality score not found for user story",
                    extra={"context": {"story_id": str(story_id), "feedback_id": str(feedback.id)}},
                )
                return None

            logger.debug(
                "Retrieved user story with quality score",
                extra={"context": {"story_id": str(story_id), "quality_score_id": str(quality_score.id)}},
            )

            return (feedback, quality_score)

        except Exception as e:
            import traceback
            logger.error(
                "Failed to retrieve user story with quality score",
                extra={
                    "context": {
                        "error": str(e),
                        "error_type": type(e).__name__,
                        "traceback": traceback.format_exc(),
                        "story_id": str(story_id),
                    }
                },
            )
            raise

    def get_feedback_count(
        self,
        user_id: UUID,
    ) -> int:
        """Get count of feedback submissions for a user.

        Args:
            user_id: User ID (can be UUID or String)

        Returns:
            Count of feedback submissions (stories with non-zero feedback scores)
        """
        try:
            logger.info(
                "Retrieving feedback count",
                extra={"context": {"user_id": str(user_id)}},
            )

            # Convert UUID to string for comparison (UserStoryFeedback.user_id is String type)
            user_id_str = str(user_id) if isinstance(user_id, UUID) else user_id

            # Count stories with non-zero feedback scores
            feedback_count = (
                self.db.query(func.count(UserStoryFeedback.id))
                .filter(
                    and_(
                        UserStoryFeedback.user_id == user_id_str,
                        or_(
                            UserStoryFeedback.clarity_score != "0",
                            UserStoryFeedback.completeness_score != "0",
                            UserStoryFeedback.accuracy_score != "0",
                            UserStoryFeedback.actionability_score != "0",
                            UserStoryFeedback.scope_score != "0",
                        ),
                    )
                )
                .scalar()
            )

            logger.debug(
                "Retrieved feedback count",
                extra={"context": {"user_id": str(user_id), "count": feedback_count}},
            )

            return feedback_count or 0

        except Exception as e:
            logger.error(
                "Failed to retrieve feedback count",
                extra={"context": {"error": str(e), "user_id": str(user_id)}},
            )
            raise

    def delete_user_story(
        self,
        story_id: UUID,
    ) -> bool:
        """Delete user story and associated quality score.

        Deletes the quality score record first, then the user story feedback record.

        Args:
            story_id: User story ID (can be UUID or String)

        Returns:
            True if deletion was successful, False if story not found

        Raises:
            Exception: If deletion fails due to database error
        """
        try:
            logger.info(
                "Deleting user story",
                extra={"context": {"story_id": str(story_id)}},
            )

            # Convert UUID to string for comparison (UserStoryFeedback.id is String type)
            story_id_str = str(story_id) if isinstance(story_id, UUID) else story_id

            # Get the user story feedback record
            feedback = (
                self.db.query(UserStoryFeedback)
                .filter(UserStoryFeedback.id == story_id_str)
                .first()
            )

            if not feedback:
                logger.warning(
                    "User story not found for deletion",
                    extra={"context": {"story_id": str(story_id)}},
                )
                return False

            # Delete associated quality score first (foreign key constraint)
            quality_score = (
                self.db.query(QualityScore)
                .filter(QualityScore.user_story_id == story_id_str)
                .first()
            )

            if quality_score:
                self.db.delete(quality_score)
                logger.debug(
                    "Quality score deleted",
                    extra={"context": {"story_id": str(story_id)}},
                )

            # Delete the user story feedback record
            self.db.delete(feedback)
            self.db.commit()

            logger.info(
                "User story deleted successfully",
                extra={"context": {"story_id": str(story_id)}},
            )

            return True

        except Exception as e:
            self.db.rollback()
            logger.error(
                "Failed to delete user story",
                extra={"context": {"error": str(e), "story_id": str(story_id)}},
            )
            raise
