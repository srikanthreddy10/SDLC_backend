"""Dependency injection container for application services.

Single Responsibility: Manage service instantiation and dependency injection.
"""

from typing import Optional

from sqlalchemy.orm import Session

from log_config import get_logger
from repositories.user_story_repository import UserStoryRepository
from services.llm.llm_chain_service import LLMChainService
from services.user_stories.input_validator_service import InputValidatorService
from services.user_stories.metadata_service import MetadataService
from services.user_stories.persistence_service import PersistenceService
from services.user_stories.quality_scoring_service import QualityScoringService
from services.user_stories.user_story_generation_service import UserStoryGenerationService

logger = get_logger(__name__)


class ServiceContainer:
    """Dependency injection container for application services.
    
    Single Responsibility: Manage service instantiation and provide dependencies.
    
    This container implements the singleton pattern for services that don't require
    per-request state, and factory pattern for services that do.
    """

    def __init__(self):
        """Initialize service container."""
        self._llm_service: Optional[LLMChainService] = None
        self._quality_service: Optional[QualityScoringService] = None
        self._validator_service: Optional[InputValidatorService] = None
        self._metadata_service: Optional[MetadataService] = None

        logger.debug("ServiceContainer initialized")

    # Singleton services (stateless, reusable across requests)

    @property
    def llm_service(self) -> LLMChainService:
        """Get or create LLM service (singleton).

        Returns:
            LLMChainService instance
        """
        if self._llm_service is None:
            logger.debug("Creating LLMChainService singleton")
            self._llm_service = LLMChainService()

        return self._llm_service

    @property
    def quality_service(self) -> QualityScoringService:
        """Get or create quality scoring service (singleton).

        Returns:
            QualityScoringService instance
        """
        if self._quality_service is None:
            logger.debug("Creating QualityScoringService singleton")
            self._quality_service = QualityScoringService()

        return self._quality_service

    @property
    def validator_service(self) -> InputValidatorService:
        """Get or create input validator service (singleton).

        Returns:
            InputValidatorService instance
        """
        if self._validator_service is None:
            logger.debug("Creating InputValidatorService singleton")
            self._validator_service = InputValidatorService()

        return self._validator_service

    @property
    def metadata_service(self) -> MetadataService:
        """Get or create metadata service (singleton).

        Returns:
            MetadataService instance
        """
        if self._metadata_service is None:
            logger.debug("Creating MetadataService singleton")
            self._metadata_service = MetadataService()

        return self._metadata_service

    # Factory services (stateful, created per request)

    def create_user_story_repository(self, db: Session) -> UserStoryRepository:
        """Create user story repository (factory).

        Args:
            db: Database session

        Returns:
            UserStoryRepository instance
        """
        logger.debug("Creating UserStoryRepository instance")
        return UserStoryRepository(db)

    def create_persistence_service(self, db: Session) -> PersistenceService:
        """Create persistence service (factory).

        Args:
            db: Database session

        Returns:
            PersistenceService instance
        """
        logger.debug("Creating PersistenceService instance")
        return PersistenceService(db)

    def create_user_story_generation_service(
        self,
        db: Optional[Session] = None,
        llm_service: Optional[LLMChainService] = None,
        quality_service: Optional[QualityScoringService] = None,
        validator_service: Optional[InputValidatorService] = None,
        metadata_service: Optional[MetadataService] = None,
    ) -> UserStoryGenerationService:
        """Create user story generation service (factory).

        Args:
            db: Optional database session
            llm_service: Optional LLM service (uses singleton if not provided)
            quality_service: Optional quality service (uses singleton if not provided)
            validator_service: Optional validator service (uses singleton if not provided)
            metadata_service: Optional metadata service (uses singleton if not provided)

        Returns:
            UserStoryGenerationService instance
        """
        logger.debug("Creating UserStoryGenerationService instance")

        return UserStoryGenerationService(
            llm_service=llm_service or self.llm_service,
            quality_service=quality_service or self.quality_service,
            validator_service=validator_service or self.validator_service,
            metadata_service=metadata_service or self.metadata_service,
        )

    def reset(self) -> None:
        """Reset all singleton services.

        Useful for testing or when you need to reinitialize services.
        """
        logger.debug("Resetting ServiceContainer")
        self._llm_service = None
        self._quality_service = None
        self._validator_service = None
        self._metadata_service = None


# Global container instance
_container: Optional[ServiceContainer] = None


def get_service_container() -> ServiceContainer:
    """Get or create global service container.

    Returns:
        ServiceContainer instance
    """
    global _container
    if _container is None:
        logger.debug("Creating global ServiceContainer instance")
        _container = ServiceContainer()

    return _container


def reset_service_container() -> None:
    """Reset global service container.

    Useful for testing.
    """
    global _container
    if _container is not None:
        _container.reset()
        logger.debug("Global ServiceContainer reset")
