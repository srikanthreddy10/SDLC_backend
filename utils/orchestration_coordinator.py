"""
Orchestration Workflow Coordinator Service

Coordinates LLM calls, GitHub operations, and state updates for feature generation.
Implements phase transition logic, feedback regeneration workflow, and error handling.

Requirements: 3.1-3.5, 4.1
"""

import logging
import asyncio
from typing import Optional, Dict, Any, List
from datetime import datetime
from sqlalchemy.orm import Session

from core.models import Feature, ArtifactVersion, StateEvent, User
from utils.state_machine import (
    StateEventRecorder,
    PhaseTransitionManager,
    PHASE_NAMES,
    PHASE_ORDER,
)
from services.llm.llm_chain_service import LLMChainService
from services.artifacts.artifact_commit_service import ArtifactCommitService
from services.artifacts.artifact_parser import BaseArtifactParser
from services.artifacts.artifact_versioning_service import ArtifactVersioningService
from services.semantic.similarity_search import SemanticSimilaritySearchService
from services.policy.policy_rag_service import PolicyRAGService
from services.policy.policy_compliance_checker import PolicyComplianceChecker
from services.email.email_service import EmailNotificationService
from clients.n8n_client import get_n8n_client
from errors.error_handler import (
    ValidationError,
    InternalServerError,
    ErrorCode,
)
from core.config import get_settings

logger = logging.getLogger(__name__)


