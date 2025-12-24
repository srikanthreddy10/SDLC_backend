"""
Tests for Mock LLM Service.

Tests cover:
- Mock LLM provider initialization
- Mock artifact generation for each phase
- Token statistics tracking
- Mock LLMChain behavior
- Integration with LangChain config
"""

from unittest.mock import MagicMock, patch

from langchain_config import LangChainLLMProvider
from mock_llm_service import MockLLMChain, MockLLMProvider, MockLLMResult


class TestMockLLMProvider:
    """Tests for MockLLMProvider class."""

    def test_mock_provider_initialization(self) -> None:
        """Test mock provider initializes successfully."""
        provider = MockLLMProvider()
        assert provider.initialize() is True
        assert provider.call_count == 0
        assert provider.total_tokens == 0

    def test_mock_provider_get_llm(self) -> None:
        """Test get_llm returns self."""
        provider = MockLLMProvider()
        llm = provider.get_llm()
        assert llm is provider

    def test_mock_provider_get_llm_with_callbacks(self) -> None:
        """Test get_llm_with_callbacks returns self."""
        provider = MockLLMProvider()
        llm = provider.get_llm_with_callbacks("requirements")
        assert llm is provider

    def test_mock_provider_invoke_requirements(self) -> None:
        """Test mock provider returns requirements artifact."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "User Auth",
            "feature_description": "Implement user authentication",
            "previous_artifacts": "",
            "feedback": "",
            "phase": "requirements",
        }

        result = provider.invoke(input_data)

        assert isinstance(result, MockLLMResult)
        assert result.content is not None
        assert len(result.content) > 0
        assert "Requirements Specification" in result.content
        assert provider.call_count == 1
        assert provider.total_tokens > 0

    def test_mock_provider_invoke_architecture(self) -> None:
        """Test mock provider returns architecture artifact."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "User Auth",
            "feature_description": "Implement user authentication",
            "previous_artifacts": "",
            "feedback": "",
            "phase": "architecture",
        }

        result = provider.invoke(input_data)

        assert isinstance(result, MockLLMResult)
        assert "Architecture Design Document" in result.content
        assert provider.call_count == 1

    def test_mock_provider_invoke_implementation(self) -> None:
        """Test mock provider returns implementation artifact."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "User Auth",
            "feature_description": "Implement user authentication",
            "previous_artifacts": "",
            "feedback": "",
            "phase": "implementation",
        }

        result = provider.invoke(input_data)

        assert isinstance(result, MockLLMResult)
        assert "Implementation Skeleton" in result.content

    def test_mock_provider_invoke_tests(self) -> None:
        """Test mock provider returns tests artifact."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "User Auth",
            "feature_description": "Implement user authentication",
            "previous_artifacts": "",
            "feedback": "",
            "phase": "tests",
        }

        result = provider.invoke(input_data)

        assert isinstance(result, MockLLMResult)
        assert "Test Suite" in result.content

    def test_mock_provider_invoke_ci_cd(self) -> None:
        """Test mock provider returns CI/CD artifact."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "User Auth",
            "feature_description": "Implement user authentication",
            "previous_artifacts": "",
            "feedback": "",
            "phase": "ci_cd",
        }

        result = provider.invoke(input_data)

        assert isinstance(result, MockLLMResult)
        assert "CI/CD Pipeline" in result.content

    def test_mock_provider_invoke_deployment(self) -> None:
        """Test mock provider returns deployment artifact."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "User Auth",
            "feature_description": "Implement user authentication",
            "previous_artifacts": "",
            "feedback": "",
            "phase": "deployment",
        }

        result = provider.invoke(input_data)

        assert isinstance(result, MockLLMResult)
        assert "Deployment Guide" in result.content

    def test_mock_provider_invoke_monitoring(self) -> None:
        """Test mock provider returns monitoring artifact."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "User Auth",
            "feature_description": "Implement user authentication",
            "previous_artifacts": "",
            "feedback": "",
            "phase": "monitoring",
        }

        result = provider.invoke(input_data)

        assert isinstance(result, MockLLMResult)
        assert "Monitoring & Observability" in result.content

    def test_mock_provider_invoke_default_phase(self) -> None:
        """Test mock provider returns requirements for unknown phase."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "User Auth",
            "feature_description": "Implement user authentication",
            "previous_artifacts": "",
            "feedback": "",
            "phase": "unknown",
        }

        result = provider.invoke(input_data)

        assert isinstance(result, MockLLMResult)
        assert "Requirements Specification" in result.content

    def test_mock_provider_multiple_invocations(self) -> None:
        """Test mock provider tracks multiple invocations."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "User Auth",
            "feature_description": "Implement user authentication",
            "previous_artifacts": "",
            "feedback": "",
            "phase": "requirements",
        }

        result1 = provider.invoke(input_data)
        result2 = provider.invoke(input_data)
        result3 = provider.invoke(input_data)

        assert provider.call_count == 3
        assert provider.total_tokens > 0
        assert result1.content == result2.content == result3.content

    def test_mock_provider_get_token_stats(self) -> None:
        """Test mock provider returns token statistics."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "User Auth",
            "feature_description": "Implement user authentication",
            "previous_artifacts": "",
            "feedback": "",
            "phase": "requirements",
        }

        provider.invoke(input_data)
        stats = provider.get_token_stats()

        assert stats["provider"] == "mock"
        assert stats["model"] == "mock-model"
        assert stats["call_count"] == 1
        assert stats["total_tokens"] > 0
        assert stats["total_cost"] == 0.0
        assert stats["avg_cost_per_call"] == 0.0

    def test_mock_provider_reset_token_stats(self) -> None:
        """Test mock provider resets token statistics."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "User Auth",
            "feature_description": "Implement user authentication",
            "previous_artifacts": "",
            "feedback": "",
            "phase": "requirements",
        }

        provider.invoke(input_data)
        assert provider.call_count == 1
        assert provider.total_tokens > 0

        provider.reset_token_stats()

        assert provider.call_count == 0
        assert provider.total_tokens == 0


class TestMockLLMResult:
    """Tests for MockLLMResult class."""

    def test_mock_result_initialization(self) -> None:
        """Test mock result initializes with content."""
        content = "Test artifact content"
        result = MockLLMResult(content=content)

        assert result.content == content

    def test_mock_result_str_conversion(self) -> None:
        """Test mock result converts to string."""
        content = "Test artifact content"
        result = MockLLMResult(content=content)

        assert str(result) == content


class TestMockLLMChain:
    """Tests for MockLLMChain class."""

    def test_mock_chain_initialization(self) -> None:
        """Test mock chain initializes with provider and phase."""
        provider = MockLLMProvider()
        chain = MockLLMChain(provider, phase=1)

        assert chain.mock_provider is provider
        assert chain.phase == 1

    def test_mock_chain_invoke(self) -> None:
        """Test mock chain invokes provider."""
        provider = MockLLMProvider()
        chain = MockLLMChain(provider, phase=1)
        input_data = {
            "feature_name": "User Auth",
            "feature_description": "Implement user authentication",
            "previous_artifacts": "",
            "feedback": "",
        }

        result = chain.invoke(input_data)

        assert isinstance(result, MockLLMResult)
        assert result.content is not None
        assert len(result.content) > 0

    def test_mock_chain_invoke_all_phases(self) -> None:
        """Test mock chain works for all phases."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "User Auth",
            "feature_description": "Implement user authentication",
            "previous_artifacts": "",
            "feedback": "",
        }

        for phase in range(1, 8):
            chain = MockLLMChain(provider, phase=phase)
            result = chain.invoke(input_data)

            assert isinstance(result, MockLLMResult)
            assert result.content is not None
            assert len(result.content) > 0

    def test_mock_chain_pipe_operator(self) -> None:
        """Test mock chain supports pipe operator."""
        provider = MockLLMProvider()
        chain = MockLLMChain(provider, phase=1)

        # Test pipe operator returns self
        result = chain | None
        assert result is chain


