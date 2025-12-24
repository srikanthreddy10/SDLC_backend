"""
Tests for LangChain infrastructure configuration.

Tests cover:
- Token tracking callback functionality
- LLM parameter configuration per phase
- LLM provider initialization
- Token statistics tracking
"""

from unittest.mock import Mock, patch

import pytest
from langchain_config import (
    LangChainLLMProvider,
    LLMParameterConfig,
    TokenTrackingCallback,
    get_llm_provider,
    init_langchain,
)


class TestTokenTrackingCallback:
    """Tests for TokenTrackingCallback"""

    def test_initialization(self):
        """Test callback initialization"""
        callback = TokenTrackingCallback("openai", "gpt-4")
        assert callback.provider == "openai"
        assert callback.model == "gpt-4"
        assert callback.total_input_tokens == 0
        assert callback.total_output_tokens == 0
        assert callback.total_cost == 0.0
        assert callback.call_count == 0

    def test_token_tracking(self):
        """Test token tracking on LLM end"""
        callback = TokenTrackingCallback("openai", "gpt-4")

        # Mock LLMResult with token usage
        mock_result = Mock()
        mock_result.llm_output = {
            "usage": {
                "prompt_tokens": 100,
                "completion_tokens": 50,
            }
        }

        callback.on_llm_end(mock_result)

        assert callback.total_input_tokens == 100
        assert callback.total_output_tokens == 50
        assert callback.call_count == 1
        assert callback.total_cost > 0  # GPT-4 has non-zero cost

    def test_cost_calculation_openai(self):
        """Test cost calculation for OpenAI models"""
        callback = TokenTrackingCallback("openai", "gpt-4")
        cost = callback._calculate_cost(1000, 500)
        # GPT-4: input $0.03/1K, output $0.06/1K
        # Expected: (1000 * 0.00003) + (500 * 0.00006) = 0.03 + 0.03 = 0.06
        assert cost == pytest.approx(0.06, rel=1e-5)

    def test_cost_calculation_anthropic(self):
        """Test cost calculation for Anthropic models"""
        callback = TokenTrackingCallback("anthropic", "claude-3-opus")
        cost = callback._calculate_cost(1000, 500)
        # Claude 3 Opus: input $0.015/1K, output $0.075/1K
        # Expected: (1000 * 0.000015) + (500 * 0.000075) = 0.015 + 0.0375 = 0.0525
        assert cost == pytest.approx(0.0525, rel=1e-5)

    def test_cost_calculation_ollama(self):
        """Test cost calculation for Ollama (free)"""
        callback = TokenTrackingCallback("ollama", "llama2")
        cost = callback._calculate_cost(1000, 500)
        assert cost == 0.0  # Ollama is free

    def test_get_stats(self):
        """Test getting token statistics"""
        callback = TokenTrackingCallback("openai", "gpt-4")

        # Simulate multiple calls
        for _ in range(3):
            mock_result = Mock()
            mock_result.llm_output = {
                "usage": {
                    "prompt_tokens": 100,
                    "completion_tokens": 50,
                }
            }
            callback.on_llm_end(mock_result)

        stats = callback.get_stats()
        assert stats["provider"] == "openai"
        assert stats["model"] == "gpt-4"
        assert stats["total_input_tokens"] == 300
        assert stats["total_output_tokens"] == 150
        assert stats["total_tokens"] == 450
        assert stats["call_count"] == 3
        assert stats["avg_cost_per_call"] > 0


