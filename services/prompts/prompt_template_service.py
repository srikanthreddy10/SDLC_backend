"""
Prompt Template Service for LangChain PromptTemplate system.

This module manages:
- Phase-specific prompt templates with versioning
- Prompt variable injection (feature description, previous artifacts, feedback)
- Prompt retrieval and versioning logic
- Template storage in PostgreSQL
"""

import logging
from typing import Any, Dict, List, Optional
from datetime import datetime

from sqlalchemy.orm import Session
from sqlalchemy import desc

from core.models import PromptVersion, User
from errors.error_handler import NotFoundError, ValidationError, ErrorCode

logger = logging.getLogger(__name__)


class PromptTemplateService:
    """
    Service for managing LLM prompt templates with versioning.

    Handles:
    - Creating and storing prompt templates
    - Retrieving templates by phase and version
    - Injecting variables into templates
    - Managing template versions
    - Rollback to previous versions
    """

    # Default prompt templates for each phase
    DEFAULT_TEMPLATES = {
        1: """You are an expert requirements engineer. Generate a comprehensive requirements specification for the following feature:

Feature Name: {feature_name}
Feature Description: {feature_description}

{previous_artifacts}

{feedback}

Generate a detailed requirements specification in Markdown format with:
- User stories (As a [role], I want [feature], so that [benefit])
- Acceptance criteria for each user story
- Non-functional requirements
- Constraints and assumptions

Ensure the specification is clear, measurable, and actionable.""",

        2: """You are an expert software architect. Generate a comprehensive architecture design for the following feature:

Feature Name: {feature_name}
Feature Description: {feature_description}

Requirements:
{previous_artifacts}

{feedback}

Generate:
1. A PlantUML architecture diagram showing components and relationships
2. A detailed design document in Markdown format with:
   - System overview
   - Component descriptions
   - Data models
   - API contracts
   - Error handling strategy
   - Security considerations

Format the PlantUML diagram as a code block with ```plantuml``` markers.""",

        3: """You are an expert software developer. Generate an implementation skeleton for the following feature:

Feature Name: {feature_name}
Feature Description: {feature_description}

Architecture:
{previous_artifacts}

{feedback}

Generate a code skeleton with:
- Folder structure
- Stub classes and interfaces
- API endpoint definitions
- Database schema
- Key function signatures
- Comments explaining the implementation approach

Use appropriate language based on the tech stack.""",

        4: """You are an expert QA engineer. Generate comprehensive test cases for the following feature:

Feature Name: {feature_name}
Feature Description: {feature_description}

Implementation:
{previous_artifacts}

{feedback}

Generate:
1. Unit test stubs for core functionality
2. Integration test scenarios
3. Edge case test cases
4. Performance test considerations

Include test setup, teardown, and assertions.""",

        5: """You are an expert DevOps engineer. Generate CI/CD pipeline configuration for the following feature:

Feature Name: {feature_name}
Feature Description: {feature_description}

Implementation:
{previous_artifacts}

{feedback}

Generate:
1. GitHub Actions workflow YAML
2. Dockerfile for containerization
3. Kubernetes manifest (deployment, service)
4. Environment configuration

Include build, test, and deployment stages.""",

        6: """You are an expert deployment engineer. Generate deployment configuration for the following feature:

Feature Name: {feature_name}
Feature Description: {feature_description}

CI/CD Configuration:
{previous_artifacts}

{feedback}

Generate:
1. Deployment checklist
2. Rollback procedures
3. Health check configuration
4. Monitoring setup

Ensure zero-downtime deployment strategy.""",

        7: """You are an expert SRE. Generate monitoring and operations configuration for the following feature:

Feature Name: {feature_name}
Feature Description: {feature_description}

Deployment:
{previous_artifacts}

{feedback}

Generate:
1. Prometheus alert rules
2. Grafana dashboard definitions
3. Log aggregation queries
4. Performance baselines
5. Incident response procedures

Include metrics for latency, error rate, and resource usage.""",
    }

    def __init__(self, db: Session):
        """
        Initialize prompt template service.

        Args:
            db: SQLAlchemy database session
        """
        self.db = db

    def create_prompt_version(
        self,
        phase: int,
        template: str,
        parameters: Dict[str, Any],
        created_by_user_id: str,
        quality_score: Optional[float] = None,
    ) -> PromptVersion:
        """
        Create a new prompt version for a phase.

        Args:
            phase: Phase number (1-7)
            template: Prompt template text
            parameters: LLM parameters (temperature, max_tokens, top_p)
            created_by_user_id: User ID of creator
            quality_score: Optional quality score from PromptFoo (0.0-1.0)

        Returns:
            Created PromptVersion object

        Raises:
            ValidationError: If phase or parameters are invalid
        """
        if not 1 <= phase <= 7:
            raise ValidationError(
                message="Invalid phase number",
                details={"phase": phase, "valid_range": "1-7"},
            )

        if not template or not template.strip():
            raise ValidationError(
                message="Prompt template cannot be empty",
            )

        # Validate parameters
        self._validate_parameters(parameters)

        # Get next version number for this phase
        latest_version = (
            self.db.query(PromptVersion)
            .filter(PromptVersion.phase == phase)
            .order_by(desc(PromptVersion.version_number))
            .first()
        )
        next_version = (latest_version.version_number + 1) if latest_version else 1

        # Create new prompt version
        prompt_version = PromptVersion(
            phase=phase,
            template=template,
            parameters=parameters,
            version_number=next_version,
            quality_score=quality_score,
            created_by=created_by_user_id,
        )

        self.db.add(prompt_version)
        self.db.commit()
        self.db.refresh(prompt_version)

        logger.info(
            "Created prompt version",
            extra={
                "prompt_id": prompt_version.prompt_id,
                "phase": phase,
                "version": next_version,
                "created_by": created_by_user_id,
            },
        )

        return prompt_version

    def get_prompt_version(
        self, phase: int, version_number: Optional[int] = None
    ) -> PromptVersion:
        """
        Get a prompt version for a phase.

        Args:
            phase: Phase number (1-7)
            version_number: Specific version number (None = latest)

        Returns:
            PromptVersion object

        Raises:
            NotFoundError: If prompt version not found
        """
        if not 1 <= phase <= 7:
            raise ValidationError(
                message="Invalid phase number",
                details={"phase": phase, "valid_range": "1-7"},
                
            )

        query = self.db.query(PromptVersion).filter(PromptVersion.phase == phase)

        if version_number is not None:
            query = query.filter(PromptVersion.version_number == version_number)
        else:
            # Get latest version
            query = query.order_by(desc(PromptVersion.version_number))

        prompt_version = query.first()

        if not prompt_version:
            raise NotFoundError(
                message="Prompt version not found",
                details={"phase": phase, "version": version_number},
            )

        return prompt_version

    def get_all_prompt_versions(self, phase: int) -> List[PromptVersion]:
        """
        Get all versions of a prompt for a phase.

        Args:
            phase: Phase number (1-7)

        Returns:
            List of PromptVersion objects ordered by version number descending

        Raises:
            ValidationError: If phase is invalid
        """
        if not 1 <= phase <= 7:
            raise ValidationError(
                message="Invalid phase number",
                details={"phase": phase, "valid_range": "1-7"},
                
            )

        versions = (
            self.db.query(PromptVersion)
            .filter(PromptVersion.phase == phase)
            .order_by(desc(PromptVersion.version_number))
            .all()
        )

        return versions

    def inject_variables(
        self,
        template: str,
        feature_name: str,
        feature_description: str,
        previous_artifacts: Optional[str] = None,
        feedback: Optional[str] = None,
    ) -> str:
        """
        Inject variables into a prompt template.

        Args:
            template: Prompt template with {variable} placeholders
            feature_name: Feature name
            feature_description: Feature description
            previous_artifacts: Previous phase artifacts (optional)
            feedback: User feedback for regeneration (optional)

        Returns:
            Rendered prompt with variables injected

        Raises:
            ValidationError: If required variables are missing
        """
        if not template:
            raise ValidationError(
                message="Template cannot be empty",
                
            )

        if not feature_name or not feature_name.strip():
            raise ValidationError(
                message="Feature name is required",
                
            )

        if not feature_description or not feature_description.strip():
            raise ValidationError(
                message="Feature description is required",
                
            )

        # Build context strings
        previous_artifacts_str = ""
        if previous_artifacts:
            previous_artifacts_str = f"Previous Phase Artifacts:\n{previous_artifacts}\n"

        feedback_str = ""
        if feedback:
            feedback_str = f"User Feedback:\n{feedback}\n"

        # Inject variables
        rendered_prompt = template.format(
            feature_name=feature_name,
            feature_description=feature_description,
            previous_artifacts=previous_artifacts_str,
            feedback=feedback_str,
        )

        return rendered_prompt

    def get_default_template(self, phase: int) -> str:
        """
        Get the default prompt template for a phase.

        Args:
            phase: Phase number (1-7)

        Returns:
            Default prompt template

        Raises:
            ValidationError: If phase is invalid
        """
        if not 1 <= phase <= 7:
            raise ValidationError(
                message="Invalid phase number",
                details={"phase": phase, "valid_range": "1-7"},
                
            )

        return self.DEFAULT_TEMPLATES[phase]

    def initialize_default_templates(self, created_by_user_id: str) -> None:
        """
        Initialize all default prompt templates in the database.

        Args:
            created_by_user_id: User ID of creator

        Raises:
            ValidationError: If user not found
        """
        # Verify user exists
        user = self.db.query(User).filter(User.user_id == created_by_user_id).first()
        if not user:
            raise ValidationError(
                message="User not found",
                details={"user_id": created_by_user_id},
                
            )

        # Create default templates for each phase
        for phase, template in self.DEFAULT_TEMPLATES.items():
            # Check if version 1 already exists
            existing = (
                self.db.query(PromptVersion)
                .filter(
                    PromptVersion.phase == phase,
                    PromptVersion.version_number == 1,
                )
                .first()
            )

            if not existing:
                # Get default parameters for phase
                from langchain_config import LLMParameterConfig

                param_config = LLMParameterConfig()
                params = param_config.get_phase_params(
                    list(param_config.DEFAULT_PHASE_PARAMS.keys())[phase - 1]
                )

                self.create_prompt_version(
                    phase=phase,
                    template=template,
                    parameters=params,
                    created_by_user_id=created_by_user_id,
                )

                logger.info(f"Initialized default template for phase {phase}")

    def update_prompt_parameters(
        self, phase: int, parameters: Dict[str, Any], created_by_user_id: str
    ) -> PromptVersion:
        """
        Update LLM parameters for a phase by creating a new version.

        Args:
            phase: Phase number (1-7)
            parameters: New LLM parameters
            created_by_user_id: User ID of updater

        Returns:
            New PromptVersion with updated parameters

        Raises:
            ValidationError: If parameters are invalid
            NotFoundError: If current template not found
        """
        # Get current template
        current = self.get_prompt_version(phase)

        # Validate new parameters
        self._validate_parameters(parameters)

        # Create new version with same template but new parameters
        return self.create_prompt_version(
            phase=phase,
            template=current.template,
            parameters=parameters,
            created_by_user_id=created_by_user_id,
            quality_score=current.quality_score,
        )

    def rollback_to_version(
        self, phase: int, version_number: int, created_by_user_id: str
    ) -> PromptVersion:
        """
        Rollback to a previous prompt version by creating a new version.

        Args:
            phase: Phase number (1-7)
            version_number: Version to rollback to
            created_by_user_id: User ID of rollback requester

        Returns:
            New PromptVersion with rolled-back template

        Raises:
            ValidationError: If phase is invalid
            NotFoundError: If version not found
        """
        # Get the version to rollback to
        previous = self.get_prompt_version(phase, version_number)

        # Create new version with same template and parameters
        return self.create_prompt_version(
            phase=phase,
            template=previous.template,
            parameters=previous.parameters,
            created_by_user_id=created_by_user_id,
            quality_score=previous.quality_score,
        )

    def _validate_parameters(self, parameters: Dict[str, Any]) -> None:
        """
        Validate LLM parameters.

        Args:
            parameters: Parameters to validate

        Raises:
            ValidationError: If parameters are invalid
        """
        if not isinstance(parameters, dict):
            raise ValidationError(
                message="Parameters must be a dictionary",
                
            )

        # Validate temperature
        if "temperature" in parameters:
            temp = parameters["temperature"]
            if not isinstance(temp, (int, float)) or not 0.0 <= temp <= 1.0:
                raise ValidationError(
                    message="Temperature must be between 0.0 and 1.0",
                    
                )

        # Validate max_tokens
        if "max_tokens" in parameters:
            max_tokens = parameters["max_tokens"]
            if not isinstance(max_tokens, int) or not 1000 <= max_tokens <= 8000:
                raise ValidationError(
                    message="max_tokens must be between 1000 and 8000",
                    
                )

        # Validate top_p
        if "top_p" in parameters:
            top_p = parameters["top_p"]
            if not isinstance(top_p, (int, float)) or not 0.0 <= top_p <= 1.0:
                raise ValidationError(
                    message="top_p must be between 0.0 and 1.0",
                    
                )
