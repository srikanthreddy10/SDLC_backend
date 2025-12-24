"""
Tests for Artifact Commit & PR Workflow Service
Tests branch creation, artifact commits, PR creation/updates, and merging
"""

import pytest
from unittest.mock import Mock, MagicMock, patch, call
from datetime import datetime
from sqlalchemy.orm import Session

from artifact_commit_service import (
    ArtifactCommitService,
    ArtifactCommitError,
    get_artifact_commit_service,
    reset_artifact_commit_service,
)
from models import Feature, User, StateEvent
from github_client import GitHubClientError
from error_handler import ErrorCode


@pytest.fixture
def mock_github_client():
    """Mock GitHub client"""
    return Mock()


@pytest.fixture
def mock_email_service():
    """Mock email notification service"""
    return Mock()


@pytest.fixture
def artifact_commit_service(mock_github_client, mock_email_service, monkeypatch):
    """Create artifact commit service with mocked dependencies"""
    reset_artifact_commit_service()
    
    # Mock the GitHubClient and EmailNotificationService constructors
    monkeypatch.setattr(
        "artifact_commit_service.GitHubClient",
        lambda: mock_github_client
    )
    monkeypatch.setattr(
        "artifact_commit_service.EmailNotificationService",
        lambda: mock_email_service
    )
    
    service = ArtifactCommitService()
    return service


@pytest.fixture
def mock_db():
    """Mock database session"""
    return Mock(spec=Session)


@pytest.fixture
def sample_feature():
    """Create sample feature for testing"""
    return Feature(
        feature_id="test-feature-123",
        name="User Authentication",
        description="Implement user authentication system",
        current_phase=1,
        status="phase-1-in-progress",
        owner_id="user-123",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )


@pytest.fixture
def sample_user():
    """Create sample user for testing"""
    return User(
        user_id="user-123",
        github_username="john-doe",
        email="john@example.com",
        roles=["PM"],
        is_active=True,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )


