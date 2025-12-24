"""
LangChain infrastructure configuration and initialization.

This module sets up LangChain components for:
- LLM provider configuration (OpenAI, Anthropic, Ollama)
- Token tracking and cost calculation via callbacks
- LLM parameter management
- LLM chain initialization
- Mock LLM support for development (toggled via USE_MOCK_LLM env var)
"""

import logging
from functools import lru_cache
from typing import Any, Dict, Optional

from core.config import get_settings
from langchain_anthropic import ChatAnthropic
from langchain_community.llms import Ollama
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult
from langchain_openai import ChatOpenAI

logger = logging.getLogger(__name__)


class TokenTrackingCallback(BaseCallbackHandler):
    """
    Custom callback handler for tracking token usage and cost calculation.

    Tracks:
    - Input tokens
    - Output tokens
    - Total tokens
    - Estimated cost based on provider pricing
    """

    def __init__(self, provider: str, model: str):
        """
        Initialize token tracking callback.

        Args:
            provider: LLM provider name (openai, anthropic, ollama)
            model: Model name/identifier
        """
        self.provider = provider
        self.model = model
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cost = 0.0
        self.call_count = 0

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        """
        Called when LLM call ends. Extract token usage and calculate cost.

        Args:
            response: LLMResult containing generation info
            **kwargs: Additional arguments
        """
        self.call_count += 1

        # Extract token usage from response
        if response.llm_output:
            usage = response.llm_output.get("usage", {})
            input_tokens = usage.get("prompt_tokens", 0)
            output_tokens = usage.get("completion_tokens", 0)

            self.total_input_tokens += input_tokens
            self.total_output_tokens += output_tokens

            # Calculate cost based on provider pricing
            cost = self._calculate_cost(input_tokens, output_tokens)
            self.total_cost += cost

            logger.info(
                "LLM call completed",
                extra={
                    "provider": self.provider,
                    "model": self.model,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "total_tokens": input_tokens + output_tokens,
                    "cost": cost,
                    "call_count": self.call_count,
                },
            )

    def _calculate_cost(self, input_tokens: int, output_tokens: int) -> float:
        """
        Calculate estimated cost based on provider pricing.

        Args:
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens

        Returns:
            Estimated cost in USD
        """
        # Pricing as of 2024 (update as needed)
        pricing = {
            "openai": {
                "gpt-4": {
                    "input": 0.00003,  # $0.03 per 1K tokens
                    "output": 0.00006,  # $0.06 per 1K tokens
                },
                "gpt-4-turbo": {
                    "input": 0.00001,  # $0.01 per 1K tokens
                    "output": 0.00003,  # $0.03 per 1K tokens
                },
                "gpt-3.5-turbo": {
                    "input": 0.0000005,  # $0.0005 per 1K tokens
                    "output": 0.0000015,  # $0.0015 per 1K tokens
                },
            },
            "anthropic": {
                "claude-3-opus": {
                    "input": 0.000015,  # $0.015 per 1K tokens
                    "output": 0.000075,  # $0.075 per 1K tokens
                },
                "claude-3-sonnet": {
                    "input": 0.000003,  # $0.003 per 1K tokens
                    "output": 0.000015,  # $0.015 per 1K tokens
                },
                "claude-3-haiku": {
                    "input": 0.00000025,  # $0.00025 per 1K tokens
                    "output": 0.00000125,  # $0.00125 per 1K tokens
                },
            },
            "ollama": {
                "default": {
                    "input": 0.0,  # Free (local)
                    "output": 0.0,  # Free (local)
                },
            },
        }

        # Get pricing for provider and model
        provider_pricing = pricing.get(self.provider, {})
        model_pricing = provider_pricing.get(self.model, provider_pricing.get("default", {}))

        if not model_pricing:
            logger.warning(f"No pricing found for {self.provider}/{self.model}, assuming free")
            return 0.0

        input_cost = input_tokens * model_pricing.get("input", 0)
        output_cost = output_tokens * model_pricing.get("output", 0)

        return input_cost + output_cost

    def get_stats(self) -> Dict[str, Any]:
        """
        Get token tracking statistics.

        Returns:
            Dictionary with token usage and cost statistics
        """
        return {
            "provider": self.provider,
            "model": self.model,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_tokens": self.total_input_tokens + self.total_output_tokens,
            "total_cost": self.total_cost,
            "call_count": self.call_count,
            "avg_cost_per_call": (self.total_cost / self.call_count if self.call_count > 0 else 0),
        }


