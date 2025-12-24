"""Metadata service for user story generation.

Single Responsibility: Build and manage generation metadata.
"""

import time
from typing import Dict, Optional

from log_config import get_logger

logger = get_logger(__name__)


class MetadataService:
    """Service for building and managing generation metadata.
    
    Single Responsibility: Create and manage metadata for generated user stories.
    Captures requirement, generation, user, and outcome context as per Requirements 4.1-4.5.
    """

    def build_requirement_metadata(
        self,
        domain: str,
        complexity: str,
        requirement_type: str,
        priority: str,
        team: Optional[str] = None,
    ) -> Dict:
        """Build requirement metadata.

        Captures requirement metadata as per Requirement 4.1:
        - domain (e.g., auth, payment, reporting)
        - complexity (simple/medium/complex)
        - type (feature/bug/improvement)
        - priority (P0/P1/P2)
        - team/department (optional)

        Args:
            domain: Requirement domain
            complexity: Requirement complexity
            requirement_type: Requirement type
            priority: Requirement priority
            team: Team or department (optional)

        Returns:
            Dictionary containing requirement metadata
        """
        metadata = {
            "domain": domain,
            "complexity": complexity,
            "requirement_type": requirement_type,
            "priority": priority,
        }

        if team:
            metadata["team"] = team

        logger.debug(
            "Requirement metadata built",
            extra={
                "context": {
                    "domain": domain,
                    "complexity": complexity,
                    "type": requirement_type,
                    "priority": priority,
                }
            },
        )

        return metadata

    def build_generation_context(
        self,
        model_version: str,
        provider: str,
        prompt_version: str,
        temperature: float,
        max_tokens: int,
        generation_start_time: float,
        confidence_score: float,
        top_p: Optional[float] = None,
    ) -> Dict:
        """Build generation context metadata.

        Captures generation context as per Requirement 4.2:
        - LLM model used
        - prompt version
        - temperature/parameters
        - generation time
        - confidence score

        Args:
            model_version: LLM model version used
            provider: LLM provider (openai, anthropic, ollama)
            prompt_version: Prompt template version (e.g., "v1.0", "v1.1")
            temperature: LLM temperature parameter
            max_tokens: Maximum tokens parameter
            generation_start_time: Generation start timestamp
            confidence_score: Model's confidence score (0-1)
            top_p: Top-p sampling parameter (optional)

        Returns:
            Dictionary containing generation context
        """
        generation_time = time.time() - generation_start_time

        context = {
            "model_version": model_version,
            "provider": provider,
            "prompt_version": prompt_version,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "generation_timestamp": int(generation_start_time),
            "generation_time_ms": int(generation_time * 1000),
            "confidence_score": confidence_score,
        }

        if top_p is not None:
            context["top_p"] = top_p

        logger.debug(
            "Generation context built",
            extra={
                "context": {
                    "model": model_version,
                    "prompt_version": prompt_version,
                    "generation_time_ms": context["generation_time_ms"],
                    "confidence_score": confidence_score,
                }
            },
        )

        return context

    def build_user_context(
        self,
        user_id: str,
        user_role: Optional[str] = None,
        experience_level: Optional[str] = None,
        domain_expertise: Optional[str] = None,
        feedback_count: int = 0,
    ) -> Dict:
        """Build user context metadata.

        Captures user context as per Requirement 4.3:
        - user role (PM/BA/Dev/QA)
        - experience level (junior/mid/senior)
        - domain expertise (low/medium/high)
        - feedback history (count of previous feedbacks)

        Args:
            user_id: User identifier
            user_role: User role (PM/BA/Dev/QA)
            experience_level: Experience level (junior/mid/senior)
            domain_expertise: Domain expertise (low/medium/high)
            feedback_count: Count of previous feedback submissions

        Returns:
            Dictionary containing user context
        """
        context = {
            "user_id": user_id,
            "feedback_count": feedback_count,
        }

        if user_role:
            context["user_role"] = user_role
        if experience_level:
            context["experience_level"] = experience_level
        if domain_expertise:
            context["domain_expertise"] = domain_expertise

        logger.debug(
            "User context built",
            extra={
                "context": {
                    "user_id": user_id,
                    "role": user_role,
                    "experience": experience_level,
                    "feedback_count": feedback_count,
                }
            },
        )

        return context

    def build_outcome_context(
        self,
        clarity_score: Optional[int] = None,
        completeness_score: Optional[int] = None,
        accuracy_score: Optional[int] = None,
        actionability_score: Optional[int] = None,
        scope_score: Optional[int] = None,
        missing_tags: Optional[list] = None,
        wrong_tags: Optional[list] = None,
        feedback_notes: Optional[str] = None,
    ) -> Dict:
        """Build outcome context metadata.

        Captures outcome context as per Requirement 4.4:
        - feedback dimensions (5 scores)
        - tags selected
        - notes provided
        - timestamp (added automatically)

        Args:
            clarity_score: Clarity rating (1-5)
            completeness_score: Completeness rating (1-5)
            accuracy_score: Accuracy rating (1-5)
            actionability_score: Actionability rating (1-5)
            scope_score: Scope rating (1-5)
            missing_tags: List of missing element tags
            wrong_tags: List of wrong element tags
            feedback_notes: Free-text feedback notes

        Returns:
            Dictionary containing outcome context
        """
        context = {
            "timestamp": int(time.time()),
        }

        if clarity_score is not None:
            context["clarity_score"] = clarity_score
        if completeness_score is not None:
            context["completeness_score"] = completeness_score
        if accuracy_score is not None:
            context["accuracy_score"] = accuracy_score
        if actionability_score is not None:
            context["actionability_score"] = actionability_score
        if scope_score is not None:
            context["scope_score"] = scope_score
        if missing_tags:
            context["missing_tags"] = missing_tags
        if wrong_tags:
            context["wrong_tags"] = wrong_tags
        if feedback_notes:
            context["feedback_notes"] = feedback_notes

        logger.debug(
            "Outcome context built",
            extra={
                "context": {
                    "has_scores": any([
                        clarity_score, completeness_score, accuracy_score,
                        actionability_score, scope_score
                    ]),
                    "has_tags": bool(missing_tags or wrong_tags),
                    "has_notes": bool(feedback_notes),
                }
            },
        )

        return context

    def build_generation_metadata(
        self,
        model_version: str,
        provider: str,
        generation_start_time: float,
        domain: str,
        complexity: str,
        requirement_type: str,
        priority: str,
        prompt_version: str,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        confidence_score: float = 0.5,
    ) -> Dict:
        """Build generation metadata (legacy method for backward compatibility).

        This method combines requirement and generation context for backward compatibility.
        New code should use build_requirement_metadata() and build_generation_context() separately.

        Args:
            model_version: LLM model version used
            provider: LLM provider (openai, anthropic, etc.)
            generation_start_time: Generation start timestamp
            domain: Requirement domain
            complexity: Requirement complexity
            requirement_type: Requirement type
            priority: Requirement priority
            prompt_version: Prompt template version used (e.g., "v1.0", "v1.1")
            temperature: LLM temperature parameter
            max_tokens: Maximum tokens parameter
            confidence_score: Model's confidence score

        Returns:
            Dictionary containing generation metadata
        """
        generation_time = time.time() - generation_start_time

        metadata = {
            "model_version": model_version,
            "provider": provider,
            "prompt_version": prompt_version,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "generation_timestamp": int(generation_start_time),
            "generation_time_ms": int(generation_time * 1000),
            "confidence_score": confidence_score,
            "domain": domain,
            "complexity": complexity,
            "requirement_type": requirement_type,
            "priority": priority,
        }

        logger.debug(
            "Generation metadata built (legacy)",
            extra={
                "context": {
                    "model": model_version,
                    "generation_time_ms": metadata["generation_time_ms"],
                }
            },
        )

        return metadata

    def build_response_metadata(
        self,
        user_story: str,
        quality_scores: Dict,
        generation_metadata: Dict,
    ) -> Dict:
        """Build complete response with metadata.

        Args:
            user_story: Generated user story
            quality_scores: Quality scoring results
            generation_metadata: Generation metadata

        Returns:
            Dictionary with user story, scores, and metadata
        """
        response = {
            "user_story": user_story,
            "quality_scores": quality_scores,
            "confidence_score": quality_scores["confidence_score"],
            "metadata": generation_metadata,
        }

        logger.debug(
            "Response metadata built",
            extra={
                "context": {
                    "overall_score": quality_scores["overall_quality_score"],
                    "confidence_score": quality_scores["confidence_score"],
                }
            },
        )

        return response

    def build_complete_metadata(
        self,
        requirement_metadata: Dict,
        generation_context: Dict,
        user_context: Dict,
        quality_scores: Dict,
    ) -> Dict:
        """Build complete metadata combining all contexts.

        Combines all metadata contexts as per Requirements 4.1-4.5:
        - Requirement metadata (domain, complexity, type, priority, team)
        - Generation context (model, prompt version, parameters, time, confidence)
        - User context (role, experience level, domain expertise, feedback history)
        - Quality scores (for storage with user story)

        Args:
            requirement_metadata: Requirement metadata dictionary
            generation_context: Generation context dictionary
            user_context: User context dictionary
            quality_scores: Quality scores dictionary

        Returns:
            Dictionary containing complete metadata for storage
        """
        complete_metadata = {
            "requirement": requirement_metadata,
            "generation": generation_context,
            "user": user_context,
            "quality": quality_scores,
        }

        logger.info(
            "Complete metadata built",
            extra={
                "context": {
                    "domain": requirement_metadata.get("domain"),
                    "model": generation_context.get("model_version"),
                    "user_id": user_context.get("user_id"),
                    "overall_score": quality_scores.get("overall_quality_score"),
                }
            },
        )

        return complete_metadata
