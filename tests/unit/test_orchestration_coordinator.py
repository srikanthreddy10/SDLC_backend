"""
Tests for Orchestration Workflow Coordinator

Tests phase generation, feedback regeneration, and error handling.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from datetime import datetime
from sqlalchemy.orm import Session

from orchestration_coordinator import OrchestrationCoordinator
from models import Feature, User, ArtifactVersion, StateEvent
from error_handler import ValidationError, InternalServerError, ErrorCode


@pytest.fixture
def mock_services():
    """Create mock services"""
    return {
        "llm_chain_service": Mock(),
        "artifact_commit_service": Mock(),
        "artifact_versioning_service": Mock(),
        "semantic_search": Mock(),
        "policy_rag_service": Mock(),
        "policy_compliance_checker": Mock(),
    }


@pytest.fixture
def coordinator(mock_services):
    """Create orchestration coordinator with mocks"""
    return OrchestrationCoordinator(
        llm_chain_service=mock_services["llm_chain_service"],
        artifact_commit_service=mock_services["artifact_commit_service"],
        artifact_versioning_service=mock_services["artifact_versioning_service"],
        semantic_search=mock_services["semantic_search"],
        policy_rag_service=mock_services["policy_rag_service"],
        policy_compliance_checker=mock_services["policy_compliance_checker"],
    )


@pytest.fixture
def mock_db():
    """Create mock database session"""
    return Mock(spec=Session)


@pytest.fixture
def mock_feature():
    """Create mock feature"""
    feature = Mock(spec=Feature)
    feature.feature_id = "test-feature-123"
    feature.name = "Test Feature"
    feature.description = "Test feature description"
    feature.current_phase = 1
    feature.status = "phase-1-in-progress"
    feature.owner_id = "user-123"
    feature.owner = Mock()
    feature.owner.email = "owner@example.com"
    feature.updated_at = datetime.utcnow()
    return feature


@pytest.fixture
def mock_user():
    """Create mock user"""
    user = Mock(spec=User)
    user.user_id = "user-123"
    user.email = "user@example.com"
    user.roles = ["Developer"]
    return user


class TestPhaseGeneration:
    """Tests for phase generation orchestration"""

    @pytest.mark.asyncio
    async def test_orchestrate_phase_generation_success(
        self,
        coordinator,
        mock_db,
        mock_feature,
        mock_services,
    ):
        """Test successful phase generation"""
        # Setup mocks
        mock_services["llm_chain_service"].generate_artifact = AsyncMock(
            return_value="# Generated Requirements\n\nTest content"
        )
        mock_services["artifact_versioning_service"].create_version = Mock(
            return_value=Mock(version_number=1)
        )
        mock_services["artifact_commit_service"].commit_and_create_pr = AsyncMock(
            return_value={
                "pr_number": 1,
                "pr_url": "https://github.com/test/pull/1",
                "branch": "feature/test-feature/phase-1",
            }
        )
        mock_services["semantic_search"].search_similar_artifacts = AsyncMock(
            return_value=[]
        )
        mock_services["policy_rag_service"].retrieve_policies = AsyncMock(
            return_value=[]
        )
        mock_services["policy_compliance_checker"].check_compliance = Mock(
            return_value=[]
        )

        # Mock database query
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None

        # Execute
        result = await coordinator.orchestrate_phase_generation(
            db=mock_db,
            feature=mock_feature,
            phase=1,
            user_id="user-123",
        )

        # Verify
        assert result is True
        assert mock_feature.status == "phase-1-in-progress"
        assert mock_feature.current_phase == 1
        mock_services["llm_chain_service"].generate_artifact.assert_called_once()
        mock_services["artifact_versioning_service"].create_version.assert_called_once()
        mock_services["artifact_commit_service"].commit_and_create_pr.assert_called_once()

    @pytest.mark.asyncio
    async def test_orchestrate_phase_generation_invalid_phase(
        self,
        coordinator,
        mock_db,
        mock_feature,
    ):
        """Test phase generation with invalid phase"""
        with pytest.raises(ValidationError):
            await coordinator.orchestrate_phase_generation(
                db=mock_db,
                feature=mock_feature,
                phase=8,  # Invalid phase
                user_id="user-123",
            )

    @pytest.mark.asyncio
    async def test_orchestrate_phase_generation_artifact_validation_fails(
        self,
        coordinator,
        mock_db,
        mock_feature,
        mock_services,
    ):
        """Test phase generation when artifact validation fails"""
        # Setup mocks
        mock_services["llm_chain_service"].generate_artifact = AsyncMock(
            return_value=""  # Empty artifact will fail validation
        )
        mock_services["semantic_search"].search_similar_artifacts = AsyncMock(
            return_value=[]
        )
        mock_services["policy_rag_service"].retrieve_policies = AsyncMock(
            return_value=[]
        )

        # Mock database query
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None

        # Execute and verify
        with pytest.raises(InternalServerError):
            await coordinator.orchestrate_phase_generation(
                db=mock_db,
                feature=mock_feature,
                phase=1,
                user_id="user-123",
            )

    @pytest.mark.asyncio
    async def test_orchestrate_phase_generation_with_previous_artifacts(
        self,
        coordinator,
        mock_db,
        mock_feature,
        mock_services,
    ):
        """Test phase generation with previous artifacts"""
        # Setup mocks
        mock_artifact = Mock(spec=ArtifactVersion)
        mock_artifact.artifact_content = "# Previous Requirements"
        mock_artifact.version_number = 1

        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = mock_artifact

        mock_services["llm_chain_service"].generate_artifact = AsyncMock(
            return_value="# Generated Architecture"
        )
        mock_services["artifact_versioning_service"].create_version = Mock(
            return_value=Mock(version_number=1)
        )
        mock_services["artifact_commit_service"].commit_and_create_pr = AsyncMock(
            return_value={
                "pr_number": 2,
                "pr_url": "https://github.com/test/pull/2",
                "branch": "feature/test-feature/phase-2",
            }
        )
        mock_services["semantic_search"].search_similar_artifacts = AsyncMock(
            return_value=[]
        )
        mock_services["policy_rag_service"].retrieve_policies = AsyncMock(
            return_value=[]
        )
        mock_services["policy_compliance_checker"].check_compliance = Mock(
            return_value=[]
        )

        # Execute
        mock_feature.current_phase = 2
        result = await coordinator.orchestrate_phase_generation(
            db=mock_db,
            feature=mock_feature,
            phase=2,
            user_id="user-123",
        )

        # Verify
        assert result is True
        # Verify that previous artifacts were passed to LLM
        call_args = mock_services["llm_chain_service"].generate_artifact.call_args
        assert "previous_artifacts" in call_args.kwargs
        assert "# Previous Requirements" in call_args.kwargs["previous_artifacts"]


class TestFeedbackRegeneration:
    """Tests for feedback regeneration orchestration"""

    @pytest.mark.asyncio
    async def test_orchestrate_feedback_regeneration_success(
        self,
        coordinator,
        mock_db,
        mock_feature,
        mock_services,
    ):
        """Test successful feedback regeneration"""
        # Setup mocks
        mock_services["llm_chain_service"].generate_artifact = AsyncMock(
            return_value="# Regenerated Requirements with feedback"
        )
        mock_services["artifact_versioning_service"].create_version = Mock(
            return_value=Mock(version_number=2)
        )
        mock_services["artifact_commit_service"].update_pr_with_artifact = AsyncMock(
            return_value={
                "pr_number": 1,
                "pr_url": "https://github.com/test/pull/1",
                "branch": "feature/test-feature/phase-1",
            }
        )
        mock_services["semantic_search"].search_similar_artifacts = AsyncMock(
            return_value=[]
        )
        mock_services["policy_rag_service"].retrieve_policies = AsyncMock(
            return_value=[]
        )
        mock_services["policy_compliance_checker"].check_compliance = Mock(
            return_value=[]
        )

        # Mock database query
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None

        # Execute
        result = await coordinator.orchestrate_feedback_regeneration(
            db=mock_db,
            feature=mock_feature,
            phase=1,
            feedback="Please add more details",
            user_id="user-123",
        )

        # Verify
        assert result is True
        mock_services["llm_chain_service"].generate_artifact.assert_called_once()
        mock_services["artifact_versioning_service"].create_version.assert_called_once()
        mock_services["artifact_commit_service"].update_pr_with_artifact.assert_called_once()

    @pytest.mark.asyncio
    async def test_orchestrate_feedback_regeneration_empty_feedback(
        self,
        coordinator,
        mock_db,
        mock_feature,
    ):
        """Test feedback regeneration with empty feedback"""
        with pytest.raises(ValidationError):
            await coordinator.orchestrate_feedback_regeneration(
                db=mock_db,
                feature=mock_feature,
                phase=1,
                feedback="",  # Empty feedback
                user_id="user-123",
            )

    @pytest.mark.asyncio
    async def test_orchestrate_feedback_regeneration_invalid_phase(
        self,
        coordinator,
        mock_db,
        mock_feature,
    ):
        """Test feedback regeneration with invalid phase"""
        with pytest.raises(ValidationError):
            await coordinator.orchestrate_feedback_regeneration(
                db=mock_db,
                feature=mock_feature,
                phase=8,  # Invalid phase
                feedback="Please fix this",
                user_id="user-123",
            )

    @pytest.mark.asyncio
    async def test_orchestrate_feedback_regeneration_with_collected_feedback(
        self,
        coordinator,
        mock_db,
        mock_feature,
        mock_services,
    ):
        """Test feedback regeneration collects all previous feedback"""
        # Setup mocks
        mock_event = Mock(spec=StateEvent)
        mock_event.payload = {"reason": "Previous feedback"}

        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [
            mock_event
        ]
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None

        mock_services["llm_chain_service"].generate_artifact = AsyncMock(
            return_value="# Regenerated with all feedback"
        )
        mock_services["artifact_versioning_service"].create_version = Mock(
            return_value=Mock(version_number=2)
        )
        mock_services["artifact_commit_service"].update_pr_with_artifact = AsyncMock(
            return_value={
                "pr_number": 1,
                "pr_url": "https://github.com/test/pull/1",
                "branch": "feature/test-feature/phase-1",
            }
        )
        mock_services["semantic_search"].search_similar_artifacts = AsyncMock(
            return_value=[]
        )
        mock_services["policy_rag_service"].retrieve_policies = AsyncMock(
            return_value=[]
        )
        mock_services["policy_compliance_checker"].check_compliance = Mock(
            return_value=[]
        )

        # Execute
        result = await coordinator.orchestrate_feedback_regeneration(
            db=mock_db,
            feature=mock_feature,
            phase=1,
            feedback="New feedback",
            user_id="user-123",
        )

        # Verify
        assert result is True
        # Verify that feedback was collected
        call_args = mock_services["llm_chain_service"].generate_artifact.call_args
        assert "feedback" in call_args.kwargs
        assert "New feedback" in call_args.kwargs["feedback"]
        assert "Previous feedback" in call_args.kwargs["feedback"]


class TestHelperMethods:
    """Tests for helper methods"""

    def test_get_previous_artifacts(self, coordinator, mock_db, mock_feature):
        """Test retrieving previous artifacts"""
        # Setup mocks
        mock_artifact_1 = Mock(spec=ArtifactVersion)
        mock_artifact_1.artifact_content = "# Requirements"

        mock_artifact_2 = Mock(spec=ArtifactVersion)
        mock_artifact_2.artifact_content = "# Architecture"

        mock_db.query.return_value.filter.return_value.order_by.return_value.first.side_effect = [
            mock_artifact_1,
            mock_artifact_2,
        ]

        # Execute
        result = coordinator._get_previous_artifacts(mock_db, mock_feature, 3)

        # Verify
        assert "# Requirements" in result
        assert "# Architecture" in result
        assert "---" in result  # Separator between artifacts

    @pytest.mark.asyncio
    async def test_get_similar_artifacts(self, coordinator, mock_services):
        """Test retrieving similar artifacts"""
        # Setup mocks
        mock_services["semantic_search"].search_similar_artifacts = AsyncMock(
            return_value=[
                {
                    "feature_name": "Similar Feature 1",
                    "content": "Similar content 1",
                },
                {
                    "feature_name": "Similar Feature 2",
                    "content": "Similar content 2",
                },
            ]
        )

        # Execute
        result = await coordinator._get_similar_artifacts(
            feature_id="test-feature",
            feature_description="Test description",
            phase=1,
        )

        # Verify
        assert "Similar Feature 1" in result
        assert "Similar Feature 2" in result

    @pytest.mark.asyncio
    async def test_get_relevant_policies(self, coordinator, mock_services):
        """Test retrieving relevant policies"""
        # Setup mocks
        mock_services["policy_rag_service"].retrieve_policies = AsyncMock(
            return_value=[
                {
                    "name": "Security Policy",
                    "content": "Security guidelines",
                },
                {
                    "name": "Performance Policy",
                    "content": "Performance guidelines",
                },
            ]
        )

        # Execute
        result = await coordinator._get_relevant_policies(
            feature_description="Test description",
            phase=1,
        )

        # Verify
        assert len(result) == 2
        assert result[0]["name"] == "Security Policy"
        assert result[1]["name"] == "Performance Policy"

    def test_validate_artifact_success(self, coordinator):
        """Test artifact validation success"""
        # Execute
        result = coordinator._validate_artifact(
            artifact_content="# Valid artifact with sufficient content for validation",
            phase=1,
        )

        # Verify
        assert result is True

    def test_validate_artifact_failure_empty(self, coordinator):
        """Test artifact validation failure with empty content"""
        # Execute
        result = coordinator._validate_artifact(
            artifact_content="",
            phase=1,
        )

        # Verify
        assert result is False

    def test_validate_artifact_failure_too_short(self, coordinator):
        """Test artifact validation failure with too short content"""
        # Execute
        result = coordinator._validate_artifact(
            artifact_content="Short",
            phase=1,
        )

        # Verify
        assert result is False

    def test_validate_artifact_failure_truncated(self, coordinator):
        """Test artifact validation failure with truncated content"""
        # Execute
        result = coordinator._validate_artifact(
            artifact_content="# Valid artifact but truncated...",
            phase=1,
        )

        # Verify
        assert result is False

    def test_check_policy_compliance_no_violations(self, coordinator, mock_services):
        """Test policy compliance check with no violations"""
        # Setup mocks
        mock_services["policy_compliance_checker"].check_compliance = Mock(
            return_value=[]
        )

        # Execute
        result = coordinator._check_policy_compliance(
            artifact_content="# Compliant artifact",
            policies=[{"name": "Security Policy"}],
            phase=1,
        )

        # Verify
        assert result == []

    def test_check_policy_compliance_with_violations(self, coordinator, mock_services):
        """Test policy compliance check with violations"""
        # Setup mocks
        violations = [
            {
                "policy": "Security Policy",
                "violation": "Missing authentication",
            }
        ]
        mock_services["policy_compliance_checker"].check_compliance = Mock(
            return_value=violations
        )

        # Execute
        result = coordinator._check_policy_compliance(
            artifact_content="# Non-compliant artifact",
            policies=[{"name": "Security Policy"}],
            phase=1,
        )

        # Verify
        assert len(result) == 1
        assert result[0]["policy"] == "Security Policy"

    def test_collect_phase_feedback(self, coordinator, mock_db, mock_feature):
        """Test collecting phase feedback"""
        # Setup mocks
        mock_event_1 = Mock(spec=StateEvent)
        mock_event_1.payload = {"reason": "First feedback"}

        mock_event_2 = Mock(spec=StateEvent)
        mock_event_2.payload = {"reason": "Second feedback"}

        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [
            mock_event_1,
            mock_event_2,
        ]

        # Execute
        result = coordinator._collect_phase_feedback(
            mock_db,
            mock_feature,
            phase=1,
            new_feedback="New feedback",
        )

        # Verify
        assert "New feedback" in result
        assert "First feedback" in result
        assert "Second feedback" in result