class LLMParameterConfig:
    """
    Configuration for LLM parameters per phase.

    Stores and manages temperature, max_tokens, top_p, and other parameters
    for each phase of artifact generation.
    """

    # Default parameters per phase
    DEFAULT_PHASE_PARAMS = {
        "requirements": {
            "temperature": 0.3,
            "max_tokens": 2000,
            "top_p": 0.9,
        },
        "architecture": {
            "temperature": 0.4,
            "max_tokens": 3000,
            "top_p": 0.9,
        },
        "implementation": {
            "temperature": 0.2,
            "max_tokens": 4000,
            "top_p": 0.9,
        },
        "tests": {
            "temperature": 0.3,
            "max_tokens": 2500,
            "top_p": 0.9,
        },
        "ci_cd": {
            "temperature": 0.2,
            "max_tokens": 2000,
            "top_p": 0.9,
        },
        "deployment": {
            "temperature": 0.2,
            "max_tokens": 2000,
            "top_p": 0.9,
        },
        "monitoring": {
            "temperature": 0.3,
            "max_tokens": 1500,
            "top_p": 0.9,
        },
    }

    def __init__(self):
        """Initialize LLM parameter configuration."""
        self.phase_params = self.DEFAULT_PHASE_PARAMS.copy()

    def get_phase_params(self, phase: str) -> Dict[str, Any]:
        """
        Get parameters for a specific phase.

        Args:
            phase: Phase name (requirements, architecture, etc.)

        Returns:
            Dictionary with LLM parameters for the phase
        """
        return self.phase_params.get(phase, self.DEFAULT_PHASE_PARAMS["requirements"])

    def set_phase_params(self, phase: str, params: Dict[str, Any]) -> None:
        """
        Set parameters for a specific phase.

        Args:
            phase: Phase name
            params: Dictionary with LLM parameters
        """
        # Validate parameters
        if "temperature" in params:
            if not 0.0 <= params["temperature"] <= 1.0:
                raise ValueError("temperature must be between 0.0 and 1.0")

        if "max_tokens" in params:
            if params["max_tokens"] < 1000 or params["max_tokens"] > 8000:
                raise ValueError("max_tokens must be between 1000 and 8000")

        if "top_p" in params:
            if not 0.0 <= params["top_p"] <= 1.0:
                raise ValueError("top_p must be between 0.0 and 1.0")

        self.phase_params[phase] = params
        logger.info("Updated LLM parameters for phase '%s'", phase, extra={"params": params})

    def reset_to_defaults(self) -> None:
        """Reset all phase parameters to defaults."""
        self.phase_params = self.DEFAULT_PHASE_PARAMS.copy()
        logger.info("Reset LLM parameters to defaults")  # type: ignore