class OrchestrationCoordinator:
    """
    Coordinates the entire feature generation workflow.
    
    Responsibilities:
    - Orchestrate LLM calls for each phase
    - Manage GitHub operations (branch creation, commits, PRs)
    - Update feature state and record events
    - Handle feedback regeneration
    - Manage error handling and retries
    """

    # Phase-specific artifact types
    PHASE_ARTIFACT_TYPES = {
        1: "markdown",      # Requirements
        2: "markdown",      # Architecture (with PlantUML)
        3: "code",          # Implementation
        4: "code",          # Test Generation
        5: "yaml",          # CI/CD Pipelines
        6: "yaml",          # Deployment
        7: "yaml",          # Monitoring & Ops
    }

    # Retry configuration
    MAX_RETRIES = 3
    INITIAL_RETRY_DELAY = 2  # seconds
    MAX_RETRY_DELAY = 8  # seconds

    def __init__(
        self,
        llm_chain_service: LLMChainService,
        artifact_commit_service: ArtifactCommitService,
        artifact_versioning_service: ArtifactVersioningService,
        semantic_search: SemanticSimilaritySearchService,
        policy_rag_service: PolicyRAGService,
        policy_compliance_checker: PolicyComplianceChecker,
    ):
        """
        Initialize orchestration coordinator.
        
        Args:
            llm_chain_service: LLM chain service for artifact generation
            artifact_commit_service: Service for GitHub operations
            artifact_versioning_service: Service for artifact versioning
            semantic_search: Service for semantic similarity search
            policy_rag_service: Service for policy retrieval
            policy_compliance_checker: Service for policy compliance validation
        """
        self.llm_chain_service = llm_chain_service
        self.artifact_commit_service = artifact_commit_service
        self.artifact_versioning_service = artifact_versioning_service
        self.semantic_search = semantic_search
        self.policy_rag_service = policy_rag_service
        self.policy_compliance_checker = policy_compliance_checker
        self.email_service = EmailNotificationService()
        self.n8n_client = get_n8n_client()
        self.settings = get_settings()

    async def orchestrate_phase_generation(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        user_id: Optional[str] = None,
    ) -> bool:
        """
        Orchestrate the complete workflow for a phase.
        
        Workflow:
        1. Retrieve previous artifacts and feedback
        2. Retrieve similar artifacts for context
        3. Retrieve relevant policies
        4. Call LLM to generate artifact
        5. Validate artifact format and policies
        6. Store artifact version
        7. Commit to GitHub and create PR
        8. Update feature state
        9. Send notifications
        
        Args:
            db: Database session
            feature: Feature to generate phase for
            phase: Phase number (1-7)
            user_id: User ID triggering generation (optional)
            
        Returns:
            True if orchestration succeeded, False otherwise
            
        Raises:
            ValidationError: If inputs are invalid
            InternalServerError: If orchestration fails
        """
        try:
            logger.info(
                f"Starting phase generation orchestration",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "phase_name": PHASE_NAMES.get(phase, "Unknown"),
                },
            )

            # Validate phase
            if not 1 <= phase <= 7:
                raise ValidationError(
                    message=f"Invalid phase: {phase}",
                    error_id=ErrorCode.VALIDATION_ERROR,
                )

            # Update feature status to in-progress
            feature.status = f"phase-{phase}-in-progress"
            feature.current_phase = phase
            feature.updated_at = datetime.utcnow()
            db.flush()

            # Record phase start event
            StateEventRecorder.record_event(
                db=db,
                feature_id=feature.feature_id,
                phase=phase,
                event_type="phase_transition",
                user_id=user_id,
                payload={
                    "phase": phase,
                    "phase_name": PHASE_NAMES.get(phase, "Unknown"),
                    "status": "started",
                },
            )

            # Step 1: Retrieve previous artifacts
            previous_artifacts = self._get_previous_artifacts(db, feature, phase)

            # Step 2: Retrieve similar artifacts for context
            similar_artifacts = await self._get_similar_artifacts(
                feature.feature_id,
                feature.description,
                phase,
            )

            # Step 3: Retrieve relevant policies
            policies = await self._get_relevant_policies(
                feature.description,
                phase,
            )

            # Step 4: Generate artifact with LLM
            artifact_content = await self._generate_artifact_with_llm(
                phase=phase,
                feature_name=feature.name,
                feature_description=feature.description,
                previous_artifacts=previous_artifacts,
                similar_artifacts=similar_artifacts,
                policies=policies,
            )

            # Step 5: Validate artifact
            is_valid = self._validate_artifact(artifact_content, phase)
            if not is_valid:
                raise InternalServerError(
                    message=f"Generated artifact failed validation for phase {phase}",
                    error_code=ErrorCode.VALIDATION_ERROR,
                )

            # Step 6: Check policy compliance
            violations = self._check_policy_compliance(
                artifact_content,
                policies,
                phase,
            )

            if violations:
                logger.warning(
                    f"Policy violations detected in generated artifact",
                    extra={
                        "feature_id": feature.feature_id,
                        "phase": phase,
                        "violation_count": len(violations),
                    },
                )

            # Step 7: Store artifact version
            artifact_type = self.PHASE_ARTIFACT_TYPES.get(phase, "markdown")
            artifact_version = self.artifact_versioning_service.create_version(
                db=db,
                feature_id=feature.feature_id,
                phase=phase,
                artifact_content=artifact_content,
                artifact_type=artifact_type,
            )

            # Record LLM generation event
            StateEventRecorder.record_event(
                db=db,
                feature_id=feature.feature_id,
                phase=phase,
                event_type="llm_generated",
                user_id=user_id,
                payload={
                    "phase": phase,
                    "artifact_version": artifact_version.version_number,
                    "artifact_type": artifact_type,
                    "policy_violations": len(violations),
                },
            )

            # Step 8: Commit to GitHub and create PR
            pr_info = await self._commit_and_create_pr(
                db=db,
                feature=feature,
                phase=phase,
                artifact_content=artifact_content,
                artifact_type=artifact_type,
            )

            # Record PR creation event
            StateEventRecorder.record_event(
                db=db,
                feature_id=feature.feature_id,
                phase=phase,
                event_type="pr_created",
                user_id=user_id,
                payload={
                    "phase": phase,
                    "pr_number": pr_info.get("pr_number"),
                    "pr_url": pr_info.get("pr_url"),
                    "branch": pr_info.get("branch"),
                },
            )

            db.commit()

            # Step 9: Send notifications
            await self._send_phase_generation_notification(
                feature=feature,
                phase=phase,
                pr_info=pr_info,
            )

            logger.info(
                f"Phase generation orchestration completed successfully",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_info.get("pr_number"),
                },
            )

            return True

        except (ValidationError, InternalServerError):
            db.rollback()
            raise
        except Exception as e:
            logger.error(
                f"Phase generation orchestration failed",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "error": str(e),
                },
                exc_info=True,
            )
            db.rollback()
            raise InternalServerError(
                message=f"Failed to orchestrate phase {phase} generation",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )

    async def orchestrate_feedback_regeneration(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        feedback: str,
        user_id: Optional[str] = None,
    ) -> bool:
        """
        Orchestrate artifact regeneration with feedback.
        
        Workflow:
        1. Collect all feedback comments for the phase
        2. Reformulate LLM prompt with feedback
        3. Generate new artifact
        4. Validate artifact
        5. Store new artifact version
        6. Update GitHub PR with new commit
        7. Record regeneration event
        8. Send notifications
        
        Args:
            db: Database session
            feature: Feature to regenerate
            phase: Phase number (1-7)
            feedback: User feedback for regeneration
            user_id: User ID triggering regeneration (optional)
            
        Returns:
            True if regeneration succeeded, False otherwise
            
        Raises:
            ValidationError: If inputs are invalid
            InternalServerError: If regeneration fails
        """
        try:
            logger.info(
                f"Starting feedback regeneration orchestration",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "feedback_length": len(feedback),
                },
            )

            # Validate inputs
            if not 1 <= phase <= 7:
                raise ValidationError(
                    message=f"Invalid phase: {phase}",
                    error_id=ErrorCode.VALIDATION_ERROR,
                )

            if not feedback or not feedback.strip():
                raise ValidationError(
                    message="Feedback is required for regeneration",
                    error_id=ErrorCode.VALIDATION_ERROR,
                )

            # Step 1: Collect all feedback for the phase
            all_feedback = self._collect_phase_feedback(db, feature, phase, feedback)

            # Step 2: Get previous artifacts
            previous_artifacts = self._get_previous_artifacts(db, feature, phase)

            # Step 3: Get similar artifacts
            similar_artifacts = await self._get_similar_artifacts(
                feature.feature_id,
                feature.description,
                phase,
            )

            # Step 4: Get relevant policies
            policies = await self._get_relevant_policies(
                feature.description,
                phase,
            )

            # Step 5: Generate new artifact with feedback
            artifact_content = await self._generate_artifact_with_llm(
                phase=phase,
                feature_name=feature.name,
                feature_description=feature.description,
                previous_artifacts=previous_artifacts,
                similar_artifacts=similar_artifacts,
                policies=policies,
                feedback=all_feedback,
            )

            # Step 6: Validate artifact
            is_valid = self._validate_artifact(artifact_content, phase)
            if not is_valid:
                raise InternalServerError(
                    message=f"Regenerated artifact failed validation for phase {phase}",
                    error_code=ErrorCode.VALIDATION_ERROR,
                )

            # Step 7: Store new artifact version
            artifact_type = self.PHASE_ARTIFACT_TYPES.get(phase, "markdown")
            artifact_version = self.artifact_versioning_service.create_version(
                db=db,
                feature_id=feature.feature_id,
                phase=phase,
                artifact_content=artifact_content,
                artifact_type=artifact_type,
                regeneration_reason=f"User feedback: {feedback[:100]}...",
            )

            # Record regeneration event
            StateEventRecorder.record_event(
                db=db,
                feature_id=feature.feature_id,
                phase=phase,
                event_type="regenerated",
                user_id=user_id,
                payload={
                    "phase": phase,
                    "artifact_version": artifact_version.version_number,
                    "feedback": feedback[:200],
                    "regeneration_reason": "User feedback",
                },
            )

            # Step 8: Update GitHub PR with new commit
            pr_info = await self._update_pr_with_new_artifact(
                db=db,
                feature=feature,
                phase=phase,
                artifact_content=artifact_content,
                artifact_type=artifact_type,
            )

            db.commit()

            # Step 9: Send notifications
            await self._send_regeneration_notification(
                feature=feature,
                phase=phase,
                feedback=feedback,
                pr_info=pr_info,
            )

            logger.info(
                f"Feedback regeneration orchestration completed successfully",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "new_version": artifact_version.version_number,
                },
            )

            return True

        except (ValidationError, InternalServerError):
            db.rollback()
            raise
        except Exception as e:
            logger.error(
                f"Feedback regeneration orchestration failed",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "error": str(e),
                },
                exc_info=True,
            )
            db.rollback()
            raise InternalServerError(
                message=f"Failed to orchestrate feedback regeneration for phase {phase}",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )

    def _get_previous_artifacts(
        self,
        db: Session,
        feature: Feature,
        current_phase: int,
    ) -> str:
        """
        Get all previous artifacts for context.
        
        Args:
            db: Database session
            feature: Feature object
            current_phase: Current phase number
            
        Returns:
            Concatenated previous artifacts as string
        """
        try:
            previous_artifacts = []

            # Get artifacts from all previous phases
            for phase in range(1, current_phase):
                artifact = db.query(ArtifactVersion).filter(
                    ArtifactVersion.feature_id == feature.feature_id,
                    ArtifactVersion.phase == phase,
                ).order_by(ArtifactVersion.version_number.desc()).first()

                if artifact:
                    phase_name = PHASE_NAMES.get(phase, f"Phase {phase}")
                    previous_artifacts.append(
                        f"## {phase_name} (Phase {phase})\n\n{artifact.artifact_content}"
                    )

            return "\n\n---\n\n".join(previous_artifacts)

        except Exception as e:
            logger.error(
                f"Failed to retrieve previous artifacts: {e}",
                exc_info=True,
            )
            return ""

    async def _get_similar_artifacts(
        self,
        feature_id: str,
        feature_description: str,
        phase: int,
    ) -> str:
        """
        Get similar artifacts from previous features for context.
        
        Args:
            feature_id: Current feature ID
            feature_description: Feature description
            phase: Phase number
            
        Returns:
            Similar artifacts as string
        """
        try:
            similar_artifacts = await self.semantic_search.search_similar_artifacts(
                query=feature_description,
                phase=phase,
                top_k=3,
            )

            if not similar_artifacts:
                return ""

            context = []
            for artifact in similar_artifacts:
                context.append(
                    f"### Similar: {artifact.get('feature_name', 'Unknown')}\n\n"
                    f"{artifact.get('content', '')[:500]}..."
                )

            return "\n\n".join(context)

        except Exception as e:
            logger.error(
                f"Failed to retrieve similar artifacts: {e}",
                exc_info=True,
            )
            return ""

    async def _get_relevant_policies(
        self,
        feature_description: str,
        phase: int,
    ) -> List[Dict[str, Any]]:
        """
        Get relevant policies for the feature and phase.
        
        Args:
            feature_description: Feature description
            phase: Phase number
            
        Returns:
            List of relevant policies
        """
        try:
            policies = await self.policy_rag_service.retrieve_policies(
                query=feature_description,
                phase=phase,
                top_k=5,
            )

            return policies or []

        except Exception as e:
            logger.error(
                f"Failed to retrieve policies: {e}",
                exc_info=True,
            )
            return []

    async def _generate_artifact_with_llm(
        self,
        phase: int,
        feature_name: str,
        feature_description: str,
        previous_artifacts: str,
        similar_artifacts: str,
        policies: List[Dict[str, Any]],
        feedback: Optional[str] = None,
    ) -> str:
        """
        Generate artifact using LLM with context.
        
        Args:
            phase: Phase number
            feature_name: Feature name
            feature_description: Feature description
            previous_artifacts: Previous phase artifacts
            similar_artifacts: Similar artifacts from other features
            policies: Relevant policies
            feedback: User feedback (optional)
            
        Returns:
            Generated artifact content
            
        Raises:
            InternalServerError: If generation fails
        """
        try:
            # Prepare context
            context_parts = []

            if similar_artifacts:
                context_parts.append(f"## Similar Past Work\n\n{similar_artifacts}")

            if policies:
                policy_text = "\n".join([
                    f"- {p.get('name', 'Unknown')}: {p.get('content', '')[:200]}"
                    for p in policies
                ])
                context_parts.append(f"## Applicable Policies\n\n{policy_text}")

            context = "\n\n".join(context_parts)

            # Generate artifact
            artifact = await self.llm_chain_service.generate_artifact(
                phase=phase,
                feature_name=feature_name,
                feature_description=feature_description,
                previous_artifacts=previous_artifacts,
                feedback=feedback or context,
            )

            return artifact

        except Exception as e:
            logger.error(
                f"Failed to generate artifact: {e}",
                exc_info=True,
            )
            raise InternalServerError(
                message=f"Failed to generate artifact for phase {phase}",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )

    def _validate_artifact(self, artifact_content: str, phase: int) -> bool:
        """
        Validate artifact format and semantic coherence.
        
        Args:
            artifact_content: Artifact content to validate
            phase: Phase number
            
        Returns:
            True if valid, False otherwise
        """
        try:
            # Basic validation: check that artifact is not empty and has content
            if not artifact_content or not artifact_content.strip():
                logger.warning("Artifact content is empty")
                return False

            # Check for minimum length
            if len(artifact_content.strip()) < 50:
                logger.warning("Artifact content is too short")
                return False

            # Check for incomplete sentences (ends with incomplete markers)
            if artifact_content.strip().endswith(("...", "[truncated", "[incomplete")):
                logger.warning("Artifact appears to be truncated")
                return False

            return True

        except Exception as e:
            logger.error(
                f"Artifact validation failed: {e}",
                exc_info=True,
            )
            return False

    def _check_policy_compliance(
        self,
        artifact_content: str,
        policies: List[Dict[str, Any]],
        phase: int,
    ) -> List[Dict[str, Any]]:
        """
        Check artifact against policies.
        
        Args:
            artifact_content: Artifact content
            policies: Relevant policies
            phase: Phase number
            
        Returns:
            List of policy violations
        """
        try:
            violations = self.policy_compliance_checker.check_compliance(
                artifact_content,
                policies,
            )

            return violations or []

        except Exception as e:
            logger.error(
                f"Policy compliance check failed: {e}",
                exc_info=True,
            )
            return []

    async def _commit_and_create_pr(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        artifact_content: str,
        artifact_type: str,
    ) -> Dict[str, Any]:
        """
        Commit artifact to GitHub and create PR.
        
        Args:
            db: Database session
            feature: Feature object
            phase: Phase number
            artifact_content: Artifact content
            artifact_type: Artifact type
            
        Returns:
            PR information dict
            
        Raises:
            InternalServerError: If GitHub operations fail
        """
        try:
            pr_info = await self.artifact_commit_service.commit_and_create_pr(
                db=db,
                feature=feature,
                phase=phase,
                artifact_content=artifact_content,
                artifact_type=artifact_type,
            )

            return pr_info

        except Exception as e:
            logger.error(
                f"Failed to commit and create PR: {e}",
                exc_info=True,
            )
            raise InternalServerError(
                message="Failed to commit artifact to GitHub",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )

    async def _update_pr_with_new_artifact(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        artifact_content: str,
        artifact_type: str,
    ) -> Dict[str, Any]:
        """
        Update GitHub PR with new artifact commit.
        
        Args:
            db: Database session
            feature: Feature object
            phase: Phase number
            artifact_content: New artifact content
            artifact_type: Artifact type
            
        Returns:
            Updated PR information dict
            
        Raises:
            InternalServerError: If GitHub operations fail
        """
        try:
            pr_info = await self.artifact_commit_service.update_pr_with_artifact(
                db=db,
                feature=feature,
                phase=phase,
                artifact_content=artifact_content,
                artifact_type=artifact_type,
            )

            return pr_info

        except Exception as e:
            logger.error(
                f"Failed to update PR: {e}",
                exc_info=True,
            )
            raise InternalServerError(
                message="Failed to update GitHub PR",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
            )

    def _collect_phase_feedback(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        new_feedback: str,
    ) -> str:
        """
        Collect all feedback for a phase.
        
        Args:
            db: Database session
            feature: Feature object
            phase: Phase number
            new_feedback: New feedback to add
            
        Returns:
            Concatenated feedback
        """
        try:
            # Get all rejection events for this phase
            events = db.query(StateEvent).filter(
                StateEvent.feature_id == feature.feature_id,
                StateEvent.phase == phase,
                StateEvent.event_type == "rejected",
            ).order_by(StateEvent.timestamp.asc()).all()

            feedback_parts = [new_feedback]

            for event in events:
                if event.payload and "reason" in event.payload:
                    feedback_parts.append(event.payload["reason"])

            return "\n\n".join(feedback_parts)

        except Exception as e:
            logger.error(
                f"Failed to collect phase feedback: {e}",
                exc_info=True,
            )
            return new_feedback

    async def _send_phase_generation_notification(
        self,
        feature: Feature,
        phase: int,
        pr_info: Dict[str, Any],
    ) -> None:
        """
        Send email notification when phase is generated.
        
        Args:
            feature: Feature object
            phase: Phase number
            pr_info: PR information
        """
        try:
            phase_name = PHASE_NAMES.get(phase, f"Phase {phase}")

            await self.email_service.send_phase_generated_notification(
                feature_name=feature.name,
                phase=phase,
                phase_name=phase_name,
                pr_url=pr_info.get("pr_url"),
                pr_number=pr_info.get("pr_number"),
                reviewer_email=feature.owner.email if feature.owner else None,
            )

        except Exception as e:
            logger.error(
                f"Failed to send phase generation notification: {e}",
                exc_info=True,
            )

    async def _send_regeneration_notification(
        self,
        feature: Feature,
        phase: int,
        feedback: str,
        pr_info: Dict[str, Any],
    ) -> None:
        """
        Send email notification when artifact is regenerated.
        
        Args:
            feature: Feature object
            phase: Phase number
            feedback: User feedback
            pr_info: PR information
        """
        try:
            phase_name = PHASE_NAMES.get(phase, f"Phase {phase}")

            await self.email_service.send_regeneration_notification(
                feature_name=feature.name,
                phase=phase,
                phase_name=phase_name,
                feedback=feedback,
                pr_url=pr_info.get("pr_url"),
                pr_number=pr_info.get("pr_number"),
                reviewer_email=feature.owner.email if feature.owner else None,
            )

        except Exception as e:
            logger.error(
                f"Failed to send regeneration notification: {e}",
                exc_info=True,
            )


