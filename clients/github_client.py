"""
GitHub API client for AI Feature Generator
Provides wrapper around PyGithub for branch, PR, and commit operations
Implements retry logic with exponential backoff for resilience
"""

import logging
from typing import Optional, List, Dict, Any
from github import Github
from github.GithubException import GithubException as GithubAPIException

from core.config import get_settings
from errors.error_handler import (
    APIError,
    ErrorCode,
)
from utils.retry_utils import (
    execute_with_retry_sync,
    RETRY_CONFIG_GITHUB,
)

logger = logging.getLogger(__name__)


class GitHubClientError(APIError):
    """GitHub client error"""

    def __init__(
        self,
        message: str,
        error_code: ErrorCode = ErrorCode.GITHUB_ERROR,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            error_code=error_code,
            message=message,
            status_code=500,
            details=details,
        )


class GitHubClient:
    """
    GitHub API client wrapper using PyGithub
    Handles authentication, branch creation, PR operations, and commits
    """

    def __init__(self) -> None:
        """Initialize GitHub client with configuration"""
        settings = get_settings()
        self.settings = settings.github
        self.app_settings = settings.app
        self.retry_config = RETRY_CONFIG_GITHUB

        if not self.settings.token:
            raise GitHubClientError(
                message="GitHub token not configured",
                error_code=ErrorCode.MISSING_CONFIGURATION,
                details={"missing_config": "GITHUB_TOKEN"},
            )

        if not self.settings.owner or not self.settings.repo:
            raise GitHubClientError(
                message="GitHub owner or repo not configured",
                error_code=ErrorCode.MISSING_CONFIGURATION,
                details={"missing_config": "GITHUB_OWNER or GITHUB_REPO"},
            )

        try:
            self.client = Github(self.settings.token)
            self.repo = self.client.get_user(self.settings.owner).get_repo(self.settings.repo)
            logger.info(
                "GitHub client initialized",
                extra={
                    "owner": self.settings.owner,
                    "repo": self.settings.repo,
                },
            )
        except GithubAPIException as e:
            logger.error(
                f"Failed to initialize GitHub client: {str(e)}",
                extra={"error": str(e)},
            )
            raise GitHubClientError(
                message="Failed to authenticate with GitHub",
                error_code=ErrorCode.GITHUB_AUTHENTICATION_ERROR,
                details={"github_error": str(e)},
            )

    def _execute_with_retry(
        self,
        func,
        operation_name: str,
        *args,
        **kwargs,
    ):
        """
        Execute a GitHub API operation with retry logic.

        Args:
            func: Function to execute
            operation_name: Name of operation for logging
            *args: Positional arguments for func
            **kwargs: Keyword arguments for func

        Returns:
            Result from func

        Raises:
            GitHubClientError: If all retries fail
        """
        try:
            return execute_with_retry_sync(
                func=func,
                config=self.retry_config,
                operation_name=operation_name,
                retryable_exceptions=(GithubAPIException,),
                *args,
                **kwargs,
            )
        except GithubAPIException as e:
            logger.error(
                f"GitHub API operation failed after retries: {operation_name}",
                extra={
                    "operation": operation_name,
                    "error": str(e),
                    "max_retries": self.retry_config.max_retries,
                },
                exc_info=True,
            )
            raise

    def create_branch(
        self,
        branch_name: str,
        base_branch: str = "main",
    ) -> bool:
        """
        Create a new branch from base branch with retry logic.

        Args:
            branch_name: Name of the new branch
            base_branch: Base branch to create from (default: main)

        Returns:
            True if branch created successfully

        Raises:
            GitHubClientError: If branch creation fails after retries
        """
        def _create():
            # Get the base branch reference
            base_ref = self.repo.get_git_ref(f"heads/{base_branch}")
            base_sha = base_ref.object.sha

            # Create new branch
            self.repo.create_git_ref(
                ref=f"refs/heads/{branch_name}",
                sha=base_sha,
            )

            logger.info(
                f"Branch created: {branch_name}",
                extra={
                    "branch": branch_name,
                    "base_branch": base_branch,
                    "sha": base_sha,
                },
            )
            return True

        try:
            return self._execute_with_retry(
                _create,
                f"create_branch({branch_name})",
            )
        except GithubAPIException as e:
            error_msg = f"Failed to create branch {branch_name}: {str(e)}"
            logger.error(error_msg, extra={"error": str(e)})
            raise GitHubClientError(
                message=error_msg,
                error_code=ErrorCode.GITHUB_API_ERROR,
                details={"branch": branch_name, "github_error": str(e)},
            )

    def delete_branch(self, branch_name: str) -> bool:
        """
        Delete a branch with retry logic.

        Args:
            branch_name: Name of the branch to delete

        Returns:
            True if branch deleted successfully

        Raises:
            GitHubClientError: If branch deletion fails after retries
        """
        def _delete():
            ref = self.repo.get_git_ref(f"heads/{branch_name}")
            ref.delete()

            logger.info(
                f"Branch deleted: {branch_name}",
                extra={"branch": branch_name},
            )
            return True

        try:
            return self._execute_with_retry(
                _delete,
                f"delete_branch({branch_name})",
            )
        except GithubAPIException as e:
            error_msg = f"Failed to delete branch {branch_name}: {str(e)}"
            logger.error(error_msg, extra={"error": str(e)})
            raise GitHubClientError(
                message=error_msg,
                error_code=ErrorCode.GITHUB_API_ERROR,
                details={"branch": branch_name, "github_error": str(e)},
            )

    def commit_file(
        self,
        file_path: str,
        content: str,
        branch_name: str,
        commit_message: str,
    ) -> str:
        """
        Commit a file to a branch with retry logic.

        Args:
            file_path: Path to the file in the repo
            content: File content
            branch_name: Branch to commit to
            commit_message: Commit message

        Returns:
            Commit SHA

        Raises:
            GitHubClientError: If commit fails after retries
        """
        def _commit():
            # Check if file exists
            try:
                existing_file = self.repo.get_contents(file_path, ref=branch_name)
                # Handle both single file and list of files
                if isinstance(existing_file, list):
                    sha = existing_file[0].sha
                else:
                    sha = existing_file.sha
            except GithubAPIException:
                # File doesn't exist, create new
                sha = None

            # Create or update file
            if sha:
                result = self.repo.update_file(
                    path=file_path,
                    message=commit_message,
                    content=content,
                    branch=branch_name,
                    sha=sha,
                )
            else:
                result = self.repo.create_file(
                    path=file_path,
                    message=commit_message,
                    content=content,
                    branch=branch_name,
                )

            commit_sha = result["commit"].sha

            logger.info(
                f"File committed: {file_path}",
                extra={
                    "file_path": file_path,
                    "branch": branch_name,
                    "commit_sha": commit_sha,
                },
            )
            return commit_sha

        try:
            return self._execute_with_retry(
                _commit,
                f"commit_file({file_path})",
            )
        except GithubAPIException as e:
            error_msg = f"Failed to commit file {file_path}: {str(e)}"
            logger.error(error_msg, extra={"error": str(e)})
            raise GitHubClientError(
                message=error_msg,
                error_code=ErrorCode.GITHUB_API_ERROR,
                details={
                    "file_path": file_path,
                    "branch": branch_name,
                    "github_error": str(e),
                },
            )

    def create_pull_request(
        self,
        title: str,
        description: str,
        head_branch: str,
        base_branch: str = "main",
        assignees: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Create a pull request with retry logic.

        Args:
            title: PR title
            description: PR description
            head_branch: Source branch
            base_branch: Target branch (default: main)
            assignees: List of GitHub usernames to assign

        Returns:
            Dictionary with PR details (number, url, html_url)

        Raises:
            GitHubClientError: If PR creation fails after retries
        """
        def _create():
            pr = self.repo.create_pull(
                title=title,
                body=description,
                head=head_branch,
                base=base_branch,
            )

            # Assign reviewers if provided
            if assignees:
                try:
                    pr.add_to_assignees(*assignees)
                    logger.info(
                        f"Assigned reviewers to PR #{pr.number}",
                        extra={
                            "pr_number": pr.number,
                            "assignees": assignees,
                        },
                    )
                except GithubAPIException as e:
                    logger.warning(
                        f"Failed to assign reviewers to PR #{pr.number}: {str(e)}",
                        extra={"error": str(e)},
                    )

            result = {
                "number": pr.number,
                "url": pr.url,
                "html_url": pr.html_url,
                "state": pr.state,
                "head_branch": pr.head.ref,
                "base_branch": pr.base.ref,
            }

            logger.info(
                f"Pull request created: #{pr.number}",
                extra={
                    "pr_number": pr.number,
                    "title": title,
                    "head_branch": head_branch,
                    "base_branch": base_branch,
                },
            )
            return result

        try:
            return self._execute_with_retry(
                _create,
                f"create_pull_request({title})",
            )
        except GithubAPIException as e:
            error_msg = f"Failed to create pull request: {str(e)}"
            logger.error(error_msg, extra={"error": str(e)})
            raise GitHubClientError(
                message=error_msg,
                error_code=ErrorCode.PR_CREATION_FAILED,
                details={
                    "title": title,
                    "head_branch": head_branch,
                    "base_branch": base_branch,
                    "github_error": str(e),
                },
            )

    def update_pull_request(
        self,
        pr_number: int,
        title: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Update a pull request

        Args:
            pr_number: PR number
            title: New PR title (optional)
            description: New PR description (optional)

        Returns:
            Dictionary with updated PR details

        Raises:
            GitHubClientError: If update fails
        """
        try:
            pr = self.repo.get_pull(pr_number)

            if title:
                pr.edit(title=title)
            if description:
                pr.edit(body=description)

            result = {
                "number": pr.number,
                "url": pr.url,
                "html_url": pr.html_url,
                "state": pr.state,
                "title": pr.title,
                "body": pr.body,
            }

            logger.info(
                f"Pull request updated: #{pr_number}",
                extra={"pr_number": pr_number},
            )
            return result

        except GithubAPIException as e:
            error_msg = f"Failed to update pull request #{pr_number}: {str(e)}"
            logger.error(error_msg, extra={"error": str(e)})
            raise GitHubClientError(
                message=error_msg,
                error_code=ErrorCode.GITHUB_API_ERROR,
                details={
                    "pr_number": pr_number,
                    "github_error": str(e),
                },
            )

    def merge_pull_request(
        self,
        pr_number: int,
        commit_message: Optional[str] = None,
        merge_method: str = "squash",
    ) -> Dict[str, Any]:
        """
        Merge a pull request with retry logic.

        Args:
            pr_number: PR number
            commit_message: Custom commit message (optional)
            merge_method: Merge method - 'squash', 'merge', or 'rebase'

        Returns:
            Dictionary with merge result

        Raises:
            GitHubClientError: If merge fails after retries
        """
        def _merge():
            pr = self.repo.get_pull(pr_number)

            if not pr.mergeable:
                raise GitHubClientError(
                    message=f"Pull request #{pr_number} is not mergeable",
                    error_code=ErrorCode.PR_MERGE_FAILED,
                    details={
                        "pr_number": pr_number,
                        "mergeable": False,
                        "mergeable_state": pr.mergeable_state,
                    },
                )

            # Merge the PR
            merge_result = pr.merge(
                commit_message=commit_message or "",
                merge_method=merge_method,
            )

            result = {
                "merged": merge_result.merged,
                "message": merge_result.message,
                "sha": merge_result.sha,
                "pr_number": pr_number,
            }

            logger.info(
                f"Pull request merged: #{pr_number}",
                extra={
                    "pr_number": pr_number,
                    "merge_method": merge_method,
                    "sha": merge_result.sha,
                },
            )
            return result

        try:
            return self._execute_with_retry(
                _merge,
                f"merge_pull_request({pr_number})",
            )
        except GithubAPIException as e:
            error_msg = f"Failed to merge pull request #{pr_number}: {str(e)}"
            logger.error(error_msg, extra={"error": str(e)})
            raise GitHubClientError(
                message=error_msg,
                error_code=ErrorCode.PR_MERGE_FAILED,
                details={
                    "pr_number": pr_number,
                    "github_error": str(e),
                },
            )

    def get_pull_request(self, pr_number: int) -> Dict[str, Any]:
        """
        Get pull request details

        Args:
            pr_number: PR number

        Returns:
            Dictionary with PR details

        Raises:
            GitHubClientError: If retrieval fails
        """
        try:
            pr = self.repo.get_pull(pr_number)

            result = {
                "number": pr.number,
                "title": pr.title,
                "body": pr.body,
                "state": pr.state,
                "url": pr.url,
                "html_url": pr.html_url,
                "head_branch": pr.head.ref,
                "base_branch": pr.base.ref,
                "mergeable": pr.mergeable,
                "mergeable_state": pr.mergeable_state,
                "created_at": (pr.created_at.isoformat() if pr.created_at else ""),
                "updated_at": (pr.updated_at.isoformat() if pr.updated_at else ""),
            }

            return result

        except GithubAPIException as e:
            error_msg = f"Failed to get pull request #{pr_number}: {str(e)}"
            logger.error(error_msg, extra={"error": str(e)})
            raise GitHubClientError(
                message=error_msg,
                error_code=ErrorCode.GITHUB_API_ERROR,
                details={
                    "pr_number": pr_number,
                    "github_error": str(e),
                },
            )

    def add_comment_to_pr(
        self,
        pr_number: int,
        comment: str,
    ) -> Dict[str, Any]:
        """
        Add a comment to a pull request

        Args:
            pr_number: PR number
            comment: Comment text

        Returns:
            Dictionary with comment details

        Raises:
            GitHubClientError: If comment fails
        """
        try:
            pr = self.repo.get_pull(pr_number)
            comment_obj = pr.create_issue_comment(comment)

            result = {
                "id": comment_obj.id,
                "body": comment_obj.body,
                "created_at": comment_obj.created_at.isoformat(),
                "user": comment_obj.user.login,
            }

            logger.info(
                f"Comment added to PR #{pr_number}",
                extra={
                    "pr_number": pr_number,
                    "comment_id": comment_obj.id,
                },
            )
            return result

        except GithubAPIException as e:
            error_msg = f"Failed to add comment to PR #{pr_number}: {str(e)}"
            logger.error(error_msg, extra={"error": str(e)})
            raise GitHubClientError(
                message=error_msg,
                error_code=ErrorCode.GITHUB_API_ERROR,
                details={
                    "pr_number": pr_number,
                    "github_error": str(e),
                },
            )

    def force_push_branch(
        self,
        branch_name: str,
        commit_sha: str,
    ) -> bool:
        """
        Force push a branch to a specific commit

        Args:
            branch_name: Branch name
            commit_sha: Commit SHA to push to

        Returns:
            True if force push successful

        Raises:
            GitHubClientError: If force push fails
        """
        try:
            ref = self.repo.get_git_ref(f"heads/{branch_name}")
            ref.edit(sha=commit_sha, force=True)

            logger.info(
                f"Branch force pushed: {branch_name}",
                extra={
                    "branch": branch_name,
                    "commit_sha": commit_sha,
                },
            )
            return True

        except GithubAPIException as e:
            error_msg = f"Failed to force push branch {branch_name}: {str(e)}"
            logger.error(error_msg, extra={"error": str(e)})
            raise GitHubClientError(
                message=error_msg,
                error_code=ErrorCode.GITHUB_API_ERROR,
                details={
                    "branch": branch_name,
                    "commit_sha": commit_sha,
                    "github_error": str(e),
                },
            )

    def branch_exists(self, branch_name: str) -> bool:
        """
        Check if a branch exists

        Args:
            branch_name: Branch name

        Returns:
            True if branch exists, False otherwise
        """
        try:
            self.repo.get_git_ref(f"heads/{branch_name}")
            return True
        except GithubAPIException:
            return False

    def get_file_content(
        self,
        file_path: str,
        branch_name: str = "main",
    ) -> str:
        """
        Get file content from a branch

        Args:
            file_path: Path to the file
            branch_name: Branch name (default: main)

        Returns:
            File content

        Raises:
            GitHubClientError: If retrieval fails
        """
        try:
            file_obj = self.repo.get_contents(file_path, ref=branch_name)
            # Handle both single file and list of files
            if isinstance(file_obj, list):
                return file_obj[0].decoded_content.decode("utf-8")
            else:
                return file_obj.decoded_content.decode("utf-8")

        except GithubAPIException as e:
            error_msg = f"Failed to get file {file_path}: {str(e)}"
            logger.error(error_msg, extra={"error": str(e)})
            raise GitHubClientError(
                message=error_msg,
                error_code=ErrorCode.GITHUB_API_ERROR,
                details={
                    "file_path": file_path,
                    "branch": branch_name,
                    "github_error": str(e),
                },
            )

    def health_check(self) -> bool:
        """
        Check GitHub API connectivity

        Returns:
            True if GitHub API is accessible

        Raises:
            GitHubClientError: If health check fails
        """
        try:
            # Try to get the authenticated user
            self.client.get_user().login
            logger.info("GitHub API health check passed")
            return True

        except GithubAPIException as e:
            error_msg = f"GitHub API health check failed: {str(e)}"
            logger.error(error_msg, extra={"error": str(e)})
            raise GitHubClientError(
                message=error_msg,
                error_code=ErrorCode.GITHUB_API_ERROR,
                details={"github_error": str(e)},
            )


# Global GitHub client instance
_github_client: Optional[GitHubClient] = None


def get_github_client() -> GitHubClient:
    """Get or create the global GitHub client instance"""
    global _github_client
    if _github_client is None:
        _github_client = GitHubClient()  # type: ignore
    return _github_client


def reset_github_client() -> None:
    """Reset the global GitHub client instance (for testing)"""
    global _github_client
    _github_client = None