class LangChainLLMProvider:
    """
    Factory for creating LangChain LLM instances based on provider configuration.

    Supports:
    - OpenAI (GPT-4, GPT-3.5-turbo)
    - Anthropic (Claude 3 models)
    - Ollama (local models)
    """

    def __init__(self) -> None:
        """Initialize LLM provider."""
        self.settings = get_settings()
        self.param_config: LLMParameterConfig = LLMParameterConfig()  # type: ignore
        self.token_callback: Optional[TokenTrackingCallback] = None
        self.llm: Optional[Any] = None

    def initialize(self) -> bool:
        """
        Initialize LLM provider based on configuration.

        Returns:
            True if initialization successful, False otherwise
        """
        try:
            # Check if mock LLM is enabled
            if self.settings.app.use_mock_llm:
                from mock_llm_service import MockLLMProvider

                self.llm = MockLLMProvider()
                self.llm.initialize()
                logger.info("Initialized mock LLM provider (development mode)")
                return True

            provider = self.settings.llm.provider

            if provider == "openai":
                self.llm = self._create_openai_llm()
                logger.info(
                    "Initialized OpenAI LLM",
                    extra={"model": self.settings.llm.openai_model},
                )
            elif provider == "anthropic":
                self.llm = self._create_anthropic_llm()
                logger.info(
                    "Initialized Anthropic LLM",
                    extra={"model": self.settings.llm.anthropic_model},
                )
            elif provider == "ollama":
                self.llm = self._create_ollama_llm()
                logger.info(
                    "Initialized Ollama LLM",
                    extra={"model": self.settings.llm.ollama_model},
                )
            else:
                logger.error(f"Unknown LLM provider: {provider}")
                return False

            # Initialize token tracking callback
            model_name = self._get_current_model_name()
            self.token_callback = TokenTrackingCallback(provider, model_name)

            return True
        except Exception as e:
            logger.error(f"Failed to initialize LLM provider: {e}", exc_info=True)
            return False

    def _create_openai_llm(self) -> ChatOpenAI:
        """
        Create OpenAI LLM instance.

        Returns:
            ChatOpenAI instance
        """
        return ChatOpenAI(
            api_key=self.settings.llm.openai_api_key,
            model=self.settings.llm.openai_model,
            temperature=0.3,
            max_tokens=2000,
        )

    def _create_anthropic_llm(self) -> ChatAnthropic:
        """
        Create Anthropic LLM instance.

        Returns:
            ChatAnthropic instance
        """
        return ChatAnthropic(
            api_key=self.settings.llm.anthropic_api_key,
            model=self.settings.llm.anthropic_model,
            temperature=0.3,
            max_tokens=2000,
        )

    def _create_ollama_llm(self) -> Ollama:
        """
        Create Ollama LLM instance.

        Returns:
            Ollama instance
        """
        return Ollama(
            base_url=self.settings.llm.ollama_base_url,
            model=self.settings.llm.ollama_model,
            temperature=0.3,
        )

    def _get_current_model_name(self) -> str:
        """
        Get the current model name based on provider.

        Returns:
            Model name string
        """
        provider = self.settings.llm.provider
        if provider == "openai":
            return self.settings.llm.openai_model
        elif provider == "anthropic":
            return self.settings.llm.anthropic_model
        elif provider == "ollama":
            return self.settings.llm.ollama_model
        return "unknown"

    def get_llm(self) -> Optional[Any]:
        """
        Get the initialized LLM instance.

        Returns:
            LLM instance or None if not initialized
        """
        return self.llm

    def get_llm_with_callbacks(self, phase: str) -> Optional[Any]:
        """
        Get LLM instance with callbacks configured for a specific phase.

        Args:
            phase: Phase name for parameter configuration

        Returns:
            LLM instance with callbacks or None if not initialized
        """
        if not self.llm:
            return None

        # Check if using mock LLM
        if self.settings.app.use_mock_llm:
            return self.llm.get_llm_with_callbacks(phase)

        # Get phase-specific parameters
        params = self.param_config.get_phase_params(phase)

        # Create new LLM instance with phase-specific parameters and callbacks
        provider = self.settings.llm.provider

        if provider == "openai":
            llm = ChatOpenAI(
                api_key=self.settings.llm.openai_api_key,
                model=self.settings.llm.openai_model,
                temperature=params.get("temperature", 0.3),
                max_tokens=params.get("max_tokens", 2000),
                callbacks=[self.token_callback] if self.token_callback else [],
            )
        elif provider == "anthropic":
            llm = ChatAnthropic(
                api_key=self.settings.llm.anthropic_api_key,
                model=self.settings.llm.anthropic_model,
                temperature=params.get("temperature", 0.3),
                max_tokens=params.get("max_tokens", 2000),
                callbacks=[self.token_callback] if self.token_callback else [],
            )
        elif provider == "ollama":
            llm = Ollama(
                base_url=self.settings.llm.ollama_base_url,
                model=self.settings.llm.ollama_model,
                temperature=params.get("temperature", 0.3),
            )
        else:
            return None

        return llm

    def get_token_stats(self) -> Dict[str, Any]:
        """
        Get token tracking statistics.

        Returns:
            Dictionary with token usage and cost statistics
        """
        # Check if using mock LLM
        if self.settings.app.use_mock_llm and self.llm:
            return self.llm.get_token_stats()

        if self.token_callback:
            return self.token_callback.get_stats()
        return {}

    def reset_token_stats(self) -> None:
        """Reset token tracking statistics."""
        if self.token_callback:
            self.token_callback.total_input_tokens = 0
            self.token_callback.total_output_tokens = 0
            self.token_callback.total_cost = 0.0
            self.token_callback.call_count = 0
            logger.info("Reset token tracking statistics")


# Global LLM provider instance
_llm_provider: Optional[LangChainLLMProvider] = None


@lru_cache(maxsize=1)
def get_llm_provider() -> LangChainLLMProvider:
    """
    Get or create the global LLM provider instance.

    Returns:
        LangChainLLMProvider instance
    """
    global _llm_provider
    if _llm_provider is None:
        _llm_provider = LangChainLLMProvider()
    return _llm_provider


def init_langchain() -> bool:
    """
    Initialize LangChain infrastructure.

    Returns:
        True if initialization successful, False otherwise
    """
    try:
        provider = get_llm_provider()
        if provider.initialize():
            logger.info("LangChain infrastructure initialized successfully")
            return True
        else:
            logger.error("Failed to initialize LangChain infrastructure")
            return False
    except Exception as e:
        logger.error(f"Error initializing LangChain: {e}", exc_info=True)
        return False
