"""
Tests for Artifact Versioning Service
Tests artifact version storage, retrieval, comparison, and rollback
"""

import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime
from sqlalchemy.orm import Session

from artifact_versioning_service import (
    ArtifactVersioningService,
    ArtifactVersioningError,
    get_artifact_versioning_service,
    reset_artifact_versioning_service,
)
from models import Feature, ArtifactVersion, User
from error_handler import ErrorCode


@pytest.fixture
def artifact_versioning_service():
    """Create artifact versioning service"""
    reset_artifact_versioning_service()
    return get_artifact_versioning_service()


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
def sample_artifact_version():
    """Create sample artifact version"""
    return ArtifactVersion(
        version_id="version-123",
        feature_id="test-feature-123",
        phase=1,
        artifact_content="# Requirements\n\nTest content",
        artifact_type="markdown",
        version_number=1,
        created_at=datetime.utcnow(),
        regeneration_reason=None,
    )


class TestStoreArtifactVersion:
    """Tests for storing artifact versions"""

    def test_store_first_artifact_version(
        self,
        artifact_versioning_service,
        mock_db,
        sample_feature,
    ):
        """Test storing first artifact version"""
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None

        result = artifact_versioning_service.store_artifact_version(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            artifact_content="# Requirements\n\nTest content",
            artifact_type="markdown",
        )

        assert result.version_number == 1
        assert result.artifact_type == "markdown"
        assert result.feature_id == sample_feature.feature_id
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()

    def test_store_subsequent_artifact_version(
        self,
        artifact_versioning_service,
        mock_db,
        sample_feature,
        sample_artifact_version,
    ):
        """Test storing subsequent artifact version"""
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = (
            sample_artifact_version
        )

        result = artifact_versioning_service.store_artifact_version(
            db=mock_db,
            feature=sample_feature,
            phase=1,
            artifact_content="# Updated Requirements",
            artifact_type="markdown",
            regeneration_reason="Added authentication flow",
        )

        assert result.version_number == 2
        assert result.regeneration_reason == "Added authentication flow"
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()

    def test_store_artifact_version_database_error(
        self,
        artifact_versioning_service,
        mock_db,
        sample_feature,
    ):
        """Test error handling when database fails"""
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
        mock_db.add.side_effect = Exception("Database error")

        with pytest.raises(ArtifactVersioningError):
            artifact_versioning_service.store_artifact_version(
                db=mock_db,
                feature=sample_feature,
                phase=1,
                artifact_content="# Requirements",
                artifact_type="markdown",
            )

        mock_db.rollback.assert_called_once()


class TestGetArtifactVersion:
    """Tests for retrieving artifact versions"""

    def test_get_latest_artifact_version(
        self,
        artifact_versioning_service,
        mock_db,
        sample_artifact_version,
    ):
        """Test retrieving latest artifact version"""
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = (
            sample_artifact_version
        )

        result = artifact_versioning_service.get_artifact_version(
            db=mock_db,
            feature_id="test-feature-123",
            phase=1,
        )

        assert result.version_number == 1
        assert result.artifact_type == "markdown"

    def test_get_specific_artifact_version(
        self,
        artifact_versioning_service,
        mock_db,
        sample_artifact_version,
    ):
        """Test retrieving specific artifact version"""
        mock_db.query.return_value.filter.return_value.filter.return_value.first.return_value = (
            sample_artifact_version
        )

        result = artifact_versioning_service.get_artifact_version(
            db=mock_db,
            feature_id="test-feature-123",
            phase=1,
            version_number=1,
        )

        assert result.version_number == 1

    def test_get_artifact_version_not_found(
        self,
        artifact_versioning_service,
        mock_db,
    ):
        """Test retrieving non-existent artifact version"""
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None

        result = artifact_versioning_service.get_artifact_version(
            db=mock_db,
            feature_id="test-feature-123",
            phase=1,
        )

        assert result is None


class TestGetAllArtifactVersions:
    """Tests for retrieving all artifact versions"""

    def test_get_all_artifact_versions(
        self,
        artifact_versioning_service,
        mock_db,
        sample_artifact_version,
    ):
        """Test retrieving all artifact versions"""
        version2 = ArtifactVersion(
            version_id="version-124",
            feature_id="test-feature-123",
            phase=1,
            artifact_content="# Updated Requirements",
            artifact_type="markdown",
            version_number=2,
            created_at=datetime.utcnow(),
            regeneration_reason="Added flow",
        )

        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [
            sample_artifact_version,
            version2,
        ]

        result = artifact_versioning_service.get_all_artifact_versions(
            db=mock_db,
            feature_id="test-feature-123",
            phase=1,
        )

        assert len(result) == 2
        assert result[0].version_number == 1
        assert result[1].version_number == 2

    def test_get_all_artifact_versions_empty(
        self,
        artifact_versioning_service,
        mock_db,
    ):
        """Test retrieving all versions when none exist"""
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []

        result = artifact_versioning_service.get_all_artifact_versions(
            db=mock_db,
            feature_id="test-feature-123",
            phase=1,
        )

        assert len(result) == 0


