"""
Tests for GitHub API client
Tests branch creation, PR operations, and commit functionality
"""

import pytest
from unittest.mock import Mock, MagicMock, patch, call
from github.GithubException import GithubException as GithubAPIException

from github_client import (
    GitHubClient,
    GitHubClientError,
    get_github_client,
    reset_github_client,
)
from error_handler import ErrorCode


@pytest.fixture
def mock_github_settings():
    """Mock GitHub settings"""
    settings = Mock()
    settings.token = "test-token"
    settings.owner = "test-owner"
    settings.repo = "test-repo"
    return settings


@pytest.fixture
def mock_app_settings():
    """Mock app settings"""
    settings = Mock()
    settings.development_mode = False
    return settings


@pytest.fixture
def mock_config(mock_github_settings, mock_app_settings):
    """Mock config"""
    config = Mock()
    config.github = mock_github_settings
    config.app = mock_app_settings
    return config


@pytest.fixture
def github_client(mock_config):
    """Create GitHub client with mocked config"""
    with patch("github_client.get_settings", return_value=mock_config):
        with patch("github_client.Github") as mock_github:
            mock_user = Mock()
            mock_repo = Mock()
            mock_github.return_value.get_user.return_value = mock_user
            mock_user.get_repo.return_value = mock_repo

            client = GitHubClient()
            client.repo = mock_repo
            return client


class TestGitHubClientInitialization:
    """Test GitHub client initialization"""

    def test_init_success(self, mock_config):
        """Test successful initialization"""
        with patch("github_client.get_settings", return_value=mock_config):
            with patch("github_client.Github") as mock_github:
                mock_user = Mock()
                mock_repo = Mock()
                mock_github.return_value.get_user.return_value = mock_user
                mock_user.get_repo.return_value = mock_repo

                client = GitHubClient()

                assert client.settings.token == "test-token"
                assert client.settings.owner == "test-owner"
                assert client.settings.repo == "test-repo"

    def test_init_missing_token(self, mock_config):
        """Test initialization with missing token"""
        mock_config.github.token = ""

        with patch("github_client.get_settings", return_value=mock_config):
            with pytest.raises(GitHubClientError) as exc_info:
                GitHubClient()

            assert exc_info.value.error_code == ErrorCode.MISSING_CONFIGURATION

    def test_init_missing_owner_or_repo(self, mock_config):
        """Test initialization with missing owner or repo"""
        mock_config.github.owner = ""

        with patch("github_client.get_settings", return_value=mock_config):
            with pytest.raises(GitHubClientError) as exc_info:
                GitHubClient()

            assert exc_info.value.error_code == ErrorCode.MISSING_CONFIGURATION

    def test_init_authentication_error(self, mock_config):
        """Test initialization with authentication error"""
        with patch("github_client.get_settings", return_value=mock_config):
            with patch("github_client.Github") as mock_github:
                mock_github.return_value.get_user.side_effect = GithubAPIException(
                    401, {"message": "Bad credentials"}
                )

                with pytest.raises(GitHubClientError) as exc_info:
                    GitHubClient()

                assert exc_info.value.error_code == ErrorCode.GITHUB_AUTHENTICATION_ERROR


class TestBranchOperations:
    """Test branch creation and deletion"""

    def test_create_branch_success(self, github_client):
        """Test successful branch creation"""
        mock_ref = Mock()
        mock_ref.object.sha = "abc123"
        github_client.repo.get_git_ref.return_value = mock_ref

        result = github_client.create_branch("feature/test", "main")

        assert result is True
        github_client.repo.get_git_ref.assert_called_with("heads/main")
        github_client.repo.create_git_ref.assert_called_with(
            ref="refs/heads/feature/test", sha="abc123"
        )

    def test_create_branch_failure(self, github_client):
        """Test branch creation failure"""
        github_client.repo.get_git_ref.side_effect = GithubAPIException(
            404, {"message": "Not Found"}
        )

        with pytest.raises(GitHubClientError) as exc_info:
            github_client.create_branch("feature/test", "main")

        assert exc_info.value.error_code == ErrorCode.GITHUB_API_ERROR

    def test_delete_branch_success(self, github_client):
        """Test successful branch deletion"""
        mock_ref = Mock()
        github_client.repo.get_git_ref.return_value = mock_ref

        result = github_client.delete_branch("feature/test")

        assert result is True
        github_client.repo.get_git_ref.assert_called_with("heads/feature/test")
        mock_ref.delete.assert_called_once()

    def test_delete_branch_failure(self, github_client):
        """Test branch deletion failure"""
        github_client.repo.get_git_ref.side_effect = GithubAPIException(
            404, {"message": "Not Found"}
        )

        with pytest.raises(GitHubClientError) as exc_info:
            github_client.delete_branch("feature/test")

        assert exc_info.value.error_code == ErrorCode.GITHUB_API_ERROR

    def test_branch_exists_true(self, github_client):
        """Test branch exists check - branch exists"""
        mock_ref = Mock()
        github_client.repo.get_git_ref.return_value = mock_ref

        result = github_client.branch_exists("feature/test")

        assert result is True

    def test_branch_exists_false(self, github_client):
        """Test branch exists check - branch does not exist"""
        github_client.repo.get_git_ref.side_effect = GithubAPIException(
            404, {"message": "Not Found"}
        )

        result = github_client.branch_exists("feature/test")

        assert result is False


