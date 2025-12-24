"""
Tests for LLMChain Service.

Tests cover:
- LLMChain creation for each phase
- Context window management
- Phase-specific parameter configuration
- Retry logic with exponential backoff
- Artifact generation
"""

import asyncio
import pytest
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from sqlalchemy.orm import Session

from models import User, PromptVersion
from llm_chain_service import LLMChainService
from prompt_template_service import PromptTemplateService
from error_handler import ValidationError


@pytest.fixture
def test_user(db: Session) -> User:
    """Create a test user"""
    user = User(
        user_id="test-user-123",
        email="test@example.com",
        password_hash="hashed_password",
        roles=["Admin"],
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def prompt_template_service(db: Session, test_user: User) -> PromptTemplateService:
    """Create a PromptTemplateService instance with initialized templates"""
    service = PromptTemplateService(db)
    service.initialize_default_templates(test_user.user_id)
    return service


@pytest.fixture
def llm_chain_service(prompt_template_service: PromptTemplateService) -> LLMChainService:
    """Create an LLMChainService instance"""
    service = LLMChainService(prompt_template_service)
    return service


class TestLLMChainInitialization:
    """Tests for LLMChain initialization"""

    @patch("llm_chain_service.get_llm_provider")
    def test_initialize_chains_success(
        self, mock_get_provider, llm_chain_service: LLMChainService
    ):
        """Test successful initialization of all LLMChains"""
        # Mock LLM provider
        mock_provider = Mock()
        mock_provider.get_llm_with_callbacks.return_value = Mock()
        mock_provider.param_config.get_phase_params.return_value = {
            "temperature": 0.3,
            "max_tokens": 2000,
        }
        mock_get_provider.return_value = mock_provider

        # Reinitialize service with mocked provider
        llm_chain_service.llm_provider = mock_provider

        # Initialize chains
        result = llm_chain_service.initialize_chains()

        assert result is True
        assert len(llm_chain_service.chains) == 7
        for phase in range(1, 8):
            assert phase in llm_chain_service.chains

    @patch("llm_chain_service.get_llm_provider")
    def test_initialize_chains_llm_provider_failure(
        self, mock_get_provider, llm_chain_service: LLMChainService
    ):
        """Test chain initialization when LLM provider fails"""
        # Mock LLM provider to return None
        mock_provider = Mock()
        mock_provider.get_llm_with_callbacks.return_value = None
        mock_get_provider.return_value = mock_provider

        llm_chain_service.llm_provider = mock_provider

        # Initialize chains
        result = llm_chain_service.initialize_chains()

        assert result is False

    def test_create_phase_chain_invalid_phase(self, llm_chain_service: LLMChainService):
        """Test creating chain with invalid phase"""
        with pytest.raises(ValidationError):
            llm_chain_service._create_phase_chain(8)

    def test_create_phase_chain_invalid_phase_zero(self, llm_chain_service: LLMChainService):
        """Test creating chain with phase 0"""
        with pytest.raises(ValidationError):
            llm_chain_service._create_phase_chain(0)


class TestArtifactGeneration:
    """Tests for artifact generation"""

    @pytest.mark.asyncio
    @patch("llm_chain_service.get_llm_provider")
    async def test_generate_artifact_success(
        self, mock_get_provider, llm_chain_service: LLMChainService
    ):
        """Test successful artifact generation"""
        # Mock LLM provider and chain
        mock_provider = Mock()
        mock_provider.get_llm_with_callbacks.return_value = Mock()
        mock_provider.param_config.get_phase_params.return_value = {
            "temperature": 0.3,
            "max_tokens": 2000,
        }
        mock_get_provider.return_value = mock_provider

        llm_chain_service.llm_provider = mock_provider

        # Mock chain
        mock_chain = Mock()
        mock_result = Mock()
        mock_result.content = "Generated artifact content"
        mock_chain.invoke.return_value = mock_result

        llm_chain_service.chains[1] = mock_chain

        # Generate artifact
        artifact = await llm_chain_service.generate_artifact(
            phase=1,
            feature_name="Test Feature",
            feature_description="Test description",
        )

        assert artifact == "Generated artifact content"
        mock_chain.invoke.assert_called_once()

    @pytest.mark.asyncio
    async def test_generate_artifact_invalid_phase(
        self, llm_chain_service: LLMChainService
    ):
        """Test artifact generation with invalid phase"""
        with pytest.raises(ValidationError):
            await llm_chain_service.generate_artifact(
                phase=8,
                feature_name="Test Feature",
                feature_description="Test description",
            )

    @pytest.mark.asyncio
    async def test_generate_artifact_missing_feature_name(
        self, llm_chain_service: LLMChainService
    ):
        """Test artifact generation with missing feature name"""
        with pytest.raises(ValidationError):
            await llm_chain_service.generate_artifact(
                phase=1,
                feature_name="",
                feature_description="Test description",
            )

    @pytest.mark.asyncio
    async def test_generate_artifact_missing_feature_description(
        self, llm_chain_service: LLMChainService
    ):
        """Test artifact generation with missing feature description"""
        with pytest.raises(ValidationError):
            await llm_chain_service.generate_artifact(
                phase=1,
                feature_name="Test Feature",
                feature_description="",
            )

    @pytest.mark.asyncio
    async def test_generate_artifact_chain_not_initialized(
        self, llm_chain_service: LLMChainService
    ):
        """Test artifact generation when chain not initialized"""
        with pytest.raises(ValidationError):
            await llm_chain_service.generate_artifact(
                phase=1,
                feature_name="Test Feature",
                feature_description="Test description",
            )

    @pytest.mark.asyncio
    @patch("llm_chain_service.get_llm_provider")
    async def test_generate_artifact_with_previous_artifacts(
        self, mock_get_provider, llm_chain_service: LLMChainService
    ):
        """Test artifact generation with previous artifacts"""
        # Mock LLM provider
        mock_provider = Mock()
        mock_provider.get_llm_with_callbacks.return_value = Mock()
        mock_provider.param_config.get_phase_params.return_value = {
            "temperature": 0.3,
            "max_tokens": 2000,
        }
        mock_get_provider.return_value = mock_provider

        llm_chain_service.llm_provider = mock_provider

        # Mock chain
        mock_chain = Mock()
        mock_result = Mock()
        mock_result.content = "Generated artifact content"
        mock_chain.invoke.return_value = mock_result

        llm_chain_service.chains[2] = mock_chain

        # Generate artifact with previous artifacts
        artifact = await llm_chain_service.generate_artifact(
            phase=2,
            feature_name="Test Feature",
            feature_description="Test description",
            previous_artifacts="Previous artifact content",
        )

        assert artifact == "Generated artifact content"

        # Verify chain was called with previous artifacts
        call_args = mock_chain.invoke.call_args
        assert call_args[0][0]["previous_artifacts"] == "Previous artifact content"

    @pytest.mark.asyncio
    @patch("llm_chain_service.get_llm_provider")
    async def test_generate_artifact_with_feedback(
        self, mock_get_provider, llm_chain_service: LLMChainService
    ):
        """Test artifact generation with user feedback"""
        # Mock LLM provider
        mock_provider = Mock()
        mock_provider.get_llm_with_callbacks.return_value = Mock()
        mock_provider.param_config.get_phase_params.return_value = {
            "temperature": 0.3,
            "max_tokens": 2000,
        }
        mock_get_provider.return_value = mock_provider

        llm_chain_service.llm_provider = mock_provider

        # Mock chain
        mock_chain = Mock()
        mock_result = Mock()
        mock_result.content = "Regenerated artifact content"
        mock_chain.invoke.return_value = mock_result

        llm_chain_service.chains[1] = mock_chain

        # Generate artifact with feedback
        artifact = await llm_chain_service.generate_artifact(
            phase=1,
            feature_name="Test Feature",
            feature_description="Test description",
            feedback="Please add more details",
        )

        assert artifact == "Regenerated artifact content"

        # Verify chain was called with feedback
        call_args = mock_chain.invoke.call_args
        assert call_args[0][0]["feedback"] == "Please add more details"


class TestRetryLogic:
    """Tests for retry logic with exponential backoff"""

    @pytest.mark.asyncio
    @patch("llm_chain_service.asyncio.sleep", new_callable=AsyncMock)
    async def test_execute_with_retry_success_first_attempt(
        self, mock_sleep, llm_chain_service: LLMChainService
    ):
        """Test successful execution on first attempt"""
        mock_chain = Mock()
        mock_result = Mock()
        mock_result.content = "Generated content"
        mock_chain.invoke.return_value = mock_result

        result = await llm_chain_service._execute_with_retry(
            mock_chain, {"test": "data"}, 1
        )

        assert result == "Generated content"
        mock_sleep.assert_not_called()

    @pytest.mark.asyncio
    @patch("llm_chain_service.asyncio.sleep", new_callable=AsyncMock)
    async def test_execute_with_retry_success_after_retries(
        self, mock_sleep, llm_chain_service: LLMChainService
    ):
        """Test successful execution after retries"""
        mock_chain = Mock()
        mock_result = Mock()
        mock_result.content = "Generated content"

        # Fail twice, succeed on third attempt
        mock_chain.invoke.side_effect = [
            Exception("Timeout"),
            Exception("Rate limit"),
            mock_result,
        ]

        result = await llm_chain_service._execute_with_retry(
            mock_chain, {"test": "data"}, 1
        )

        assert result == "Generated content"
        assert mock_sleep.call_count == 2

    @pytest.mark.asyncio
    @patch("llm_chain_service.asyncio.sleep", new_callable=AsyncMock)
    async def test_execute_with_retry_all_attempts_fail(
        self, mock_sleep, llm_chain_service: LLMChainService
    ):
        """Test failure after all retry attempts"""
        mock_chain = Mock()
        mock_chain.invoke.side_effect = Exception("Persistent error")

        with pytest.raises(Exception) as exc_info:
            await llm_chain_service._execute_with_retry(
                mock_chain, {"test": "data"}, 1
            )

        assert "Persistent error" in str(exc_info.value)
        assert mock_sleep.call_count == 2  # 2 retries after initial attempt

    def test_calculate_backoff_delay_first_attempt(self, llm_chain_service: LLMChainService):
        """Test backoff delay calculation for first attempt"""
        delay = llm_chain_service._calculate_backoff_delay(1)

        # Should be around 2 seconds (with jitter)
        assert 1.8 <= delay <= 2.2

    def test_calculate_backoff_delay_second_attempt(self, llm_chain_service: LLMChainService):
        """Test backoff delay calculation for second attempt"""
        delay = llm_chain_service._calculate_backoff_delay(2)

        # Should be around 4 seconds (with jitter)
        assert 3.6 <= delay <= 4.4

    def test_calculate_backoff_delay_third_attempt(self, llm_chain_service: LLMChainService):
        """Test backoff delay calculation for third attempt"""
        delay = llm_chain_service._calculate_backoff_delay(3)

        # Should be around 8 seconds (capped at MAX_RETRY_DELAY)
        assert 7.2 <= delay <= 8.8


class TestContextWindowManagement:
    """Tests for context window management"""

    def test_get_context_window_size_valid_phase(
        self, llm_chain_service: LLMChainService
    ):
        """Test getting context window size for valid phase"""
        for phase in range(1, 8):
            size = llm_chain_service.get_context_window_size(phase)
            assert 2000 <= size <= 8000

    def test_get_context_window_size_invalid_phase(
        self, llm_chain_service: LLMChainService
    ):
        """Test getting context window size for invalid phase"""
        with pytest.raises(ValidationError):
            llm_chain_service.get_context_window_size(8)


class TestParameterManagement:
    """Tests for LLM parameter management"""

    @patch("llm_chain_service.get_llm_provider")
    def test_update_phase_parameters_success(
        self, mock_get_provider, llm_chain_service: LLMChainService
    ):
        """Test successful parameter update"""
        # Mock LLM provider
        mock_provider = Mock()
        mock_provider.get_llm_with_callbacks.return_value = Mock()
        mock_provider.param_config.get_phase_params.return_value = {
            "temperature": 0.3,
            "max_tokens": 2000,
        }
        mock_provider.param_config.set_phase_params = Mock()
        mock_get_provider.return_value = mock_provider

        llm_chain_service.llm_provider = mock_provider

        # Update parameters
        new_params = {"temperature": 0.5, "max_tokens": 3000}
        result = llm_chain_service.update_phase_parameters(1, new_params)

        assert result is True
        mock_provider.param_config.set_phase_params.assert_called_once()

    def test_update_phase_parameters_invalid_phase(
        self, llm_chain_service: LLMChainService
    ):
        """Test parameter update with invalid phase"""
        with pytest.raises(ValidationError):
            llm_chain_service.update_phase_parameters(8, {"temperature": 0.5})

    def test_get_phase_parameters_valid_phase(
        self, llm_chain_service: LLMChainService
    ):
        """Test getting parameters for valid phase"""
        for phase in range(1, 8):
            params = llm_chain_service.get_phase_parameters(phase)
            assert isinstance(params, dict)
            assert "temperature" in params
            assert "max_tokens" in params

    def test_get_phase_parameters_invalid_phase(
        self, llm_chain_service: LLMChainService
    ):
        """Test getting parameters for invalid phase"""
        with pytest.raises(ValidationError):
            llm_chain_service.get_phase_parameters(8)


class TestChainRetrieval:
    """Tests for chain retrieval"""

    @patch("llm_chain_service.get_llm_provider")
    def test_get_chain_valid_phase(
        self, mock_get_provider, llm_chain_service: LLMChainService
    ):
        """Test getting chain for valid phase"""
        # Mock LLM provider
        mock_provider = Mock()
        mock_provider.get_llm_with_callbacks.return_value = Mock()
        mock_provider.param_config.get_phase_params.return_value = {
            "temperature": 0.3,
            "max_tokens": 2000,
        }
        mock_get_provider.return_value = mock_provider

        llm_chain_service.llm_provider = mock_provider

        # Initialize chains
        llm_chain_service.initialize_chains()

        # Get chain
        for phase in range(1, 8):
            chain = llm_chain_service.get_chain(phase)
            assert chain is not None

    def test_get_chain_invalid_phase(self, llm_chain_service: LLMChainService):
        """Test getting chain for invalid phase"""
        with pytest.raises(ValidationError):
            llm_chain_service.get_chain(8)

    def test_get_chain_not_initialized(self, llm_chain_service: LLMChainService):
        """Test getting chain that hasn't been initialized"""
        chain = llm_chain_service.get_chain(1)
        assert chain is None
