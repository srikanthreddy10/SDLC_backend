"""Artifact Diff Service - Handles diff generation and rendering for different artifact types"""

import logging
from typing import Optional, Dict, Any
from difflib import unified_diff, SequenceMatcher
from core.models import ArtifactVersion
from errors.error_handler import APIError, ErrorCode

logger = logging.getLogger(__name__)


class ArtifactDiffError(APIError):
    """Base exception for artifact diff errors"""

    def __init__(
        self,
        message: str,
        error_code: ErrorCode = ErrorCode.INTERNAL_SERVER_ERROR,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(error_code, message, 500, details)
        logger.error(f"Artifact Diff Error: {message}", extra={"error_code": error_code})


class ArtifactDiffService:
    """Service for generating and rendering diffs for different artifact types"""

    # Supported artifact types
    SUPPORTED_TYPES = {"markdown", "code", "yaml", "plantuml"}

    def generate_unified_diff(
        self,
        version1: ArtifactVersion,
        version2: ArtifactVersion,
    ) -> Dict[str, Any]:
        """
        Generate unified diff between two artifact versions
        Implements Requirement 2.4: Display diff view showing changes
        Implements Requirement 14.1: Implement artifact version comparison

        Args:
            version1: First artifact version
            version2: Second artifact version

        Returns:
            Dict with unified diff and statistics

        Raises:
            ArtifactDiffError: If diff generation fails
        """
        try:
            lines1 = version1.artifact_content.splitlines(keepends=True)
            lines2 = version2.artifact_content.splitlines(keepends=True)

            diff_lines = list(
                unified_diff(
                    lines1,
                    lines2,
                    fromfile=f"v{version1.version_number}",
                    tofile=f"v{version2.version_number}",
                    lineterm="",
                )
            )

            # Calculate statistics
            additions = sum(
                1 for line in diff_lines if line.startswith("+") and not line.startswith("+++")
            )
            deletions = sum(
                1 for line in diff_lines if line.startswith("-") and not line.startswith("---")
            )
            total_changes = additions + deletions

            return {
                "version1": version1.version_number,
                "version2": version2.version_number,
                "artifact_type": version1.artifact_type,
                "diff": "\n".join(diff_lines),
                "additions": additions,
                "deletions": deletions,
                "total_changes": total_changes,
                "similarity": self._calculate_similarity(
                    version1.artifact_content, version2.artifact_content
                ),
            }
        except Exception as e:
            raise ArtifactDiffError(
                f"Failed to generate unified diff: {str(e)}",
                ErrorCode.INTERNAL_SERVER_ERROR,
            )

    def generate_side_by_side_diff(
        self,
        version1: ArtifactVersion,
        version2: ArtifactVersion,
    ) -> Dict[str, Any]:
        """
        Generate side-by-side diff for UI rendering
        Useful for visual comparison in the frontend

        Args:
            version1: First artifact version
            version2: Second artifact version

        Returns:
            Dict with side-by-side diff data

        Raises:
            ArtifactDiffError: If diff generation fails
        """
        try:
            lines1 = version1.artifact_content.splitlines()
            lines2 = version2.artifact_content.splitlines()

            # Create side-by-side comparison
            matcher = SequenceMatcher(None, lines1, lines2)
            opcodes = matcher.get_opcodes()

            left_lines = []
            right_lines = []
            line_num1 = 1
            line_num2 = 1

            for tag, i1, i2, j1, j2 in opcodes:
                if tag == "equal":
                    for i in range(i1, i2):
                        left_lines.append(
                            {
                                "line_number": line_num1,
                                "content": lines1[i],
                                "type": "equal",
                            }
                        )
                        right_lines.append(
                            {
                                "line_number": line_num2,
                                "content": lines2[j1 + (i - i1)],
                                "type": "equal",
                            }
                        )
                        line_num1 += 1
                        line_num2 += 1
                elif tag == "delete":
                    for i in range(i1, i2):
                        left_lines.append(
                            {
                                "line_number": line_num1,
                                "content": lines1[i],
                                "type": "delete",
                            }
                        )
                        line_num1 += 1
                elif tag == "insert":
                    for j in range(j1, j2):
                        right_lines.append(
                            {
                                "line_number": line_num2,
                                "content": lines2[j],
                                "type": "insert",
                            }
                        )
                        line_num2 += 1
                elif tag == "replace":
                    for i in range(i1, i2):
                        left_lines.append(
                            {
                                "line_number": line_num1,
                                "content": lines1[i],
                                "type": "replace",
                            }
                        )
                        line_num1 += 1
                    for j in range(j1, j2):
                        right_lines.append(
                            {
                                "line_number": line_num2,
                                "content": lines2[j],
                                "type": "replace",
                            }
                        )
                        line_num2 += 1

            return {
                "version1": version1.version_number,
                "version2": version2.version_number,
                "artifact_type": version1.artifact_type,
                "left": left_lines,
                "right": right_lines,
                "similarity": self._calculate_similarity(
                    version1.artifact_content, version2.artifact_content
                ),
            }
        except Exception as e:
            raise ArtifactDiffError(
                f"Failed to generate side-by-side diff: {str(e)}",
                ErrorCode.INTERNAL_SERVER_ERROR,
            )

    def generate_line_by_line_diff(
        self,
        version1: ArtifactVersion,
        version2: ArtifactVersion,
    ) -> Dict[str, Any]:
        """
        Generate line-by-line diff with context
        Useful for detailed review of changes

        Args:
            version1: First artifact version
            version2: Second artifact version

        Returns:
            Dict with line-by-line diff data

        Raises:
            ArtifactDiffError: If diff generation fails
        """
        try:
            lines1 = version1.artifact_content.splitlines()
            lines2 = version2.artifact_content.splitlines()

            diff_lines = list(
                unified_diff(
                    lines1,
                    lines2,
                    fromfile=f"v{version1.version_number}",
                    tofile=f"v{version2.version_number}",
                    lineterm="",
                    n=3,  # 3 lines of context
                )
            )

            # Parse diff lines into structured format
            parsed_diff = []
            for line in diff_lines:
                if line.startswith("---") or line.startswith("+++"):
                    continue
                if line.startswith("@@"):
                    parsed_diff.append({"type": "hunk_header", "content": line})
                elif line.startswith("-"):
                    parsed_diff.append({"type": "deletion", "content": line[1:]})
                elif line.startswith("+"):
                    parsed_diff.append({"type": "addition", "content": line[1:]})
                else:
                    parsed_diff.append({"type": "context", "content": line[1:] if line else ""})

            return {
                "version1": version1.version_number,
                "version2": version2.version_number,
                "artifact_type": version1.artifact_type,
                "diff_lines": parsed_diff,
                "total_lines": len(parsed_diff),
            }
        except Exception as e:
            raise ArtifactDiffError(
                f"Failed to generate line-by-line diff: {str(e)}",
                ErrorCode.INTERNAL_SERVER_ERROR,
            )

    def generate_summary_diff(
        self,
        version1: ArtifactVersion,
        version2: ArtifactVersion,
    ) -> Dict[str, Any]:
        """
        Generate summary diff with high-level changes
        Useful for quick overview of changes

        Args:
            version1: First artifact version
            version2: Second artifact version

        Returns:
            Dict with summary diff data

        Raises:
            ArtifactDiffError: If diff generation fails
        """
        try:
            lines1 = version1.artifact_content.splitlines()
            lines2 = version2.artifact_content.splitlines()

            # Calculate statistics
            additions = 0
            deletions = 0
            modifications = 0

            matcher = SequenceMatcher(None, lines1, lines2)
            opcodes = matcher.get_opcodes()

            for tag, i1, i2, j1, j2 in opcodes:
                if tag == "delete":
                    deletions += i2 - i1
                elif tag == "insert":
                    additions += j2 - j1
                elif tag == "replace":
                    modifications += max(i2 - i1, j2 - j1)

            # Extract key changes (first and last few lines that changed)
            diff_lines = list(
                unified_diff(
                    lines1,
                    lines2,
                    fromfile=f"v{version1.version_number}",
                    tofile=f"v{version2.version_number}",
                    lineterm="",
                )
            )

            # Get first 5 and last 5 changed lines
            changed_lines = [
                line for line in diff_lines if line.startswith("+") or line.startswith("-")
            ]
            key_changes = (
                changed_lines[:5]
                + (["..."] if len(changed_lines) > 10 else [])
                + changed_lines[-5:]
            )

            return {
                "version1": version1.version_number,
                "version2": version2.version_number,
                "artifact_type": version1.artifact_type,
                "additions": additions,
                "deletions": deletions,
                "modifications": modifications,
                "total_changes": additions + deletions + modifications,
                "similarity": self._calculate_similarity(
                    version1.artifact_content, version2.artifact_content
                ),
                "key_changes": key_changes,
            }
        except Exception as e:
            raise ArtifactDiffError(
                f"Failed to generate summary diff: {str(e)}",
                ErrorCode.INTERNAL_SERVER_ERROR,
            )

    def _calculate_similarity(self, content1: str, content2: str) -> float:
        """
        Calculate similarity ratio between two artifact contents
        Returns a value between 0.0 and 1.0

        Args:
            content1: First artifact content
            content2: Second artifact content

        Returns:
            Similarity ratio (0.0-1.0)
        """
        try:
            matcher = SequenceMatcher(None, content1, content2)
            return round(matcher.ratio(), 3)
        except Exception as e:
            logger.warning(f"Failed to calculate similarity: {str(e)}")
            return 0.0

    def validate_artifact_type(self, artifact_type: str) -> bool:
        """
        Validate if artifact type is supported

        Args:
            artifact_type: Type of artifact

        Returns:
            True if supported, False otherwise
        """
        return artifact_type.lower() in self.SUPPORTED_TYPES


_artifact_diff_service: Optional["ArtifactDiffService"] = None


def get_artifact_diff_service() -> ArtifactDiffService:
    """Get or create global artifact diff service instance"""
    global _artifact_diff_service
    if _artifact_diff_service is None:
        _artifact_diff_service = ArtifactDiffService()
    return _artifact_diff_service


def reset_artifact_diff_service() -> None:
    """Reset global artifact diff service instance (for testing)"""
    global _artifact_diff_service
    _artifact_diff_service = None