class TestMockLLMIntegration:
    """Integration tests for mock LLM with LangChain config."""

    @patch("langchain_config.get_settings")
    def test_langchain_provider_with_mock_enabled(self, mock_get_settings: MagicMock) -> None:
        """Test LangChainLLMProvider initializes with mock when enabled."""
        # Setup mock settings
        mock_settings = MagicMock()
        mock_settings.app.use_mock_llm = True
        mock_settings.llm.provider = "openai"
        mock_get_settings.return_value = mock_settings

        # Create provider
        provider = LangChainLLMProvider()
        result = provider.initialize()

        assert result is True
        assert provider.llm is not None
        assert isinstance(provider.llm, MockLLMProvider)

    @patch("langchain_config.get_settings")
    def test_langchain_provider_get_llm_with_mock(self, mock_get_settings: MagicMock) -> None:
        """Test LangChainLLMProvider returns mock LLM with callbacks."""
        # Setup mock settings
        mock_settings = MagicMock()
        mock_settings.app.use_mock_llm = True
        mock_settings.llm.provider = "openai"
        mock_get_settings.return_value = mock_settings

        # Create provider
        provider = LangChainLLMProvider()
        provider.initialize()

        # Get LLM with callbacks
        llm = provider.get_llm_with_callbacks("requirements")

        assert llm is not None
        assert isinstance(llm, MockLLMProvider)

    @patch("langchain_config.get_settings")
    def test_langchain_provider_token_stats_with_mock(self, mock_get_settings: MagicMock) -> None:
        """Test LangChainLLMProvider returns token stats from mock."""
        # Setup mock settings
        mock_settings = MagicMock()
        mock_settings.app.use_mock_llm = True
        mock_settings.llm.provider = "openai"
        mock_get_settings.return_value = mock_settings

        # Create provider
        provider = LangChainLLMProvider()
        provider.initialize()

        # Invoke mock LLM to generate some stats
        llm = provider.get_llm()
        if llm:
            llm.invoke(
                {
                    "feature_name": "Test",
                    "feature_description": "Test description",
                    "previous_artifacts": "",
                    "feedback": "",
                    "phase": "requirements",
                }
            )

        # Get token stats
        stats = provider.get_token_stats()

        assert stats.get("provider") == "mock"
        assert stats.get("model") == "mock-model"
        assert stats.get("total_cost") == 0.0