class TestLLMParameterConfig:
    """Tests for LLMParameterConfig"""

    def test_initialization(self):
        """Test parameter config initialization"""
        config = LLMParameterConfig()
        assert "requirements" in config.phase_params
        assert "architecture" in config.phase_params
        assert "implementation" in config.phase_params

    def test_get_phase_params(self):
        """Test getting parameters for a phase"""
        config = LLMParameterConfig()
        params = config.get_phase_params("requirements")

        assert params["temperature"] == 0.3
        assert params["max_tokens"] == 2000
        assert params["top_p"] == 0.9

    def test_get_phase_params_default(self):
        """Test getting parameters for unknown phase returns defaults"""
        config = LLMParameterConfig()
        params = config.get_phase_params("unknown_phase")

        # Should return requirements defaults
        assert params["temperature"] == 0.3
        assert params["max_tokens"] == 2000

    def test_set_phase_params(self):
        """Test setting parameters for a phase"""
        config = LLMParameterConfig()
        new_params = {
            "temperature": 0.5,
            "max_tokens": 3000,
            "top_p": 0.95,
        }

        config.set_phase_params("requirements", new_params)
        params = config.get_phase_params("requirements")

        assert params["temperature"] == 0.5
        assert params["max_tokens"] == 3000
        assert params["top_p"] == 0.95

    def test_set_phase_params_validation_temperature(self):
        """Test temperature validation"""
        config = LLMParameterConfig()

        with pytest.raises(ValueError, match="temperature must be between"):
            config.set_phase_params("requirements", {"temperature": 1.5})

        with pytest.raises(ValueError, match="temperature must be between"):
            config.set_phase_params("requirements", {"temperature": -0.1})

    def test_set_phase_params_validation_max_tokens(self):
        """Test max_tokens validation"""
        config = LLMParameterConfig()

        with pytest.raises(ValueError, match="max_tokens must be between"):
            config.set_phase_params("requirements", {"max_tokens": 500})

        with pytest.raises(ValueError, match="max_tokens must be between"):
            config.set_phase_params("requirements", {"max_tokens": 10000})

    def test_set_phase_params_validation_top_p(self):
        """Test top_p validation"""
        config = LLMParameterConfig()

        with pytest.raises(ValueError, match="top_p must be between"):
            config.set_phase_params("requirements", {"top_p": 1.5})

    def test_reset_to_defaults(self):
        """Test resetting parameters to defaults"""
        config = LLMParameterConfig()

        # Modify a parameter
        config.set_phase_params("requirements", {"temperature": 0.8})
        assert config.get_phase_params("requirements")["temperature"] == 0.8

        # Reset to defaults
        config.reset_to_defaults()
        assert config.get_phase_params("requirements")["temperature"] == 0.3