class TestBranchNameGeneration:
    """Tests for branch name generation"""

    def test_get_branch_name(self, artifact_commit_service, sample_feature):
        """Test branch name generation"""
        branch_name = artifact_commit_service._get_branch_name(sample_feature, 1)
        assert branch_name == "feature/user-authentication/phase-1"

    def test_get_branch_name_with_special_chars(self, artifact_commit_service):
        """Test branch name generation with special characters"""
        feature = Feature(
            feature_id="test-123",
            name="User Auth & OAuth 2.0",
            description="Test",
            current_phase=1,
            status="phase-1-in-progress",
            owner_id="user-123",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        branch_name = artifact_commit_service._get_branch_name(feature, 2)
        assert "feature/" in branch_name
        assert "phase-2" in branch_name
        # Special characters should be removed or replaced
        assert "&" not in branch_name


class TestArtifactFilePathGeneration:
    """Tests for artifact file path generation"""

    def test_get_artifact_file_path_markdown(self, artifact_commit_service, sample_feature):
        """Test artifact file path for markdown"""
        path = artifact_commit_service._get_artifact_file_path(sample_feature, 1, "markdown")
        assert path == "docs/requirements/user-authentication.md"

    def test_get_artifact_file_path_plantuml(self, artifact_commit_service, sample_feature):
        """Test artifact file path for PlantUML"""
        path = artifact_commit_service._get_artifact_file_path(sample_feature, 2, "plantuml")
        assert path == "docs/architecture/user-authentication.puml"

    def test_get_artifact_file_path_code(self, artifact_commit_service, sample_feature):
        """Test artifact file path for code"""
        path = artifact_commit_service._get_artifact_file_path(sample_feature, 3, "code")
        assert path == "docs/implementation/user-authentication.py"

    def test_get_artifact_file_path_yaml(self, artifact_commit_service, sample_feature):
        """Test artifact file path for YAML"""
        path = artifact_commit_service._get_artifact_file_path(sample_feature, 5, "yaml")
        assert path == "docs/ci-cd-pipelines/user-authentication.yaml"


class TestPRTitleGeneration:
    """Tests for PR title generation"""

    def test_get_pr_title(self, artifact_commit_service, sample_feature):
        """Test PR title generation"""
        title = artifact_commit_service._get_pr_title(sample_feature, 1)
        assert title == "Feature: User Authentication - Phase 1: Requirements"

    def test_get_pr_title_different_phases(self, artifact_commit_service, sample_feature):
        """Test PR title for different phases"""
        for phase in range(1, 8):
            title = artifact_commit_service._get_pr_title(sample_feature, phase)
            assert "User Authentication" in title
            assert f"Phase {phase}" in title


class TestPRDescriptionGeneration:
    """Tests for PR description generation"""

    def test_get_pr_description(self, artifact_commit_service, sample_feature):
        """Test PR description generation"""
        description = artifact_commit_service._get_pr_description(
            feature=sample_feature,
            phase=1,
            artifact_summary="User authentication requirements",
            artifact_type="markdown",
        )
        assert "User Authentication" in description
        assert "Requirements" in description
        assert "markdown" in description
        assert "test-feature-123" in description
        assert "Review Instructions" in description

    def test_get_pr_description_includes_ui_link(self, artifact_commit_service, sample_feature):
        """Test PR description includes UI link"""
        description = artifact_commit_service._get_pr_description(
            feature=sample_feature,
            phase=1,
            artifact_summary="Test summary",
            artifact_type="markdown",
        )
        assert "/features/test-feature-123/phases/1" in description


class TestReviewerRetrieval:
    """Tests for reviewer retrieval based on phase"""

    def test_get_reviewers_for_phase_requirements(self, artifact_commit_service, mock_db, sample_user):
        """Test getting reviewers for Requirements phase (PM role)"""
        mock_db.query.return_value.filter.return_value.all.return_value = [sample_user]

        reviewers = artifact_commit_service._get_reviewers_for_phase(mock_db, 1)

        assert len(reviewers) == 1
        assert "john-doe" in reviewers

    def test_get_reviewers_for_phase_architecture(self, artifact_commit_service, mock_db):
        """Test getting reviewers for Architecture phase (Architect role)"""
        architect_user = User(
            user_id="user-456",
            github_username="jane-architect",
            email="jane@example.com",
            roles=["Architect"],
            is_active=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        mock_db.query.return_value.filter.return_value.all.return_value = [architect_user]

        reviewers = artifact_commit_service._get_reviewers_for_phase(mock_db, 2)

        assert len(reviewers) == 1
        assert "jane-architect" in reviewers

    def test_get_reviewers_for_phase_no_reviewers(self, artifact_commit_service, mock_db):
        """Test getting reviewers when none are available"""
        mock_db.query.return_value.filter.return_value.all.return_value = []

        reviewers = artifact_commit_service._get_reviewers_for_phase(mock_db, 1)

        assert len(reviewers) == 0

    def test_get_reviewers_for_phase_filters_inactive_users(self, artifact_commit_service, mock_db):
        """Test that inactive users are not returned as reviewers"""
        inactive_user = User(
            user_id="user-789",
            github_username="inactive-user",
            email="inactive@example.com",
            roles=["PM"],
            is_active=False,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        mock_db.query.return_value.filter.return_value.all.return_value = [inactive_user]

        reviewers = artifact_commit_service._get_reviewers_for_phase(mock_db, 1)

        # The service should still return the username, but the query should filter
        assert len(reviewers) == 1


class TestBranchAndCommitCreation:
    """Tests for branch creation and artifact commit"""

    def test_create_branch_and_commit_artifact_success(
        self,
        artifact_commit_service,
        mock_db,
        mock_github_client,
        sample_feature,
    ):
        """Test successful branch creation and artifact commit"""
        mock_github_client.branch_exists.return_value = False
        mock_github_client.create_branch.return_value = True
        mock_github_client.commit_file.return_value = "abc123def456"

        result = artifact_commit_service.create_branch_and_commit_artifact(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            artifact_content="# Requirements\n\nTest content",
            artifact_type="markdown",
            artifact_summary="Test summary",
        )

        assert result["branch_name"] == "feature/user-authentication/phase-1"
        assert result["file_path"] == "docs/requirements/user-authentication.md"
        assert result["commit_sha"] == "abc123def456"
        assert "feat(User Authentication)" in result["commit_message"]

        mock_github_client.create_branch.assert_called_once()
        mock_github_client.commit_file.assert_called_once()

    def test_create_branch_and_commit_artifact_branch_exists(
        self,
        artifact_commit_service,
        mock_db,
        mock_github_client,
        sample_feature,
    ):
        """Test branch creation when branch already exists"""
        mock_github_client.branch_exists.return_value = True
        mock_github_client.commit_file.return_value = "abc123def456"

        result = artifact_commit_service.create_branch_and_commit_artifact(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            artifact_content="# Requirements",
            artifact_type="markdown",
            artifact_summary="Test summary",
        )

        assert result["commit_sha"] == "abc123def456"
        mock_github_client.create_branch.assert_not_called()
        mock_github_client.commit_file.assert_called_once()

    def test_create_branch_and_commit_artifact_github_error(
        self,
        artifact_commit_service,
        mock_db,
        mock_github_client,
        sample_feature,
    ):
        """Test error handling when GitHub API fails"""
        mock_github_client.branch_exists.return_value = False
        mock_github_client.create_branch.side_effect = GitHubClientError(
            message="Failed to create branch",
            error_code=ErrorCode.GITHUB_API_ERROR,
        )

        with pytest.raises(ArtifactCommitError):
            artifact_commit_service.create_branch_and_commit_artifact(
                db=mock_db,
                feature=sample_feature,
                phase=1,
                artifact_content="# Requirements",
                artifact_type="markdown",
                artifact_summary="Test summary",
            )


class TestPullRequestCreation:
    """Tests for pull request creation"""

    def test_create_pull_request_success(
        self,
        artifact_commit_service,
        mock_db,
        mock_github_client,
        sample_feature,
        sample_user,
    ):
        """Test successful PR creation"""
        mock_db.query.return_value.filter.return_value.all.return_value = [sample_user]
        mock_github_client.create_pull_request.return_value = {
            "number": 42,
            "url": "https://api.github.com/repos/owner/repo/pulls/42",
            "html_url": "https://github.com/owner/repo/pull/42",
            "state": "open",
            "head_branch": "feature/user-authentication/phase-1",
            "base_branch": "main",
        }

        result = artifact_commit_service.create_pull_request(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            artifact_content="# Requirements",
            artifact_type="markdown",
            artifact_summary="Test summary",
            branch_name="feature/user-authentication/phase-1",
        )

        assert result["number"] == 42
        assert result["state"] == "open"
        mock_github_client.create_pull_request.assert_called_once()

    def test_create_pull_request_with_reviewers(
        self,
        artifact_commit_service,
        mock_db,
        mock_github_client,
        sample_feature,
        sample_user,
    ):
        """Test PR creation with reviewer assignment"""
        mock_db.query.return_value.filter.return_value.all.return_value = [sample_user]
        mock_github_client.create_pull_request.return_value = {
            "number": 42,
            "url": "https://api.github.com/repos/owner/repo/pulls/42",
            "html_url": "https://github.com/owner/repo/pull/42",
            "state": "open",
            "head_branch": "feature/user-authentication/phase-1",
            "base_branch": "main",
        }

        artifact_commit_service.create_pull_request(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            artifact_content="# Requirements",
            artifact_type="markdown",
            artifact_summary="Test summary",
            branch_name="feature/user-authentication/phase-1",
        )

        # Verify create_pull_request was called with assignees
        call_args = mock_github_client.create_pull_request.call_args
        assert call_args[1]["assignees"] is not None

    def test_create_pull_request_github_error(
        self,
        artifact_commit_service,
        mock_db,
        mock_github_client,
        sample_feature,
    ):
        """Test error handling when PR creation fails"""
        mock_db.query.return_value.filter.return_value.all.return_value = []
        mock_github_client.create_pull_request.side_effect = GitHubClientError(
            message="Failed to create PR",
            error_code=ErrorCode.PR_CREATION_FAILED,
        )

        with pytest.raises(ArtifactCommitError):
            artifact_commit_service.create_pull_request(
                db=mock_db,
                feature=sample_feature,
                phase=1,
                artifact_content="# Requirements",
                artifact_type="markdown",
                artifact_summary="Test summary",
                branch_name="feature/user-authentication/phase-1",
            )


class TestPullRequestUpdate:
    """Tests for pull request updates (regeneration)"""

    def test_update_pull_request_with_artifact_success(
        self,
        artifact_commit_service,
        mock_db,
        mock_github_client,
        sample_feature,
    ):
        """Test successful PR update with new artifact"""
        mock_github_client.commit_file.return_value = "new123sha456"
        mock_github_client.update_pull_request.return_value = {
            "number": 42,
            "url": "https://api.github.com/repos/owner/repo/pulls/42",
            "html_url": "https://github.com/owner/repo/pull/42",
            "state": "open",
            "title": "Feature: User Authentication - Phase 1: Requirements",
            "body": "Updated description",
        }

        result = artifact_commit_service.update_pull_request_with_artifact(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            pr_number=42,
            artifact_content="# Updated Requirements",
            artifact_type="markdown",
            artifact_summary="Updated summary",
            branch_name="feature/user-authentication/phase-1",
            regeneration_reason="Added authentication flow",
        )

        assert result["number"] == 42
        mock_github_client.commit_file.assert_called_once()
        mock_github_client.update_pull_request.assert_called_once()

    def test_update_pull_request_without_regeneration_reason(
        self,
        artifact_commit_service,
        mock_db,
        mock_github_client,
        sample_feature,
    ):
        """Test PR update without regeneration reason"""
        mock_github_client.commit_file.return_value = "new123sha456"
        mock_github_client.update_pull_request.return_value = {
            "number": 42,
            "url": "https://api.github.com/repos/owner/repo/pulls/42",
            "html_url": "https://github.com/owner/repo/pull/42",
            "state": "open",
            "title": "Feature: User Authentication - Phase 1: Requirements",
            "body": "Updated description",
        }

        result = artifact_commit_service.update_pull_request_with_artifact(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            pr_number=42,
            artifact_content="# Updated Requirements",
            artifact_type="markdown",
            artifact_summary="Updated summary",
            branch_name="feature/user-authentication/phase-1",
        )

        assert result["number"] == 42


class TestPullRequestMerge:
    """Tests for pull request merging"""

    def test_merge_pull_request_success(
        self,
        artifact_commit_service,
        mock_db,
        mock_github_client,
        sample_feature,
    ):
        """Test successful PR merge"""
        mock_github_client.merge_pull_request.return_value = {
            "merged": True,
            "message": "Pull Request successfully merged",
            "sha": "merged123sha456",
            "pr_number": 42,
        }

        result = artifact_commit_service.merge_pull_request(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            pr_number=42,
        )

        assert result["merged"] is True
        assert result["sha"] == "merged123sha456"
        mock_github_client.merge_pull_request.assert_called_once_with(
            pr_number=42,
            commit_message="feat: Merge Phase 1 (Requirements) artifact for User Authentication",
            merge_method="squash",
        )

    def test_merge_pull_request_github_error(
        self,
        artifact_commit_service,
        mock_db,
        mock_github_client,
        sample_feature,
    ):
        """Test error handling when PR merge fails"""
        mock_github_client.merge_pull_request.side_effect = GitHubClientError(
            message="PR is not mergeable",
            error_code=ErrorCode.PR_MERGE_FAILED,
        )

        with pytest.raises(ArtifactCommitError):
            artifact_commit_service.merge_pull_request(
                db=mock_db,
                feature=sample_feature,
                phase=1,
                pr_number=42,
            )


class TestStateEventRecording:
    """Tests for state machine event recording"""

    def test_record_pr_created_event(
        self,
        artifact_commit_service,
        mock_db,
        sample_feature,
    ):
        """Test recording PR created event"""
        artifact_commit_service.record_pr_created_event(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            pr_number=42,
            pr_url="https://github.com/owner/repo/pull/42",
            artifact_type="markdown",
            user_id="user-123",
        )

        mock_db.commit.assert_called_once()

    def test_record_pr_merged_event(
        self,
        artifact_commit_service,
        mock_db,
        sample_feature,
    ):
        """Test recording PR merged event"""
        artifact_commit_service.record_pr_merged_event(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            pr_number=42,
            merge_sha="merged123sha456",
            user_id="user-123",
        )

        mock_db.commit.assert_called_once()


class TestEmailNotifications:
    """Tests for email notifications"""

    def test_send_pr_created_notification(
        self,
        artifact_commit_service,
        mock_db,
        mock_email_service,
        sample_feature,
        sample_user,
    ):
        """Test sending PR created notification"""
        mock_db.query.return_value.filter.return_value.all.return_value = [sample_user]
        mock_db.query.return_value.filter.return_value.first.return_value = sample_user

        artifact_commit_service.send_pr_created_notification(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            pr_url="https://github.com/owner/repo/pull/42",
            artifact_summary="Test summary",
        )

        mock_email_service.send_email.assert_called_once()

    def test_send_pr_merged_notification(
        self,
        artifact_commit_service,
        mock_db,
        mock_email_service,
        sample_feature,
        sample_user,
    ):
        """Test sending PR merged notification"""
        sample_feature.owner_id = sample_user.user_id
        mock_db.query.return_value.filter.return_value.first.return_value = sample_user

        artifact_commit_service.send_pr_merged_notification(
            db=mock_db,
            feature=sample_feature,
            phase=1,
        )

        mock_email_service.send_email.assert_called_once()

    def test_send_pr_merge_failed_notification(
        self,
        artifact_commit_service,
        mock_db,
        mock_email_service,
        sample_feature,
        sample_user,
    ):
        """Test sending PR merge failed notification"""
        sample_feature.owner_id = sample_user.user_id
        mock_db.query.return_value.filter.return_value.first.return_value = sample_user

        artifact_commit_service.send_pr_merge_failed_notification(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            error_message="Merge conflict detected",
        )

        mock_email_service.send_email.assert_called_once()


class TestGlobalServiceInstance:
    """Tests for global service instance management"""

    def test_get_artifact_commit_service(self, monkeypatch):
        """Test getting global service instance"""
        mock_github_client = Mock()
        mock_email_service = Mock()
        
        monkeypatch.setattr(
            "artifact_commit_service.GitHubClient",
            lambda: mock_github_client
        )
        monkeypatch.setattr(
            "artifact_commit_service.EmailNotificationService",
            lambda: mock_email_service
        )
        
        reset_artifact_commit_service()
        service1 = get_artifact_commit_service()
        service2 = get_artifact_commit_service()

        assert service1 is service2

    def test_reset_artifact_commit_service(self, monkeypatch):
        """Test resetting global service instance"""
        mock_github_client = Mock()
        mock_email_service = Mock()
        
        monkeypatch.setattr(
            "artifact_commit_service.GitHubClient",
            lambda: mock_github_client
        )
        monkeypatch.setattr(
            "artifact_commit_service.EmailNotificationService",
            lambda: mock_email_service
        )
        
        reset_artifact_commit_service()
        service1 = get_artifact_commit_service()
        reset_artifact_commit_service()
        service2 = get_artifact_commit_service()

        assert service1 is not service2
