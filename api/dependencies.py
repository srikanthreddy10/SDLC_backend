"""FastAPI dependency injection functions.

Single Responsibility: Provide FastAPI dependencies for services.
"""

from typing import Generator

from fastapi import Depends
from sqlalchemy.orm import Session

from core.database import get_db
from core.dependencies import get_service_container
from log_config import get_logger
from repositories.user_story_repository import UserStoryRepository
from services.user_stories.input_validator_service import InputValidatorService
from services.user_stories.metadata_service import MetadataService
from services.user_stories.persistence_service import PersistenceService
from services.user_stories.quality_scoring_service import QualityScoringService
from services.user_stories.user_story_generation_service import UserStoryGenerationService

logger = get_logger(__name__)


# Singleton service dependencies

def get_llm_service():
    """Get LLM service dependency.

    Returns:
        LLMChainService instance
    """
    container = get_service_container()
    return container.llm_service


def get_quality_service():
    """Get quality scoring service dependency.

    Returns:
        QualityScoringService instance
    """
    container = get_service_container()
    return container.quality_service


def get_validator_service():
    """Get input validator service dependency.

    Returns:
        InputValidatorService instance
    """
    container = get_service_container()
    return container.validator_service


def get_metadata_service():
    """Get metadata service dependency.

    Returns:
        MetadataService instance
    """
    container = get_service_container()
    return container.metadata_service


# Repository dependencies

def get_user_story_repository(db: Session = Depends(get_db)) -> UserStoryRepository:
    """Get user story repository dependency.

    Args:
        db: Database session

    Returns:
        UserStoryRepository instance
    """
    container = get_service_container()
    return container.create_user_story_repository(db)


# Service dependencies

def get_persistence_service(
    db: Session = Depends(get_db),
) -> PersistenceService:
    """Get persistence service dependency.

    Args:
        db: Database session

    Returns:
        PersistenceService instance
    """
    container = get_service_container()
    return container.create_persistence_service(db)


def get_user_story_generation_service(
    db: Session = Depends(get_db),
    llm_service=Depends(get_llm_service),
    quality_service=Depends(get_quality_service),
    validator_service=Depends(get_validator_service),
    metadata_service=Depends(get_metadata_service),
) -> UserStoryGenerationService:
    """Get user story generation service dependency.

    Args:
        db: Database session
        llm_service: LLM service
        quality_service: Quality scoring service
        validator_service: Input validator service
        metadata_service: Metadata service

    Returns:
        UserStoryGenerationService instance
    """
    container = get_service_container()
    return container.create_user_story_generation_service(
        db=db,
        llm_service=llm_service,
        quality_service=quality_service,
        validator_service=validator_service,
        metadata_service=metadata_service,
    )
