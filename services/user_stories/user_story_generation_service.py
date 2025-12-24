"""User story generation service.

Single Responsibility: Orchestrate user story generation workflow.
"""

import time
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from errors import GenerationError, ValidationError
from log_config import get_logger
from services.llm.llm_chain_service import LLMChainService
from services.llm.mlflow_tracking_service import MLFlowTrackingService
from services.user_stories.input_validator_service import InputValidatorService
from services.user_stories.metadata_service import MetadataService
from services.user_stories.persistence_service import PersistenceService
from services.user_stories.quality_scoring_service import QualityScoringService

logger = get_logger(__name__)


class UserStoryGenerationService:
    """Service for orchestrating user story generation workflow.
    
    Single Responsibility: Coordinate the generation process by delegating
    to specialized services (validation, LLM, quality scoring, persistence).
    """

    def __init__(
        self,
        llm_service: Optional[LLMChainService] = None,
        quality_service: Optional[QualityScoringService] = None,
        validator_service: Optional[InputValidatorService] = None,
        metadata_service: Optional[MetadataService] = None,
        mlflow_service: Optional[MLFlowTrackingService] = None,
    ) -> None:
        """Initialize user story generation service.

        Args:
            llm_service: LLM service for generation (optional, created if not provided)
            quality_service: Quality scoring service (optional, created if not provided)
            validator_service: Input validator service (optional, created if not provided)
            metadata_service: Metadata service (optional, created if not provided)
            mlflow_service: MLFlow tracking service (optional, created if not provided)
        """
        self.llm_service = llm_service or LLMChainService()
        self.quality_service = quality_service or QualityScoringService()
        self.validator_service = validator_service or InputValidatorService()
        self.metadata_service = metadata_service or MetadataService()
        self.mlflow_service = mlflow_service or MLFlowTrackingService()

    async def generate_user_story(
        self,
        requirement_text: str,
        domain: str,
        complexity: str,
        requirement_type: str,
        priority: str,
        user_id: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> dict:
        """Generate user story from requirement with quality scoring.

        Args:
            requirement_text: The requirement text (10-500 characters)
            domain: Requirement domain (auth, payment, reporting, etc.)
            complexity: Requirement complexity (simple, medium, complex)
            requirement_type: Requirement type (feature, bug, improvement)
            priority: Requirement priority (P0, P1, P2)
            user_id: Optional user ID for tracking
            db: Optional database session for storing results

        Returns:
            Dictionary containing:
                - user_story: Generated user story in EARS format
                - quality_scores: Quality scoring breakdown
                - confidence_score: Model's confidence in the generation
                - metadata: Generation metadata

        Raises:
            ValidationError: If input validation fails
            GenerationError: If generation fails after retries
        """
        from uuid import uuid4
        
        start_time = time.time()

        try:
            # Step 0: Generate requirement_id for traceability
            requirement_id = str(uuid4())

            logger.info(
                "Starting user story generation",
                extra={
                    "context": {
                        "requirement_id": requirement_id,
                        "domain": domain,
                        "complexity": complexity,
                        "requirement_type": requirement_type,
                        "priority": priority,
                        "user_id": str(user_id) if user_id else None,
                    }
                },
            )

            # Step 1: Validate input
            validated = self.validator_service.validate_all(
                requirement_text=requirement_text,
                domain=domain,
                complexity=complexity,
                requirement_type=requirement_type,
                priority=priority,
            )

            # Step 2: Generate user story using LLM
            generation_result = await self.llm_service.generate_user_story(
                requirement_text=validated["requirement_text"],
                domain=validated["domain"],
                complexity=validated["complexity"],
                requirement_type=validated["requirement_type"],
                priority=validated["priority"],
                retries=2,
            )

            user_story = generation_result["user_story"]

            logger.info(
                "User story generated successfully",
                extra={
                    "context": {
                        "requirement_id": requirement_id,
                        "generation_time": time.time() - start_time,
                        "model": generation_result["model"],
                        "provider": generation_result["provider"],
                    }
                },
            )

            # Step 3: Score the generated user story
            quality_scores = self.quality_service.score_user_story(user_story)

            logger.info(
                "Quality scoring completed",
                extra={
                    "context": {
                        "requirement_id": requirement_id,
                        "overall_score": quality_scores["overall_quality_score"],
                        "ears_score": quality_scores["ears_compliance_score"],
                    }
                },
            )

            # Step 4: Build metadata
            generation_metadata = self.metadata_service.build_generation_metadata(
                model_version=generation_result["model"],
                provider=generation_result["provider"],
                generation_start_time=start_time,
                domain=validated["domain"],
                complexity=validated["complexity"],
                requirement_type=validated["requirement_type"],
                priority=validated["priority"],
                prompt_version=generation_result.get("prompt_version"),
            )

            # Step 5: Add requirement_id to metadata
            generation_metadata["requirement_id"] = requirement_id

            # Step 6: Store in database if session provided (BEFORE building response to get ID)
            user_story_id = None
            if db and user_id:
                user_story_id = self._persist_generation_result(
                    db=db,
                    requirement_text=validated["requirement_text"],
                    user_story=user_story,
                    quality_scores=quality_scores,
                    user_id=user_id,
                    domain=validated["domain"],
                    complexity=validated["complexity"],
                    requirement_type=validated["requirement_type"],
                    model_version=generation_result["model"],
                )

            # Step 7: Add user_story_id to metadata
            if user_story_id:
                generation_metadata["user_story_id"] = user_story_id

            # Step 8: Build response
            response = self.metadata_service.build_response_metadata(
                user_story=user_story,
                quality_scores=quality_scores,
                generation_metadata=generation_metadata,
            )

            # Step 9: Track generation in MLFlow
            self._track_generation_in_mlflow(
                generation_result=generation_result,
                quality_scores=quality_scores,
                user_story=user_story,
                domain=validated["domain"],
                complexity=validated["complexity"],
                generation_time_ms=(time.time() - start_time) * 1000,
            )

            return response

        except (GenerationError, ValidationError):
            raise
        except Exception as e:
            logger.error(
                "Unexpected error during user story generation",
                extra={
                    "context": {
                        "error": str(e),
                        "requirement_text": requirement_text[:100],
                    }
                },
            )
            raise GenerationError(
                message="Failed to generate user story",
                details={"error": str(e)},
            )

    def _validate_input(
        self,
        requirement_text: str,
        domain: str,
        complexity: str,
        requirement_type: str,
        priority: str,
    ) -> dict:
        """Validate user story generation input.

        Args:
            requirement_text: The requirement text
            domain: Requirement domain
            complexity: Requirement complexity
            requirement_type: Requirement type
            priority: Requirement priority

        Returns:
            Dictionary with validated values

        Raises:
            ValidationError: If validation fails
        """
        return self.validator_service.validate_all(
            requirement_text=requirement_text,
            domain=domain,
            complexity=complexity,
            requirement_type=requirement_type,
            priority=priority,
        )

    def _persist_generation_result(
        self,
        db: Session,
        requirement_text: str,
        user_story: str,
        quality_scores: dict,
        user_id: str,
        domain: str,
        complexity: str,
        requirement_type: str,
        model_version: str,
    ) -> Optional[str]:
        """Persist generation result to database.

        Args:
            db: Database session
            requirement_text: Original requirement text
            user_story: Generated user story
            quality_scores: Quality scoring results
            user_id: User ID
            domain: Requirement domain
            complexity: Requirement complexity
            requirement_type: Requirement type
            model_version: LLM model version used

        Returns:
            User story ID if persistence successful, None otherwise
        """
        try:
            persistence_service = PersistenceService(db)
            feedback, quality_score = persistence_service.store_generation_result(
                requirement_text=requirement_text,
                user_story=user_story,
                quality_scores=quality_scores,
                user_id=user_id,
                domain=domain,
                complexity=complexity,
                requirement_type=requirement_type,
                model_version=model_version,
            )
            return str(feedback.id)
        except Exception as e:
            logger.error(
                "Failed to persist generation result",
                extra={"context": {"error": str(e), "user_id": str(user_id)}},
            )
            # Don't raise - generation was successful, just persistence failed
            return None

    def _track_generation_in_mlflow(
        self,
        generation_result: dict,
        quality_scores: dict,
        user_story: str,
        domain: str,
        complexity: str,
        generation_time_ms: float,
    ) -> None:
        """Track generation in MLFlow.

        Args:
            generation_result: Result from LLM generation
            quality_scores: Quality scoring results
            user_story: Generated user story
            domain: Requirement domain (may be enum or string)
            complexity: Requirement complexity (may be enum or string)
            generation_time_ms: Generation time in milliseconds
        """
        try:
            # Extract prompt version from generation result or use default
            prompt_version = generation_result.get("prompt_version", "v1.0")
            
            # Get actual prompt template text for this version
            from services.llm.prompt_template import get_prompt_template_text
            prompt_template = get_prompt_template_text(prompt_version)
            
            # Convert enum values to clean strings
            # If domain/complexity are enums, extract their value
            domain_str = str(domain).split('.')[-1].lower() if hasattr(domain, 'value') else str(domain).lower()
            complexity_str = str(complexity).split('.')[-1].lower() if hasattr(complexity, 'value') else str(complexity).lower()
            
            # Estimate token count and cost (simplified)
            token_count = len(user_story.split()) * 1.3  # Rough estimate
            cost_usd = token_count * 0.00002  # Rough estimate for GPT-4
            
            # Track in MLFlow
            self.mlflow_service.track_generation(
                prompt_version=prompt_version,
                requirement_domain=domain_str,
                requirement_complexity=complexity_str,
                llm_model=generation_result["model"],
                temperature=generation_result.get("temperature", 0.7),
                max_tokens=generation_result.get("max_tokens", 2000),
                ears_compliance_score=quality_scores["ears_compliance_score"],
                specificity_score=quality_scores["specificity_score"],
                completeness_score=quality_scores["completeness_score"],
                semantic_coherence_score=quality_scores["semantic_coherence_score"],
                overall_quality_score=quality_scores["overall_quality_score"],
                generation_time_ms=generation_time_ms,
                token_count=int(token_count),
                cost_usd=cost_usd,
                refinement_iterations=0,  # Will be updated when refinement is implemented
                generated_story=user_story,
                scores=quality_scores,
                prompt_template=prompt_template,
            )
            
            logger.info(
                "Generation tracked in MLFlow",
                extra={
                    "context": {
                        "prompt_version": prompt_version,
                        "overall_quality_score": quality_scores["overall_quality_score"],
                    }
                },
            )
        except Exception as e:
            logger.error(
                "Failed to track generation in MLFlow",
                extra={"context": {"error": str(e)}},
            )
            # Don't raise - tracking failure shouldn't break generation