# Global orchestration coordinator instance
_orchestration_coordinator: Optional[OrchestrationCoordinator] = None


def get_orchestration_coordinator(
    llm_chain_service: LLMChainService,
    artifact_commit_service: ArtifactCommitService,
    artifact_versioning_service: ArtifactVersioningService,
    semantic_search: SemanticSimilaritySearchService,
    policy_rag_service: PolicyRAGService,
    policy_compliance_checker: PolicyComplianceChecker,
) -> OrchestrationCoordinator:
    """
    Get or create orchestration coordinator instance.
    
    Args:
        llm_chain_service: LLM chain service
        artifact_commit_service: Artifact commit service
        artifact_versioning_service: Artifact versioning service
        semantic_search: Semantic similarity search service
        policy_rag_service: Policy RAG service
        policy_compliance_checker: Policy compliance checker
        
    Returns:
        OrchestrationCoordinator instance
    """
    global _orchestration_coordinator
    if _orchestration_coordinator is None:
        _orchestration_coordinator = OrchestrationCoordinator(
            llm_chain_service=llm_chain_service,
            artifact_commit_service=artifact_commit_service,
            artifact_versioning_service=artifact_versioning_service,
            semantic_search=semantic_search,
            policy_rag_service=policy_rag_service,
            policy_compliance_checker=policy_compliance_checker,
        )
    return _orchestration_coordinator
