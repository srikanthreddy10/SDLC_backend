"""
Tests for Artifact Diff Service
Tests diff generation and rendering for different artifact types
"""

import pytest
from datetime import datetime

from artifact_diff_service import (
    get_artifact_diff_service,
    reset_artifact_diff_service,
)
from models import ArtifactVersion


@pytest.fixture
def artifact_diff_service():
    """Create artifact diff service"""
    reset_artifact_diff_service()
    return get_artifact_diff_service()


@pytest.fixture
def markdown_version_1():
    """Create first markdown artifact version"""
    content = (
        "# Requirements\n\nUser authentication system\n\n"
        "## Features\n- Login\n- Logout"
    )
    return ArtifactVersion(
        version_id="version-1",
        feature_id="test-feature-123",
        phase=1,
        artifact_content=content,
        artifact_type="markdown",
        version_number=1,
        created_at=datetime.utcnow(),
    )


@pytest.fixture
def markdown_version_2():
    """Create second markdown artifact version"""
    content = (
        "# Requirements\n\nUser authentication system\n\n"
        "## Features\n- Login\n- Logout\n- Password Reset\n"
        "- Two-Factor Auth"
    )
    return ArtifactVersion(
        version_id="version-2",
        feature_id="test-feature-123",
        phase=1,
        artifact_content=content,
        artifact_type="markdown",
        version_number=2,
        created_at=datetime.utcnow(),
    )


@pytest.fixture
def code_version_1():
    """Create first code artifact version"""
    content = (
        "def login(username, password):\n"
        "    # Validate credentials\n"
        "    return True\n"
    )
    return ArtifactVersion(
        version_id="version-3",
        feature_id="test-feature-456",
        phase=3,
        artifact_content=content,
        artifact_type="code",
        version_number=1,
        created_at=datetime.utcnow(),
    )


@pytest.fixture
def code_version_2():
    """Create second code artifact version"""
    content = (
        "def login(username, password):\n"
        "    # Validate credentials\n"
        "    if not username or not password:\n"
        "        raise ValueError('Invalid credentials')\n"
        "    return True\n"
    )
    return ArtifactVersion(
        version_id="version-4",
        feature_id="test-feature-456",
        phase=3,
        artifact_content=content,
        artifact_type="code",
        version_number=2,
        created_at=datetime.utcnow(),
    )


class TestGenerateUnifiedDiff:
    """Tests for unified diff generation"""

    def test_generate_unified_diff_markdown(
        self,
        artifact_diff_service,
        markdown_version_1,
        markdown_version_2,
    ):
        """Test generating unified diff for markdown artifacts"""
        result = artifact_diff_service.generate_unified_diff(
            markdown_version_1,
            markdown_version_2,
        )

        assert result["version1"] == 1
        assert result["version2"] == 2
        assert result["artifact_type"] == "markdown"
        assert "diff" in result
        assert result["additions"] > 0
        assert result["total_changes"] > 0
        assert 0.0 <= result["similarity"] <= 1.0

    def test_generate_unified_diff_code(
        self,
        artifact_diff_service,
        code_version_1,
        code_version_2,
    ):
        """Test generating unified diff for code artifacts"""
        result = artifact_diff_service.generate_unified_diff(
            code_version_1,
            code_version_2,
        )

        assert result["version1"] == 1
        assert result["version2"] == 2
        assert result["artifact_type"] == "code"
        assert "diff" in result
        assert result["additions"] > 0

    def test_generate_unified_diff_identical_content(
        self,
        artifact_diff_service,
        markdown_version_1,
    ):
        """Test generating unified diff for identical content"""
        version_copy = ArtifactVersion(
            version_id="version-copy",
            feature_id="test-feature-123",
            phase=1,
            artifact_content=markdown_version_1.artifact_content,
            artifact_type="markdown",
            version_number=2,
            created_at=datetime.utcnow(),
        )

        result = artifact_diff_service.generate_unified_diff(
            markdown_version_1,
            version_copy,
        )

        assert result["total_changes"] == 0
        assert result["similarity"] == 1.0


