"""Groq LLM provider for fast, free inference."""

from typing import Any, Optional, List
from langchain_core.language_models.llms import LLM
from langchain_core.callbacks import CallbackManagerForLLMRun
from groq import Groq
from log_config import get_logger

logger = get_logger(__name__)


class GroqLLM(LLM):
    """Groq LLM provider - FREE tier with 100 requests/day."""
    
    client: Any = None
    model_name: str = "llama3-8b-8192"
    temperature: float = 0.7
    max_tokens: int = 1000
    api_key: str = ""
    
    def __init__(
        self, 
        api_key: str, 
        model_name: str = "llama3-8b-8192",
        temperature: float = 0.7,
        max_tokens: int = 1000,
        **kwargs
    ):
        """Initialize Groq LLM.
        
        Args:
            api_key: Groq API key (free from console.groq.com)
            model_name: Model to use (llama3-8b-8192, mixtral-8x7b-32768, etc.)
            temperature: Sampling temperature (0.0 to 1.0)
            max_tokens: Maximum tokens to generate
        """
        super().__init__(**kwargs)
        self.api_key = api_key
        self.model_name = model_name
        self.temperature = temperature
        self.max_tokens = max_tokens
        
        # Initialize Groq client
        try:
            self.client = Groq(api_key=api_key)
            logger.info(f"Groq LLM initialized with model: {model_name}")
        except Exception as e:
            logger.error(f"Failed to initialize Groq client: {e}")
            raise
    
    def _call(
        self,
        prompt: str,
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> str:
        """Call Groq API to generate text.
        
        Args:
            prompt: Input prompt
            stop: Stop sequences (not used by Groq)
            run_manager: Callback manager
            **kwargs: Additional arguments
            
        Returns:
            Generated text response
        """
        try:
            # Create chat completion
            response = self.client.chat.completions.create(
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                model=self.model_name,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                top_p=1,
                stream=False,
            )
            
            # Extract response text
            result = response.choices[0].message.content
            
            logger.debug(f"Groq API call successful, response length: {len(result)}")
            return result
            
        except Exception as e:
            logger.error(f"Groq API call failed: {e}")
            raise Exception(f"Groq API error: {str(e)}")
    
    @property
    def _llm_type(self) -> str:
        """Return LLM type identifier."""
        return "groq"
    
    @property
    def _identifying_params(self) -> dict:
        """Return identifying parameters."""
        return {
            "model_name": self.model_name,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }


def create_groq_llm(
    api_key: str,
    model_name: str = "llama3-8b-8192",
    temperature: float = 0.7,
    max_tokens: int = 1000,
) -> GroqLLM:
    """Create and return a Groq LLM instance.
    
    Args:
        api_key: Groq API key
        model_name: Model to use
        temperature: Sampling temperature
        max_tokens: Maximum tokens
        
    Returns:
        Configured GroqLLM instance
    """
    return GroqLLM(
        api_key=api_key,
        model_name=model_name,
        temperature=temperature,
        max_tokens=max_tokens,
    )