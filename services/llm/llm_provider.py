"""LLM provider configuration and management."""

from typing import Any, Iterator, List, Mapping, Optional

from langchain_anthropic import ChatAnthropic
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.llms import LLM
from langchain_core.outputs import GenerationChunk
from langchain_openai import ChatOpenAI
from services.llm.groq_provider import create_groq_llm

from core.config import get_settings
from log_config import get_logger

logger = get_logger(__name__)


class OllamaLLM(LLM):
    """LangChain-compatible LLM using official ollama-python library."""

    client: Any = None
    model_name: str = "mistral"
    temperature: float = 0.7
    num_ctx: int = 2000
    base_url: str = ""
    api_key: Optional[str] = None

    def __init__(
        self,
        base_url: str,
        model_name: str,
        temperature: float = 0.7,
        num_ctx: int = 2000,
        api_key: Optional[str] = None,
        **kwargs: Any,
    ) -> None:
        """Initialize Ollama LLM.

        Args:
            model_name: Model name to use.
            temperature: Sampling temperature.
            num_ctx: Context window size.
            base_url: Ollama server URL.
            api_key: API key for Ollama Cloud (optional).
        """
        super().__init__(**kwargs)
        self.model_name = model_name
        self.temperature = temperature
        self.num_ctx = num_ctx
        self.base_url = base_url
        self.api_key = api_key

        # Import ollama only when needed
        try:
            import ollama
        except ImportError:
            raise ImportError("ollama package is required for Ollama provider. Install with: pip install ollama")

        # Create ollama client
        if api_key:
            # Use environment variable method (confirmed working)
            import os
            os.environ['OLLAMA_API_KEY'] = api_key
            self.client = ollama.Client(host=base_url)
            
            # Log available models for debugging
            try:
                models_response = self.client.list()
                available_models = [m.model for m in models_response.models[:3]]
                logger.info(f"Available Ollama Cloud models: {available_models}")
                
                # If the requested model isn't available, suggest alternatives
                if model_name not in available_models:
                    logger.warning(
                        f"Model '{model_name}' not found in Ollama Cloud. "
                        f"Available models: {available_models[:5]}"
                    )
            except Exception as e:
                logger.warning(f"Could not list Ollama Cloud models: {e}")
        else:
            self.client = ollama.Client(host=base_url)

    @property
    def _llm_type(self) -> str:
        """Return LLM type identifier."""
        return "ollama"

    @property
    def _identifying_params(self) -> Mapping[str, Any]:
        """Return identifying parameters."""
        return {
            "model_name": self.model_name,
            "temperature": self.temperature,
            "num_ctx": self.num_ctx,
            "base_url": self.base_url,
        }

    def _call(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> str:
        """Call the Ollama model.

        Args:
            prompt: The input prompt.
            stop: Stop sequences (not used by Ollama).
            run_manager: Callback manager.

        Returns:
            Generated text response.
        """
        options = {
            "temperature": self.temperature,
            "num_ctx": self.num_ctx,
        }
        if stop:
            options["stop"] = stop

        response = self.client.generate(
            model=self.model_name,
            prompt=prompt,
            options=options,
        )
        return response["response"]

    def _stream(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> Iterator[GenerationChunk]:
        """Stream responses from the model.

        Args:
            prompt: The input prompt.
            stop: Stop sequences.
            run_manager: Callback manager.

        Yields:
            Generation chunks as they arrive.
        """
        options = {
            "temperature": self.temperature,
            "num_ctx": self.num_ctx,
        }
        if stop:
            options["stop"] = stop

        for chunk in self.client.generate(
            model=self.model_name,
            prompt=prompt,
            stream=True,
            options=options,
        ):
            yield GenerationChunk(text=chunk["response"])

    def chat(self, messages: List[dict]) -> str:
        """Chat completion with message history.

        Args:
            messages: List of message dicts with 'role' and 'content'.

        Returns:
            Assistant's response text.
        """
        response = self.client.chat(
            model=self.model_name,
            messages=messages,
            options={
                "temperature": self.temperature,
                "num_ctx": self.num_ctx,
            },
        )
        return response["message"]["content"]

    def list_models(self) -> List[str]:
        """List available models.

        Returns:
            List of model names.
        """
        response = self.client.list()
        return [model["name"] for model in response["models"]]

    def pull_model(self, model_name: str) -> None:
        """Pull a model from the registry.

        Args:
            model_name: Name of the model to pull.
        """
        self.client.pull(model_name)

    def embeddings(self, text: str) -> List[float]:
        """Generate embeddings for text.

        Args:
            text: Input text.

        Returns:
            Embedding vector.
        """
        response = self.client.embeddings(model=self.model_name, prompt=text)
        return response["embedding"]


class LLMProviderConfig:
    """LLM provider configuration."""

    # Mapping of providers to their default model configuration
    _PROVIDER_MODEL_MAP = {
        "openai": lambda: get_settings().openai_model,
        "anthropic": lambda: get_settings().anthropic_model,
        "ollama": lambda: get_settings().ollama_model,
    }

    def __init__(
        self,
        provider: str = "openai",
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        top_p: float = 1.0,
        base_url: Optional[str] = None,
    ) -> None:
        """Initialize LLM provider configuration.

        Args:
            provider: LLM provider (openai, anthropic, ollama).
            model: Specific model to use. Overrides provider default.
            temperature: Sampling temperature (0-1).
            max_tokens: Maximum tokens to generate.
            top_p: Top-p sampling parameter.
            base_url: Custom base URL for the provider.

        Raises:
            ValueError: If provider is not supported.
        """
        self.provider = provider
        self.model = model or self._get_default_model(provider)
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.top_p = top_p
        self.base_url = base_url or self._get_base_url(provider)

    def _get_default_model(self, provider: str) -> str:
        """Get default model for provider.

        Args:
            provider: LLM provider name.

        Returns:
            Default model name for the provider.

        Raises:
            ValueError: If provider is not supported.
        """
        if provider not in self._PROVIDER_MODEL_MAP:
            raise ValueError(
                f"Unknown LLM provider: {provider}. "
                f"Supported providers: {', '.join(self._PROVIDER_MODEL_MAP.keys())}"
            )
        return self._PROVIDER_MODEL_MAP[provider]()

    def _get_base_url(self, provider: str) -> Optional[str]:
        """Get base URL for provider."""
        if provider == "ollama":
            settings = get_settings()
            return settings.ollama_host
        return None

    def to_dict(self) -> dict:
        """Convert configuration to dictionary."""
        return {
            "provider": self.provider,
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "top_p": self.top_p,
        }


class LLMProvider:
    """LLM provider factory."""

    @staticmethod
    def create_llm(config: LLMProviderConfig):
        """Create LLM instance based on configuration."""
        if config.provider == "openai":
            return LLMProvider._create_openai_llm(config)
        elif config.provider == "anthropic":
            return LLMProvider._create_anthropic_llm(config)
        elif config.provider == "ollama":
            return LLMProvider._create_ollama_llm(config)
        elif config.provider == "groq":
            return LLMProvider._create_groq_llm(config)
        else:
            raise ValueError(f"Unknown LLM provider: {config.provider}")

    @staticmethod
    def _create_openai_llm(config: LLMProviderConfig):
        """Create OpenAI LLM instance."""
        settings = get_settings()
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY not configured")

        logger.info(f"Creating OpenAI LLM with model: {config.model}")

        # top_p is passed via model_kwargs to avoid LangChain warning
        # ChatOpenAI doesn't have top_p as a direct parameter
        model_kwargs = {}
        if config.top_p != 1.0:  # Only include if not default
            model_kwargs["top_p"] = config.top_p

        return ChatOpenAI(
            model_name=config.model,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            api_key=settings.openai_api_key,
            model_kwargs=model_kwargs,
        )

    @staticmethod
    def _create_anthropic_llm(config: LLMProviderConfig):
        """Create Anthropic LLM instance."""
        settings = get_settings()
        if not settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY not configured")

        logger.info(f"Creating Anthropic LLM with model: {config.model}")

        # Anthropic supports top_p as a direct parameter
        return ChatAnthropic(
            model=config.model,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            top_p=config.top_p,
            api_key=settings.anthropic_api_key,
        )

    @staticmethod
    def _create_ollama_llm(config: LLMProviderConfig) -> OllamaLLM:
        """Create Ollama LLM instance using official ollama-python library.

        Supports both local Ollama and Ollama Cloud.
        
        Local Ollama:
        - Runs on your machine at http://localhost:11434
        - No API key required
        - Perfect for development and testing
        
        Ollama Cloud:
        - Hosted service with API key authentication
        - Requires OLLAMA_API_KEY configuration
        - Set OLLAMA_CLOUD_ENABLED=true to use
        """
        if not config.base_url:
            raise ValueError("OLLAMA_HOST not configured")

        # Normalize base_url
        base_url = config.base_url.rstrip("/")
        if base_url.endswith("/api"):
            base_url = base_url[:-4]

        settings = get_settings()
        is_cloud = "ollama.com" in base_url or settings.ollama_cloud_enabled
        api_key = None

        if is_cloud:
            if not settings.ollama_api_key:
                raise ValueError("OLLAMA_API_KEY not configured for Ollama Cloud")
            api_key = settings.ollama_api_key
            logger.info(f"Creating Ollama Cloud LLM with model: {config.model} at {base_url}")
            logger.debug(f"Using API key: {api_key[:8]}..." if api_key else "No API key")
        else:
            logger.info(f"Creating local Ollama LLM with model: {config.model} at {base_url}")

        return OllamaLLM(
            model_name=config.model,
            temperature=config.temperature,
            num_ctx=config.max_tokens,
            base_url=base_url,
            api_key=api_key,
        )

    @staticmethod
    def _create_groq_llm(config: LLMProviderConfig):
        """Create Groq LLM instance - FREE tier with 100 requests/day."""
        settings = get_settings()
        if not settings.groq_api_key:
            raise ValueError("GROQ_API_KEY not configured")

        logger.info(f"Creating Groq LLM with model: {config.model}")

        return create_groq_llm(
            api_key=settings.groq_api_key,
            model_name=config.model,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )


def get_llm_provider(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
):
    """Get LLM provider instance."""
    settings = get_settings()
    config = LLMProviderConfig(
        provider=provider or settings.llm_provider,
        model=model,
        temperature=temperature or settings.llm_temperature,
        max_tokens=max_tokens or settings.llm_max_tokens,
    )
    return LLMProvider.create_llm(config)