class TestMockLLMEdgeCases:
    """Edge case tests for mock LLM service."""

    def test_mock_provider_empty_input(self) -> None:
        """Test mock provider handles empty input gracefully."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "",
            "feature_description": "",
            "previous_artifacts": "",
            "feedback": "",
            "phase": "requirements",
        }

        result = provider.invoke(input_data)

        assert isinstance(result, MockLLMResult)
        assert result.content is not None

    def test_mock_provider_large_input(self) -> None:
        """Test mock provider handles large input gracefully."""
        provider = MockLLMProvider()
        large_text = "x" * 10000
        input_data = {
            "feature_name": large_text,
            "feature_description": large_text,
            "previous_artifacts": large_text,
            "feedback": large_text,
            "phase": "requirements",
        }

        result = provider.invoke(input_data)

        assert isinstance(result, MockLLMResult)
        assert result.content is not None

    def test_mock_provider_special_characters(self) -> None:
        """Test mock provider handles special characters in input."""
        provider = MockLLMProvider()
        input_data = {
            "feature_name": "User Auth™ © ® 🚀",
            "feature_description": "Implement user authentication with special chars: <>&\"'",
            "previous_artifacts": "",
            "feedback": "",
            "phase": "requirements",
        }

        result = provider.invoke(input_data)

        assert isinstance(result, MockLLMResult)
        assert result.content is not None

    def test_mock_chain_phase_mapping(self) -> None:
        """Test mock chain correctly maps phase numbers to names."""
        provider = MockLLMProvider()
        phase_mapping = {
            1: "requirements",
            2: "architecture",
            3: "implementation",
            4: "tests",
            5: "ci_cd",
            6: "deployment",
            7: "monitoring",
        }

        for phase_num, phase_name in phase_mapping.items():
            chain = MockLLMChain(provider, phase=phase_num)
            assert chain.phase_names[phase_num] == phase_name