class TestCommitOperations:
    """Test file commit operations"""

    def test_commit_file_new_file(self, github_client):
        """Test committing a new file"""
        github_client.repo.get_contents.side_effect = GithubAPIException(
            404, {"message": "Not Found"}
        )
        mock_commit = Mock()
        mock_commit.sha = "def456"
        mock_result = {"commit": mock_commit}
        github_client.repo.create_file.return_value = mock_result

        result = github_client.commit_file(
            "docs/requirements.md",
            "# Requirements",
            "feature/test",
            "Add requirements",
        )

        assert result == "def456"
        github_client.repo.create_file.assert_called_once()

    def test_commit_file_update_existing(self, github_client):
        """Test updating an existing file"""
        mock_file = Mock()
        mock_file.sha = "existing-sha"
        github_client.repo.get_contents.return_value = mock_file

        mock_commit = Mock()
        mock_commit.sha = "new-sha"
        mock_result = {"commit": mock_commit}
        github_client.repo.update_file.return_value = mock_result

        result = github_client.commit_file(
            "docs/requirements.md",
            "# Updated Requirements",
            "feature/test",
            "Update requirements",
        )

        assert result == "new-sha"
        github_client.repo.update_file.assert_called_once()

    def test_commit_file_failure(self, github_client):
        """Test commit file failure"""
        github_client.repo.get_contents.side_effect = GithubAPIException(
            500, {"message": "Server Error"}
        )
        github_client.repo.create_file.side_effect = GithubAPIException(
            500, {"message": "Server Error"}
        )

        with pytest.raises(GitHubClientError) as exc_info:
            github_client.commit_file(
                "docs/requirements.md",
                "# Requirements",
                "feature/test",
                "Add requirements",
            )

        assert exc_info.value.error_code == ErrorCode.GITHUB_API_ERROR