class TestLangChainLLMProvider:
    """Tests for LangChainLLMProvider"""

    @patch("langchain_config.get_settings")
    def test_initialization_openai(self, mock_get_settings):
        """Test LLM provider initialization with OpenAI"""
        mock_settings = Mock()
        mock_settings.llm.provider = "openai"
        mock_settings.llm.openai_api_key = "test-key"
        mock_settings.llm.openai_model = "gpt-4"
        mock_get_settings.return_value = mock_settings

        with patch("langchain_config.ChatOpenAI"):
            provider = LangChainLLMProvider()
            result = provider.initialize()

            assert result is True
            assert provider.llm is not None
            assert provider.token_callback is not None

    @patch("langchain_config.get_settings")
    def test_initialization_anthropic(self, mock_get_settings):
        """Test LLM provider initialization with Anthropic"""
        mock_settings = Mock()
        mock_settings.llm.provider = "anthropic"
        mock_settings.llm.anthropic_api_key = "test-key"
        mock_settings.llm.anthropic_model = "claude-3-opus"
        mock_get_settings.return_value = mock_settings

        with patch("langchain_config.ChatAnthropic"):
            provider = LangChainLLMProvider()
            result = provider.initialize()

            assert result is True
            assert provider.llm is not None

    @patch("langchain_config.get_settings")
    def test_initialization_ollama(self, mock_get_settings):
        """Test LLM provider initialization with Ollama"""
        mock_settings = Mock()
        mock_settings.llm.provider = "ollama"
        mock_settings.llm.ollama_base_url = "http://localhost:11434"
        mock_settings.llm.ollama_model = "llama2"
        mock_get_settings.return_value = mock_settings

        with patch("langchain_config.Ollama"):
            provider = LangChainLLMProvider()
            result = provider.initialize()

            assert result is True
            assert provider.llm is not None

    @patch("langchain_config.get_settings")
    def test_initialization_unknown_provider(self, mock_get_settings):
        """Test initialization with unknown provider"""
        mock_settings = Mock()
        mock_settings.llm.provider = "unknown"
        mock_get_settings.return_value = mock_settings

        provider = LangChainLLMProvider()
        result = provider.initialize()

        assert result is False
        assert provider.llm is None

    @patch("langchain_config.get_settings")
    def test_get_llm(self, mock_get_settings):
        """Test getting LLM instance"""
        mock_settings = Mock()
        mock_settings.llm.provider = "openai"
        mock_settings.llm.openai_api_key = "test-key"
        mock_settings.llm.openai_model = "gpt-4"
        mock_get_settings.return_value = mock_settings

        with patch("langchain_config.ChatOpenAI") as mock_openai:
            mock_llm = Mock()
            mock_openai.return_value = mock_llm

            provider = LangChainLLMProvider()
            provider.initialize()

            llm = provider.get_llm()
            assert llm is not None

    @patch("langchain_config.get_settings")
    def test_get_token_stats(self, mock_get_settings):
        """Test getting token statistics"""
        mock_settings = Mock()
        mock_settings.llm.provider = "openai"
        mock_settings.llm.openai_api_key = "test-key"
        mock_settings.llm.openai_model = "gpt-4"
        mock_get_settings.return_value = mock_settings

        with patch("langchain_config.ChatOpenAI"):
            provider = LangChainLLMProvider()
            provider.initialize()

            stats = provider.get_token_stats()
            assert "provider" in stats
            assert "model" in stats
            assert "total_input_tokens" in stats
            assert "total_output_tokens" in stats

    @patch("langchain_config.get_settings")
    def test_reset_token_stats(self, mock_get_settings):
        """Test resetting token statistics"""
        mock_settings = Mock()
        mock_settings.llm.provider = "openai"
        mock_settings.llm.openai_api_key = "test-key"
        mock_settings.llm.openai_model = "gpt-4"
        mock_get_settings.return_value = mock_settings

        with patch("langchain_config.ChatOpenAI"):
            provider = LangChainLLMProvider()
            provider.initialize()

            # Simulate some token usage
            if provider.token_callback:
                provider.token_callback.total_input_tokens = 100
                provider.token_callback.total_cost = 0.05

            provider.reset_token_stats()

            stats = provider.get_token_stats()
            assert stats["total_input_tokens"] == 0
            assert stats["total_cost"] == 0.0


class TestGlobalLLMProvider:
    """Tests for global LLM provider instance"""

    @patch("langchain_config.get_settings")
    def test_get_llm_provider_singleton(self, mock_get_settings):
        """Test that get_llm_provider returns singleton instance"""
        mock_settings = Mock()
        mock_settings.llm.provider = "openai"
        mock_settings.llm.openai_api_key = "test-key"
        mock_settings.llm.openai_model = "gpt-4"
        mock_get_settings.return_value = mock_settings

        with patch("langchain_config.ChatOpenAI"):
            provider1 = get_llm_provider()
            provider2 = get_llm_provider()

            # Should be the same instance
            assert provider1 is provider2

    @patch("langchain_config.get_settings")
    @patch("langchain_config.get_llm_provider")
    def test_init_langchain(self, mock_get_provider, mock_get_settings):
        """Test LangChain initialization"""
        mock_settings = Mock()
        mock_get_settings.return_value = mock_settings

        mock_provider = Mock()
        mock_provider.initialize.return_value = True
        mock_get_provider.return_value = mock_provider

        result = init_langchain()

        assert result is True
        mock_provider.initialize.assert_called_once()

    @patch("langchain_config.get_settings")
    @patch("langchain_config.get_llm_provider")
    def test_init_langchain_failure(self, mock_get_provider, mock_get_settings):
        """Test LangChain initialization failure"""
        mock_settings = Mock()
        mock_get_settings.return_value = mock_settings

        mock_provider = Mock()
        mock_provider.initialize.return_value = False
        mock_get_provider.return_value = mock_provider

        result = init_langchain()

        assert result is False