class TestGenerateSideBySideDiff:
    """Tests for side-by-side diff generation"""

    def test_generate_side_by_side_diff(
        self,
        artifact_diff_service,
        markdown_version_1,
        markdown_version_2,
    ):
        """Test generating side-by-side diff"""
        result = artifact_diff_service.generate_side_by_side_diff(
            markdown_version_1,
            markdown_version_2,
        )

        assert result["version1"] == 1
        assert result["version2"] == 2
        assert result["artifact_type"] == "markdown"
        assert "left" in result
        assert "right" in result
        assert len(result["left"]) > 0
        assert len(result["right"]) > 0
        assert 0.0 <= result["similarity"] <= 1.0

    def test_side_by_side_diff_line_structure(
        self,
        artifact_diff_service,
        code_version_1,
        code_version_2,
    ):
        """Test side-by-side diff line structure"""
        result = artifact_diff_service.generate_side_by_side_diff(
            code_version_1,
            code_version_2,
        )

        # Check left side structure
        for line in result["left"]:
            assert "line_number" in line
            assert "content" in line
            assert "type" in line
            assert line["type"] in ["equal", "delete", "insert", "replace"]

        # Check right side structure
        for line in result["right"]:
            assert "line_number" in line
            assert "content" in line
            assert "type" in line
            assert line["type"] in ["equal", "delete", "insert", "replace"]


class TestGenerateLineByLineDiff:
    """Tests for line-by-line diff generation"""

    def test_generate_line_by_line_diff(
        self,
        artifact_diff_service,
        markdown_version_1,
        markdown_version_2,
    ):
        """Test generating line-by-line diff"""
        result = artifact_diff_service.generate_line_by_line_diff(
            markdown_version_1,
            markdown_version_2,
        )

        assert result["version1"] == 1
        assert result["version2"] == 2
        assert result["artifact_type"] == "markdown"
        assert "diff_lines" in result
        assert result["total_lines"] > 0

    def test_line_by_line_diff_structure(
        self,
        artifact_diff_service,
        code_version_1,
        code_version_2,
    ):
        """Test line-by-line diff structure"""
        result = artifact_diff_service.generate_line_by_line_diff(
            code_version_1,
            code_version_2,
        )

        for line in result["diff_lines"]:
            assert "type" in line
            assert "content" in line
            assert line["type"] in ["hunk_header", "deletion", "addition", "context"]


class TestGenerateSummaryDiff:
    """Tests for summary diff generation"""

    def test_generate_summary_diff(
        self,
        artifact_diff_service,
        markdown_version_1,
        markdown_version_2,
    ):
        """Test generating summary diff"""
        result = artifact_diff_service.generate_summary_diff(
            markdown_version_1,
            markdown_version_2,
        )

        assert result["version1"] == 1
        assert result["version2"] == 2
        assert result["artifact_type"] == "markdown"
        assert "additions" in result
        assert "deletions" in result
        assert "modifications" in result
        assert "total_changes" in result
        assert "similarity" in result
        assert "key_changes" in result
        assert 0.0 <= result["similarity"] <= 1.0

    def test_summary_diff_statistics(
        self,
        artifact_diff_service,
        code_version_1,
        code_version_2,
    ):
        """Test summary diff statistics"""
        result = artifact_diff_service.generate_summary_diff(
            code_version_1,
            code_version_2,
        )

        # Verify statistics are non-negative
        assert result["additions"] >= 0
        assert result["deletions"] >= 0
        assert result["modifications"] >= 0
        assert result["total_changes"] >= 0

        # Verify key changes are present
        assert isinstance(result["key_changes"], list)


class TestCalculateSimilarity:
    """Tests for similarity calculation"""

    def test_calculate_similarity_identical(
        self,
        artifact_diff_service,
    ):
        """Test similarity calculation for identical content"""
        content = "# Test\n\nSame content"
        similarity = artifact_diff_service._calculate_similarity(content, content)

        assert similarity == 1.0

    def test_calculate_similarity_different(
        self,
        artifact_diff_service,
    ):
        """Test similarity calculation for different content"""
        content1 = "# Test\n\nContent 1"
        content2 = "# Different\n\nContent 2"
        similarity = artifact_diff_service._calculate_similarity(content1, content2)

        assert 0.0 <= similarity < 1.0

    def test_calculate_similarity_partial(
        self,
        artifact_diff_service,
    ):
        """Test similarity calculation for partially similar content"""
        content1 = "# Test\n\nCommon content\nUnique 1"
        content2 = "# Test\n\nCommon content\nUnique 2"
        similarity = artifact_diff_service._calculate_similarity(content1, content2)

        assert 0.5 < similarity < 1.0