class TestCompareArtifactVersions:
    """Tests for comparing artifact versions"""

    def test_compare_artifact_versions(
        self,
        artifact_versioning_service,
    ):
        """Test comparing two artifact versions"""
        version1 = ArtifactVersion(
            version_id="version-123",
            feature_id="test-feature-123",
            phase=1,
            artifact_content="# Requirements\n\nLine 1\nLine 2",
            artifact_type="markdown",
            version_number=1,
            created_at=datetime.utcnow(),
        )

        version2 = ArtifactVersion(
            version_id="version-124",
            feature_id="test-feature-123",
            phase=1,
            artifact_content="# Requirements\n\nLine 1\nLine 2 Modified\nLine 3",
            artifact_type="markdown",
            version_number=2,
            created_at=datetime.utcnow(),
        )

        result = artifact_versioning_service.compare_artifact_versions(
            version1=version1,
            version2=version2,
        )

        assert result["version1"] == 1
        assert result["version2"] == 2
        assert "diff" in result
        assert result["total_changes"] > 0

    def test_compare_identical_versions(
        self,
        artifact_versioning_service,
    ):
        """Test comparing identical versions"""
        version1 = ArtifactVersion(
            version_id="version-123",
            feature_id="test-feature-123",
            phase=1,
            artifact_content="# Requirements\n\nSame content",
            artifact_type="markdown",
            version_number=1,
            created_at=datetime.utcnow(),
        )

        version2 = ArtifactVersion(
            version_id="version-124",
            feature_id="test-feature-123",
            phase=1,
            artifact_content="# Requirements\n\nSame content",
            artifact_type="markdown",
            version_number=2,
            created_at=datetime.utcnow(),
        )

        result = artifact_versioning_service.compare_artifact_versions(
            version1=version1,
            version2=version2,
        )

        assert result["total_changes"] == 0


class TestRollbackToVersion:
    """Tests for rolling back to previous versions"""

    def test_rollback_to_version_success(
        self,
        artifact_versioning_service,
        mock_db,
        sample_feature,
        sample_artifact_version,
    ):
        """Test successful rollback to previous version"""
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
        mock_db.query.return_value.filter.return_value.filter.return_value.first.return_value = (
            sample_artifact_version
        )

        with patch.object(
            artifact_versioning_service.state_recorder,
            "record_event",
        ) as mock_record_event:
            result = artifact_versioning_service.rollback_to_version(
                db=mock_db,
                feature=sample_feature,
                phase=1,
                target_version_number=1,
                user_id="user-123",
                rollback_reason="Unsatisfactory regeneration",
            )

            assert result.version_number == 1
            assert "Rollback to v1" in result.regeneration_reason
            mock_record_event.assert_called_once()

    def test_rollback_to_nonexistent_version(
        self,
        artifact_versioning_service,
        mock_db,
        sample_feature,
    ):
        """Test rollback to non-existent version"""
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
        mock_db.query.return_value.filter.return_value.filter.return_value.first.return_value = None

        with pytest.raises(ArtifactVersioningError):
            artifact_versioning_service.rollback_to_version(
                db=mock_db,
                feature=sample_feature,
                phase=1,
                target_version_number=999,
                user_id="user-123",
                rollback_reason="Test",
            )


class TestGetVersionHistory:
    """Tests for getting version history"""

    def test_get_version_history(
        self,
        artifact_versioning_service,
        mock_db,
    ):
        """Test getting version history"""
        version1 = ArtifactVersion(
            version_id="version-123",
            feature_id="test-feature-123",
            phase=1,
            artifact_content="# Requirements",
            artifact_type="markdown",
            version_number=1,
            created_at=datetime.utcnow(),
            regeneration_reason=None,
        )

        version2 = ArtifactVersion(
            version_id="version-124",
            feature_id="test-feature-123",
            phase=1,
            artifact_content="# Updated Requirements",
            artifact_type="markdown",
            version_number=2,
            created_at=datetime.utcnow(),
            regeneration_reason="Added flow",
        )

        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [
            version1,
            version2,
        ]

        result = artifact_versioning_service.get_version_history(
            db=mock_db,
            feature_id="test-feature-123",
            phase=1,
        )

        assert len(result) == 2
        assert result[0]["version_number"] == 1
        assert result[1]["version_number"] == 2
        assert result[1]["regeneration_reason"] == "Added flow"


class TestGlobalServiceInstance:
    """Tests for global service instance management"""

    def test_get_artifact_versioning_service(self):
        """Test getting global service instance"""
        reset_artifact_versioning_service()
        service1 = get_artifact_versioning_service()
        service2 = get_artifact_versioning_service()

        assert service1 is service2

    def test_reset_artifact_versioning_service(self):
        """Test resetting global service instance"""
        reset_artifact_versioning_service()
        service1 = get_artifact_versioning_service()
        reset_artifact_versioning_service()
        service2 = get_artifact_versioning_service()

        assert service1 is not service2
