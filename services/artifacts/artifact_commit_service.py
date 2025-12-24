"""
Artifact Commit & PR Workflow Service
Handles GitHub branch creation, artifact commits, PR creation/updates, and merging
Integrates with state machine for event recording and email notifications
"""

import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
from sqlalchemy.orm import Session

from core.models import Feature, ArtifactVersion, User
from clients.github_client import GitHubClient, GitHubClientError
from utils.state_machine import StateEventRecorder, PHASE_NAMES
from services.email.email_service import EmailNotificationService
from errors.error_handler import (
    APIError,
    ErrorCode,
    ValidationError,
    InternalServerError,
)
from core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class ArtifactCommitError(APIError):
    """Artifact commit service error"""

    def __init__(
        self,
        message: str,
        error_code: ErrorCode = ErrorCode.INTERNAL_SERVER_ERROR,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            error_code=error_code,
            message=message,
            status_code=500,
            details=details,
        )


class ArtifactCommitService:
    """
    Service for committing artifacts to GitHub and managing PR workflow
    Handles branch creation, commits, PR creation/updates, and merging
    """

    def __init__(self):
        """Initialize service with GitHub client and email service"""
        self.github_client = GitHubClient()
        self.email_service = EmailNotificationService()
        self.settings = settings

    def _get_branch_name(self, feature: Feature, phase: int) -> str:
        """
        Generate branch name for feature and phase
        Format: feature/{feature-id}/phase-{phase}

        Args:
            feature: Feature object
            phase: Phase number (1-7)

        Returns:
            Branch name
        """
        # Sanitize feature name for branch (lowercase, replace spaces with hyphens)
        sanitized_name = feature.name.lower().replace(" ", "-").replace("_", "-")
        sanitized_name = "".join(c for c in sanitized_name if c.isalnum() or c == "-")
        return f"feature/{sanitized_name}/phase-{phase}"

    def _get_artifact_file_path(self, feature: Feature, phase: int, artifact_type: str) -> str:
        """
        Generate file path for artifact in GitHub
        Format: docs/{phase-name}/{feature-name}.{extension}

        Args:
            feature: Feature object
            phase: Phase number (1-7)
            artifact_type: Type of artifact (markdown, plantuml, code, yaml)

        Returns:
            File path
        """
        phase_name = PHASE_NAMES.get(phase, f"phase-{phase}").lower().replace(" ", "-").replace("/", "-")
        sanitized_name = feature.name.lower().replace(" ", "-").replace("_", "-")
        sanitized_name = "".join(c for c in sanitized_name if c.isalnum() or c == "-")

        # Map artifact type to file extension
        extension_map = {
            "markdown": "md",
            "plantuml": "puml",
            "code": "py",  # Default to Python, could be configurable
            "yaml": "yaml",
        }
        extension = extension_map.get(artifact_type, "txt")

        return f"docs/{phase_name}/{sanitized_name}.{extension}"

    def _get_pr_title(self, feature: Feature, phase: int) -> str:
        """
        Generate PR title
        Format: Feature: {feature-name} - Phase {phase}: {phase-name}

        Args:
            feature: Feature object
            phase: Phase number (1-7)

        Returns:
            PR title
        """
        phase_name = PHASE_NAMES.get(phase, f"Phase {phase}")
        return f"Feature: {feature.name} - Phase {phase}: {phase_name}"

    def _get_pr_description(
        self,
        feature: Feature,
        phase: int,
        artifact_summary: str,
        artifact_type: str,
    ) -> str:
        """
        Generate PR description with artifact summary and review instructions

        Args:
            feature: Feature object
            phase: Phase number (1-7)
            artifact_summary: Summary of the artifact
            artifact_type: Type of artifact

        Returns:
            PR description
        """
        phase_name = PHASE_NAMES.get(phase, f"Phase {phase}")
        ui_base_url = getattr(self.settings.app, "ui_base_url", "http://localhost:3000")
        ui_link = f"{ui_base_url}/features/{feature.feature_id}/phases/{phase}"

        description = f"""# {feature.name} - Phase {phase}: {phase_name}

## Feature Description
{feature.description}

## Artifact Type
{artifact_type}

## Artifact Summary
{artifact_summary}

## Review Instructions
1. Review the generated artifact in the [Feature Detail Page]({ui_link})
2. Provide feedback or approve the artifact
3. Once approved, the next phase will automatically begin

## Links
- [View in UI]({ui_link})
- Feature ID: {feature.feature_id}
- Phase: {phase} ({phase_name})

---
*This PR was automatically generated by the AI Feature Generator system.*
"""
        return description

    def _get_reviewers_for_phase(
        self,
        db: Session,
        phase: int,
    ) -> List[str]:
        """
        Get GitHub usernames of reviewers for a phase based on role mapping

        Args:
            db: Database session
            phase: Phase number (1-7)

        Returns:
            List of GitHub usernames to assign as reviewers
        """
        # Phase to role mapping
        phase_role_map = {
            1: "PM",  # Requirements
            2: "Architect",  # Architecture
            3: "Developer",  # Implementation
            4: "QA",  # Test Generation
            5: "DevOps",  # CI/CD
            6: "DevOps",  # Deployment
            7: "SRE",  # Monitoring & Ops
        }

        role = phase_role_map.get(phase, "Developer")

        try:
            # Query users with the required role
            users = db.query(User).filter(
                User.is_active == True,
                User.roles.contains([role]),  # JSON array contains role
            ).all()

            reviewers = [u.github_username for u in users if u.github_username]

            logger.info(
                f"Retrieved {len(reviewers)} reviewers for phase {phase} (role: {role})",
                extra={"phase": phase, "role": role, "count": len(reviewers)},
            )

            return reviewers

        except Exception as e:
            logger.warning(
                f"Failed to retrieve reviewers for phase {phase}: {e}",
                extra={"phase": phase, "error": str(e)},
            )
            return []

    def create_branch_and_commit_artifact(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        artifact_content: str,
        artifact_type: str,
        artifact_summary: str,
    ) -> Dict[str, Any]:
        """
        Create GitHub branch and commit artifact

        Args:
            db: Database session
            feature: Feature object
            phase: Phase number (1-7)
            artifact_content: Content of the artifact
            artifact_type: Type of artifact (markdown, plantuml, code, yaml)
            artifact_summary: Summary of the artifact for PR description

        Returns:
            Dictionary with branch and commit details

        Raises:
            ArtifactCommitError: If branch creation or commit fails
        """
        try:
            branch_name = self._get_branch_name(feature, phase)
            file_path = self._get_artifact_file_path(feature, phase, artifact_type)
            commit_message = f"feat({feature.name}): Add Phase {phase} ({PHASE_NAMES.get(phase)}) artifact"

            logger.info(
                f"Creating branch and committing artifact",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "branch": branch_name,
                    "file_path": file_path,
                },
            )

            # Create branch
            if not self.github_client.branch_exists(branch_name):
                self.github_client.create_branch(branch_name)
                logger.info(f"Branch created: {branch_name}")
            else:
                logger.info(f"Branch already exists: {branch_name}")

            # Commit artifact
            commit_sha = self.github_client.commit_file(
                file_path=file_path,
                content=artifact_content,
                branch_name=branch_name,
                commit_message=commit_message,
            )

            result = {
                "branch_name": branch_name,
                "file_path": file_path,
                "commit_sha": commit_sha,
                "commit_message": commit_message,
            }

            logger.info(
                f"Artifact committed successfully",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "commit_sha": commit_sha,
                },
            )

            return result

        except GitHubClientError as e:
            logger.error(
                f"Failed to create branch or commit artifact: {e.message}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "error": str(e),
                },
            )
            raise ArtifactCommitError(
                message=f"Failed to commit artifact to GitHub: {e.message}",
                error_code=ErrorCode.GITHUB_API_ERROR,
                details={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "github_error": e.message,
                },
            )
        except Exception as e:
            logger.error(
                f"Unexpected error during artifact commit: {e}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "error": str(e),
                },
            )
            raise ArtifactCommitError(
                message="Failed to commit artifact to GitHub",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
                details={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                },
            )

    def create_pull_request(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        artifact_content: str,
        artifact_type: str,
        artifact_summary: str,
        branch_name: str,
    ) -> Dict[str, Any]:
        """
        Create pull request for artifact review

        Args:
            db: Database session
            feature: Feature object
            phase: Phase number (1-7)
            artifact_content: Content of the artifact
            artifact_type: Type of artifact
            artifact_summary: Summary of the artifact
            branch_name: GitHub branch name

        Returns:
            Dictionary with PR details (number, url, html_url)

        Raises:
            ArtifactCommitError: If PR creation fails
        """
        try:
            title = self._get_pr_title(feature, phase)
            description = self._get_pr_description(
                feature=feature,
                phase=phase,
                artifact_summary=artifact_summary,
                artifact_type=artifact_type,
            )

            # Get reviewers for this phase
            reviewers = self._get_reviewers_for_phase(db, phase)

            logger.info(
                f"Creating pull request",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "branch": branch_name,
                    "reviewers": reviewers,
                },
            )

            # Create PR
            pr_result = self.github_client.create_pull_request(
                title=title,
                description=description,
                head_branch=branch_name,
                base_branch="main",
                assignees=reviewers if reviewers else None,
            )

            logger.info(
                f"Pull request created successfully",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_result["number"],
                    "pr_url": pr_result["html_url"],
                },
            )

            return pr_result

        except GitHubClientError as e:
            logger.error(
                f"Failed to create pull request: {e.message}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "error": str(e),
                },
            )
            raise ArtifactCommitError(
                message=f"Failed to create pull request: {e.message}",
                error_code=ErrorCode.PR_CREATION_FAILED,
                details={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "github_error": e.message,
                },
            )
        except Exception as e:
            logger.error(
                f"Unexpected error during PR creation: {e}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "error": str(e),
                },
            )
            raise ArtifactCommitError(
                message="Failed to create pull request",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
                details={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                },
            )

    def update_pull_request_with_artifact(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        pr_number: int,
        artifact_content: str,
        artifact_type: str,
        artifact_summary: str,
        branch_name: str,
        regeneration_reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Update pull request with new artifact (for regeneration with feedback)

        Args:
            db: Database session
            feature: Feature object
            phase: Phase number (1-7)
            pr_number: PR number to update
            artifact_content: New artifact content
            artifact_type: Type of artifact
            artifact_summary: Summary of the new artifact
            branch_name: GitHub branch name
            regeneration_reason: Reason for regeneration (optional)

        Returns:
            Dictionary with updated PR details

        Raises:
            ArtifactCommitError: If update fails
        """
        try:
            file_path = self._get_artifact_file_path(feature, phase, artifact_type)
            commit_message = f"refactor({feature.name}): Regenerate Phase {phase} artifact"
            if regeneration_reason:
                commit_message += f" - {regeneration_reason}"

            logger.info(
                f"Updating pull request with new artifact",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                    "branch": branch_name,
                },
            )

            # Commit new artifact to same branch
            commit_sha = self.github_client.commit_file(
                file_path=file_path,
                content=artifact_content,
                branch_name=branch_name,
                commit_message=commit_message,
            )

            # Update PR description with new summary
            description = self._get_pr_description(
                feature=feature,
                phase=phase,
                artifact_summary=artifact_summary,
                artifact_type=artifact_type,
            )

            if regeneration_reason:
                description += f"\n\n## Regeneration Reason\n{regeneration_reason}"

            pr_result = self.github_client.update_pull_request(
                pr_number=pr_number,
                description=description,
            )

            logger.info(
                f"Pull request updated successfully",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                    "commit_sha": commit_sha,
                },
            )

            return pr_result

        except GitHubClientError as e:
            logger.error(
                f"Failed to update pull request: {e.message}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                    "error": str(e),
                },
            )
            raise ArtifactCommitError(
                message=f"Failed to update pull request: {e.message}",
                error_code=ErrorCode.GITHUB_API_ERROR,
                details={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                    "github_error": e.message,
                },
            )
        except Exception as e:
            logger.error(
                f"Unexpected error during PR update: {e}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                    "error": str(e),
                },
            )
            raise ArtifactCommitError(
                message="Failed to update pull request",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
                details={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                },
            )

    def merge_pull_request(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        pr_number: int,
    ) -> Dict[str, Any]:
        """
        Merge pull request with squash commit

        Args:
            db: Database session
            feature: Feature object
            phase: Phase number (1-7)
            pr_number: PR number to merge

        Returns:
            Dictionary with merge result

        Raises:
            ArtifactCommitError: If merge fails
        """
        try:
            phase_name = PHASE_NAMES.get(phase, f"Phase {phase}")
            commit_message = f"feat: Merge Phase {phase} ({phase_name}) artifact for {feature.name}"

            logger.info(
                f"Merging pull request",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                },
            )

            # Merge PR with squash
            merge_result = self.github_client.merge_pull_request(
                pr_number=pr_number,
                commit_message=commit_message,
                merge_method="squash",
            )

            logger.info(
                f"Pull request merged successfully",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                    "merge_sha": merge_result["sha"],
                },
            )

            return merge_result

        except GitHubClientError as e:
            logger.error(
                f"Failed to merge pull request: {e.message}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                    "error": str(e),
                },
            )
            raise ArtifactCommitError(
                message=f"Failed to merge pull request: {e.message}",
                error_code=ErrorCode.PR_MERGE_FAILED,
                details={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                    "github_error": e.message,
                },
            )
        except Exception as e:
            logger.error(
                f"Unexpected error during PR merge: {e}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                    "error": str(e),
                },
            )
            raise ArtifactCommitError(
                message="Failed to merge pull request",
                error_code=ErrorCode.INTERNAL_SERVER_ERROR,
                details={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                },
            )

    def record_pr_created_event(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        pr_number: int,
        pr_url: str,
        artifact_type: str,
        user_id: Optional[str] = None,
    ) -> None:
        """
        Record PR created event in state machine

        Args:
            db: Database session
            feature: Feature object
            phase: Phase number (1-7)
            pr_number: PR number
            pr_url: PR URL
            artifact_type: Type of artifact
            user_id: User ID (optional)
        """
        try:
            StateEventRecorder.record_event(
                db=db,
                feature_id=feature.feature_id,
                phase=phase,
                event_type="pr_created",
                user_id=user_id,
                payload={
                    "phase": phase,
                    "phase_name": PHASE_NAMES.get(phase, f"Phase {phase}"),
                    "pr_number": pr_number,
                    "pr_url": pr_url,
                    "artifact_type": artifact_type,
                },
            )

            db.commit()

            logger.info(
                f"PR created event recorded",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                },
            )

        except Exception as e:
            logger.error(
                f"Failed to record PR created event: {e}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "error": str(e),
                },
            )
            db.rollback()

    def record_pr_merged_event(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        pr_number: int,
        merge_sha: str,
        user_id: Optional[str] = None,
    ) -> None:
        """
        Record PR merged event in state machine

        Args:
            db: Database session
            feature: Feature object
            phase: Phase number (1-7)
            pr_number: PR number
            merge_sha: Merge commit SHA
            user_id: User ID (optional)
        """
        try:
            StateEventRecorder.record_event(
                db=db,
                feature_id=feature.feature_id,
                phase=phase,
                event_type="merged",
                user_id=user_id,
                payload={
                    "phase": phase,
                    "phase_name": PHASE_NAMES.get(phase, f"Phase {phase}"),
                    "pr_number": pr_number,
                    "merge_sha": merge_sha,
                },
            )

            db.commit()

            logger.info(
                f"PR merged event recorded",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "pr_number": pr_number,
                    "merge_sha": merge_sha,
                },
            )

        except Exception as e:
            logger.error(
                f"Failed to record PR merged event: {e}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "error": str(e),
                },
            )
            db.rollback()

    def send_pr_created_notification(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        pr_url: str,
        artifact_summary: str,
    ) -> None:
        """
        Send email notification when PR is created

        Args:
            db: Database session
            feature: Feature object
            phase: Phase number (1-7)
            pr_url: PR URL
            artifact_summary: Summary of the artifact
        """
        try:
            phase_name = PHASE_NAMES.get(phase, f"Phase {phase}")

            # Get reviewers for this phase
            reviewers = self._get_reviewers_for_phase(db, phase)

            if not reviewers:
                logger.warning(
                    f"No reviewers found for phase {phase}",
                    extra={"feature_id": feature.feature_id, "phase": phase},
                )
                return

            # Get reviewer emails
            reviewer_users = db.query(User).filter(
                User.github_username.in_(reviewers),
                User.is_active == True,
            ).all()

            for reviewer in reviewer_users:
                try:
                    self.email_service.send_email(
                        to_email=reviewer.email,
                        event_type="pr_created",
                        variables={
                            "feature_name": feature.name,
                            "phase_name": phase_name,
                            "reviewer_name": reviewer.github_username or "Reviewer",
                            "pr_link": pr_url,
                            "artifact_summary": artifact_summary,
                        },
                    )

                    logger.info(
                        f"PR created notification sent",
                        extra={
                            "feature_id": feature.feature_id,
                            "phase": phase,
                            "reviewer_email": reviewer.email,
                        },
                    )

                except Exception as e:
                    logger.warning(
                        f"Failed to send PR created notification: {e}",
                        extra={
                            "feature_id": feature.feature_id,
                            "phase": phase,
                            "reviewer_email": reviewer.email,
                            "error": str(e),
                        },
                    )

        except Exception as e:
            logger.error(
                f"Failed to send PR created notifications: {e}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "error": str(e),
                },
            )

    def send_pr_merged_notification(
        self,
        db: Session,
        feature: Feature,
        phase: int,
    ) -> None:
        """
        Send email notification when PR is merged

        Args:
            db: Database session
            feature: Feature object
            phase: Phase number (1-7)
        """
        try:
            phase_name = PHASE_NAMES.get(phase, f"Phase {phase}")

            # Get feature owner
            owner = db.query(User).filter(User.user_id == feature.owner_id).first()

            if not owner or not owner.email:
                logger.warning(
                    f"Feature owner not found or has no email",
                    extra={"feature_id": feature.feature_id},
                )
                return

            self.email_service.send_email(
                to_email=owner.email,
                event_type="phase_approved",
                variables={
                    "feature_name": feature.name,
                    "phase_name": phase_name,
                    "next_phase": PHASE_NAMES.get(phase + 1, "Completion") if phase < 7 else "Completion",
                },
            )

            logger.info(
                f"PR merged notification sent",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "owner_email": owner.email,
                },
            )

        except Exception as e:
            logger.error(
                f"Failed to send PR merged notification: {e}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "error": str(e),
                },
            )

    def send_pr_merge_failed_notification(
        self,
        db: Session,
        feature: Feature,
        phase: int,
        error_message: str,
    ) -> None:
        """
        Send email notification when PR merge fails

        Args:
            db: Database session
            feature: Feature object
            phase: Phase number (1-7)
            error_message: Error message describing the failure
        """
        try:
            phase_name = PHASE_NAMES.get(phase, f"Phase {phase}")

            # Get feature owner
            owner = db.query(User).filter(User.user_id == feature.owner_id).first()

            if not owner or not owner.email:
                logger.warning(
                    f"Feature owner not found or has no email",
                    extra={"feature_id": feature.feature_id},
                )
                return

            ui_base_url = getattr(self.settings.app, "ui_base_url", "http://localhost:3000")
            self.email_service.send_email(
                to_email=owner.email,
                event_type="merge_failed",
                variables={
                    "feature_name": feature.name,
                    "phase_name": phase_name,
                    "error_message": error_message,
                    "feature_link": f"{ui_base_url}/features/{feature.feature_id}",
                },
            )

            logger.info(
                f"PR merge failed notification sent",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "owner_email": owner.email,
                },
            )

        except Exception as e:
            logger.error(
                f"Failed to send PR merge failed notification: {e}",
                extra={
                    "feature_id": feature.feature_id,
                    "phase": phase,
                    "error": str(e),
                },
            )


# Global service instance
_artifact_commit_service: Optional[ArtifactCommitService] = None


def get_artifact_commit_service() -> ArtifactCommitService:
    """Get or create the global artifact commit service instance"""
    global _artifact_commit_service
    if _artifact_commit_service is None:
        _artifact_commit_service = ArtifactCommitService()
    return _artifact_commit_service


def reset_artifact_commit_service() -> None:
    """Reset the global artifact commit service instance (for testing)"""
    global _artifact_commit_service
    _artifact_commit_service = None