class TestPullRequestOperations:
    """Test pull request operations"""

    def test_create_pull_request_success(self, github_client):
        """Test successful PR creation"""
        mock_pr = Mock()
        mock_pr.number = 123
        mock_pr.url = "https://api.github.com/repos/owner/repo/pulls/123"
        mock_pr.html_url = "https://github.com/owner/repo/pull/123"
        mock_pr.state = "open"
        mock_pr.head.ref = "feature/test"
        mock_pr.base.ref = "main"
        github_client.repo.create_pull.return_value = mock_pr

        result = github_client.create_pull_request(
            "Feature: Test",
            "This is a test PR",
            "feature/test",
            "main",
        )

        assert result["number"] == 123
        assert result["state"] == "open"
        github_client.repo.create_pull.assert_called_once()

    def test_create_pull_request_with_assignees(self, github_client):
        """Test PR creation with assignees"""
        mock_pr = Mock()
        mock_pr.number = 123
        mock_pr.url = "https://api.github.com/repos/owner/repo/pulls/123"
        mock_pr.html_url = "https://github.com/owner/repo/pull/123"
        mock_pr.state = "open"
        mock_pr.head.ref = "feature/test"
        mock_pr.base.ref = "main"
        github_client.repo.create_pull.return_value = mock_pr

        result = github_client.create_pull_request(
            "Feature: Test",
            "This is a test PR",
            "feature/test",
            "main",
            assignees=["user1", "user2"],
        )

        assert result["number"] == 123
        mock_pr.add_to_assignees.assert_called_once_with("user1", "user2")

    def test_create_pull_request_failure(self, github_client):
        """Test PR creation failure"""
        github_client.repo.create_pull.side_effect = GithubAPIException(
            422, {"message": "Validation Failed"}
        )

        with pytest.raises(GitHubClientError) as exc_info:
            github_client.create_pull_request(
                "Feature: Test",
                "This is a test PR",
                "feature/test",
                "main",
            )

        assert exc_info.value.error_code == ErrorCode.PR_CREATION_FAILED

    def test_update_pull_request_success(self, github_client):
        """Test successful PR update"""
        mock_pr = Mock()
        mock_pr.number = 123
        mock_pr.url = "https://api.github.com/repos/owner/repo/pulls/123"
        mock_pr.html_url = "https://github.com/owner/repo/pull/123"
        mock_pr.state = "open"
        mock_pr.title = "Updated Title"
        mock_pr.body = "Updated description"
        github_client.repo.get_pull.return_value = mock_pr

        result = github_client.update_pull_request(
            123, title="Updated Title", description="Updated description"
        )

        assert result["number"] == 123
        assert result["title"] == "Updated Title"
        mock_pr.edit.assert_called()

    def test_update_pull_request_failure(self, github_client):
        """Test PR update failure"""
        github_client.repo.get_pull.side_effect = GithubAPIException(404, {"message": "Not Found"})

        with pytest.raises(GitHubClientError) as exc_info:
            github_client.update_pull_request(999, title="Updated Title")

        assert exc_info.value.error_code == ErrorCode.GITHUB_API_ERROR

    def test_merge_pull_request_success(self, github_client):
        """Test successful PR merge"""
        mock_pr = Mock()
        mock_pr.number = 123
        mock_pr.mergeable = True
        mock_pr.mergeable_state = "clean"
        mock_merge_result = Mock()
        mock_merge_result.merged = True
        mock_merge_result.message = "Pull Request successfully merged"
        mock_merge_result.sha = "merged-sha"
        mock_pr.merge.return_value = mock_merge_result
        github_client.repo.get_pull.return_value = mock_pr

        result = github_client.merge_pull_request(123)

        assert result["merged"] is True
        assert result["sha"] == "merged-sha"
        mock_pr.merge.assert_called_once()

    def test_merge_pull_request_not_mergeable(self, github_client):
        """Test PR merge when not mergeable"""
        mock_pr = Mock()
        mock_pr.number = 123
        mock_pr.mergeable = False
        mock_pr.mergeable_state = "dirty"
        github_client.repo.get_pull.return_value = mock_pr

        with pytest.raises(GitHubClientError) as exc_info:
            github_client.merge_pull_request(123)

        assert exc_info.value.error_code == ErrorCode.PR_MERGE_FAILED

    def test_merge_pull_request_failure(self, github_client):
        """Test PR merge failure"""
        mock_pr = Mock()
        mock_pr.number = 123
        mock_pr.mergeable = True
        mock_pr.merge.side_effect = GithubAPIException(405, {"message": "Method Not Allowed"})
        github_client.repo.get_pull.return_value = mock_pr

        with pytest.raises(GitHubClientError) as exc_info:
            github_client.merge_pull_request(123)

        assert exc_info.value.error_code == ErrorCode.PR_MERGE_FAILED

    def test_get_pull_request_success(self, github_client):
        """Test getting PR details"""
        mock_pr = Mock()
        mock_pr.number = 123
        mock_pr.title = "Feature: Test"
        mock_pr.body = "Test PR"
        mock_pr.state = "open"
        mock_pr.url = "https://api.github.com/repos/owner/repo/pulls/123"
        mock_pr.html_url = "https://github.com/owner/repo/pull/123"
        mock_pr.head.ref = "feature/test"
        mock_pr.base.ref = "main"
        mock_pr.mergeable = True
        mock_pr.mergeable_state = "clean"
        mock_pr.created_at.isoformat.return_value = "2024-01-01T00:00:00"
        mock_pr.updated_at.isoformat.return_value = "2024-01-01T00:00:00"
        github_client.repo.get_pull.return_value = mock_pr

        result = github_client.get_pull_request(123)

        assert result["number"] == 123
        assert result["title"] == "Feature: Test"
        assert result["state"] == "open"

    def test_get_pull_request_failure(self, github_client):
        """Test getting PR details failure"""
        github_client.repo.get_pull.side_effect = GithubAPIException(404, {"message": "Not Found"})

        with pytest.raises(GitHubClientError) as exc_info:
            github_client.get_pull_request(999)

        assert exc_info.value.error_code == ErrorCode.GITHUB_API_ERROR