class TestValidateArtifactType:
    """Tests for artifact type validation"""

    def test_validate_supported_types(
        self,
        artifact_diff_service,
    ):
        """Test validation of supported artifact types"""
        assert artifact_diff_service.validate_artifact_type("markdown") is True
        assert artifact_diff_service.validate_artifact_type("code") is True
        assert artifact_diff_service.validate_artifact_type("yaml") is True
        assert artifact_diff_service.validate_artifact_type("plantuml") is True

    def test_validate_unsupported_types(
        self,
        artifact_diff_service,
    ):
        """Test validation of unsupported artifact types"""
        assert artifact_diff_service.validate_artifact_type("json") is False
        assert artifact_diff_service.validate_artifact_type("xml") is False
        assert artifact_diff_service.validate_artifact_type("unknown") is False

    def test_validate_case_insensitive(
        self,
        artifact_diff_service,
    ):
        """Test case-insensitive validation"""
        assert artifact_diff_service.validate_artifact_type("MARKDOWN") is True
        assert artifact_diff_service.validate_artifact_type("Code") is True
        assert artifact_diff_service.validate_artifact_type("YAML") is True


class TestGlobalServiceInstance:
    """Tests for global service instance management"""

    def test_get_artifact_diff_service(self):
        """Test getting global service instance"""
        reset_artifact_diff_service()
        service1 = get_artifact_diff_service()
        service2 = get_artifact_diff_service()

        assert service1 is service2

    def test_reset_artifact_diff_service(self):
        """Test resetting global service instance"""
        reset_artifact_diff_service()
        service1 = get_artifact_diff_service()
        reset_artifact_diff_service()
        service2 = get_artifact_diff_service()

        assert service1 is not service2


class TestDiffEdgeCases:
    """Tests for edge cases in diff generation"""

    def test_diff_empty_to_content(
        self,
        artifact_diff_service,
    ):
        """Test diff from empty to content"""
        version1 = ArtifactVersion(
            version_id="v1",
            feature_id="test",
            phase=1,
            artifact_content="",
            artifact_type="markdown",
            version_number=1,
            created_at=datetime.utcnow(),
        )

        version2 = ArtifactVersion(
            version_id="v2",
            feature_id="test",
            phase=1,
            artifact_content="# New Content",
            artifact_type="markdown",
            version_number=2,
            created_at=datetime.utcnow(),
        )

        result = artifact_diff_service.generate_unified_diff(version1, version2)

        assert result["additions"] > 0
        assert result["deletions"] == 0

    def test_diff_content_to_empty(
        self,
        artifact_diff_service,
    ):
        """Test diff from content to empty"""
        version1 = ArtifactVersion(
            version_id="v1",
            feature_id="test",
            phase=1,
            artifact_content="# Content",
            artifact_type="markdown",
            version_number=1,
            created_at=datetime.utcnow(),
        )

        version2 = ArtifactVersion(
            version_id="v2",
            feature_id="test",
            phase=1,
            artifact_content="",
            artifact_type="markdown",
            version_number=2,
            created_at=datetime.utcnow(),
        )

        result = artifact_diff_service.generate_unified_diff(version1, version2)

        assert result["deletions"] > 0
        assert result["additions"] == 0

    def test_diff_multiline_changes(
        self,
        artifact_diff_service,
    ):
        """Test diff with multiple line changes"""
        version1 = ArtifactVersion(
            version_id="v1",
            feature_id="test",
            phase=1,
            artifact_content="Line 1\nLine 2\nLine 3\nLine 4\nLine 5",
            artifact_type="code",
            version_number=1,
            created_at=datetime.utcnow(),
        )

        version2 = ArtifactVersion(
            version_id="v2",
            feature_id="test",
            phase=1,
            artifact_content="Line 1\nModified Line 2\nLine 3\nNew Line 4\nLine 5",
            artifact_type="code",
            version_number=2,
            created_at=datetime.utcnow(),
        )

        result = artifact_diff_service.generate_unified_diff(version1, version2)

        assert result["total_changes"] > 0
        assert 0.0 < result["similarity"] < 1.0