class TestCommentOperations:
    """Test PR comment operations"""

    def test_add_comment_to_pr_success(self, github_client):
        """Test adding comment to PR"""
        mock_pr = Mock()
        mock_comment = Mock()
        mock_comment.id = 456
        mock_comment.body = "This is a comment"
        mock_comment.created_at.isoformat.return_value = "2024-01-01T00:00:00"
        mock_comment.user.login = "test-user"
        mock_pr.create_issue_comment.return_value = mock_comment
        github_client.repo.get_pull.return_value = mock_pr

        result = github_client.add_comment_to_pr(123, "This is a comment")

        assert result["id"] == 456
        assert result["body"] == "This is a comment"
        mock_pr.create_issue_comment.assert_called_once_with("This is a comment")

    def test_add_comment_to_pr_failure(self, github_client):
        """Test adding comment to PR failure"""
        github_client.repo.get_pull.side_effect = GithubAPIException(404, {"message": "Not Found"})

        with pytest.raises(GitHubClientError) as exc_info:
            github_client.add_comment_to_pr(999, "This is a comment")

        assert exc_info.value.error_code == ErrorCode.GITHUB_API_ERROR


class TestForcePush:
    """Test force push operations"""

    def test_force_push_branch_success(self, github_client):
        """Test successful force push"""
        mock_ref = Mock()
        github_client.repo.get_git_ref.return_value = mock_ref

        result = github_client.force_push_branch("feature/test", "new-sha")

        assert result is True
        mock_ref.edit.assert_called_once_with(sha="new-sha", force=True)

    def test_force_push_branch_failure(self, github_client):
        """Test force push failure"""
        github_client.repo.get_git_ref.side_effect = GithubAPIException(
            404, {"message": "Not Found"}
        )

        with pytest.raises(GitHubClientError) as exc_info:
            github_client.force_push_branch("feature/test", "new-sha")

        assert exc_info.value.error_code == ErrorCode.GITHUB_API_ERROR


class TestFileOperations:
    """Test file retrieval operations"""

    def test_get_file_content_success(self, github_client):
        """Test getting file content"""
        mock_file = Mock()
        mock_file.decoded_content = b"# Requirements"
        github_client.repo.get_contents.return_value = mock_file

        result = github_client.get_file_content("docs/requirements.md", "main")

        assert result == "# Requirements"
        github_client.repo.get_contents.assert_called_with("docs/requirements.md", ref="main")

    def test_get_file_content_failure(self, github_client):
        """Test getting file content failure"""
        github_client.repo.get_contents.side_effect = GithubAPIException(
            404, {"message": "Not Found"}
        )

        with pytest.raises(GitHubClientError) as exc_info:
            github_client.get_file_content("docs/requirements.md", "main")

        assert exc_info.value.error_code == ErrorCode.GITHUB_API_ERROR


class TestHealthCheck:
    """Test health check operations"""

    def test_health_check_success(self, github_client):
        """Test successful health check"""
        mock_user = Mock()
        mock_user.login = "test-user"
        github_client.client.get_user.return_value = mock_user

        result = github_client.health_check()

        assert result is True

    def test_health_check_failure(self, github_client):
        """Test health check failure"""
        github_client.client.get_user.side_effect = GithubAPIException(
            401, {"message": "Bad credentials"}
        )

        with pytest.raises(GitHubClientError) as exc_info:
            github_client.health_check()

        assert exc_info.value.error_code == ErrorCode.GITHUB_API_ERROR


class TestGlobalClient:
    """Test global client instance management"""

    def test_get_github_client(self, mock_config):
        """Test getting global client instance"""
        reset_github_client()

        with patch("github_client.get_settings", return_value=mock_config):
            with patch("github_client.Github") as mock_github:
                mock_user = Mock()
                mock_repo = Mock()
                mock_github.return_value.get_user.return_value = mock_user
                mock_user.get_repo.return_value = mock_repo

                client1 = get_github_client()
                client2 = get_github_client()

                assert client1 is client2

    def test_reset_github_client(self, mock_config):
        """Test resetting global client instance"""
        with patch("github_client.get_settings", return_value=mock_config):
            with patch("github_client.Github") as mock_github:
                mock_user = Mock()
                mock_repo = Mock()
                mock_github.return_value.get_user.return_value = mock_user
                mock_user.get_repo.return_value = mock_repo

                client1 = get_github_client()
                reset_github_client()
                client2 = get_github_client()

                assert client1 is not client2
