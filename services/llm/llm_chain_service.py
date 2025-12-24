"""LLM chain service for user story generation."""

import asyncio
import os
import time
from typing import Optional

# Updated import for newer LangChain versions
try:
    from langchain.chains import LLMChain
except ImportError:
    # Fallback for newer LangChain versions where LLMChain is in langchain_classic
    try:
        from langchain_classic.chains import LLMChain
    except ImportError:
        # Create a simple wrapper if LLMChain is not available
        from langchain_core.runnables import RunnableSequence
        
        class LLMChain:
            """Simple LLMChain wrapper for compatibility."""
            def __init__(self, llm, prompt):
                self.llm = llm
                self.prompt = prompt
                self._chain = prompt | llm
            
            def invoke(self, inputs):
                result = self._chain.invoke(inputs)
                if hasattr(result, 'content'):
                    return {"text": result.content}
                return {"text": str(result)}

from core.config import get_settings
from errors import GenerationError, LLMError, TimeoutError
from log_config import get_logger
from services.llm.circuit_breaker import CircuitBreaker, CircuitBreakerOpen
from services.llm.llm_metrics import LLMMetrics, LLMMetricsCollector
from services.llm.llm_provider import LLMProviderConfig, get_llm_provider
from services.llm.prompt_template import (
    create_user_story_prompt_template,
    format_prompt_with_context,
    get_default_prompt_version,
    get_prompt_template_text,
)
from services.llm.timeout_detector import TimeoutDetector
from services.llm.token_counter import TokenCounter

logger = get_logger(__name__)
settings = get_settings()

# Global metrics collector (singleton)
_metrics_collector = LLMMetricsCollector()


class LLMChainService:
    """Service for LLM chain operations."""

    # Mapping of providers to their model configuration
    _PROVIDER_MODEL_MAP = {
        "openai": lambda: settings.openai_model,
        "anthropic": lambda: settings.anthropic_model,
        "ollama": lambda: settings.ollama_model,
    }

    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        prompt_version: Optional[str] = None,
    ) -> None:
        """Initialize LLM chain service.

        Args:
            provider: LLM provider (openai, anthropic, ollama). Defaults to settings.
            model: Specific model to use. Overrides provider default.
            temperature: Sampling temperature (0-1). Defaults to settings.
            max_tokens: Maximum tokens to generate. Defaults to settings.
            prompt_version: Prompt template version (e.g., "v1.0", "v1.1"). 
                          If None, reads from PROMPT_VERSION env var at generation time.

        Raises:
            ValueError: If provider is not supported.
        """
        self.provider = provider or settings.llm_provider
        self.model = self._get_model(model)
        self.temperature = temperature or settings.llm_temperature
        self.max_tokens = max_tokens or settings.llm_max_tokens
        # Store prompt_version but allow None to enable dynamic loading from env
        self._prompt_version_override = prompt_version
        self.token_counter = TokenCounter(self.model)

        # Initialize adaptive timeout detection
        self.timeout_detector = TimeoutDetector(
            provider=self.provider,
            model=self.model,
            base_timeout=30.0,
            cpu_timeout=120.0,
            cloud_timeout=30.0,
        )

        # Initialize circuit breaker for resilience
        self.circuit_breaker = CircuitBreaker(
            failure_threshold=5,
            recovery_timeout=60,
            expected_exception=Exception,
            name=f"LLM-{self.provider}-{self.model}",
        )

    def _get_model(self, explicit_model: Optional[str]) -> str:
        """Get the model for the configured provider.

        Args:
            explicit_model: Explicitly provided model name. Takes precedence.

        Returns:
            Model name for the provider.

        Raises:
            ValueError: If provider is not supported.
        """
        # Explicit model takes precedence
        if explicit_model:
            return explicit_model

        # Get model from provider mapping
        if self.provider not in self._PROVIDER_MODEL_MAP:
            raise ValueError(
                f"Unsupported LLM provider: {self.provider}. "
                f"Supported providers: {', '.join(self._PROVIDER_MODEL_MAP.keys())}"
            )

        return self._PROVIDER_MODEL_MAP[self.provider]()

    def _get_prompt_version(self) -> str:
        """Get the prompt version to use for generation.
        
        Priority order:
        1. Explicit override (set in __init__)
        2. Environment variable (PROMPT_VERSION)
        3. Default fallback ("v1.0")
        
        Returns:
            Prompt version string (e.g., "v1.0", "v1.1")
        """
        return (
            self._prompt_version_override
            or os.getenv("PROMPT_VERSION")
            or get_default_prompt_version()
        )

    async def generate_user_story(
        self,
        requirement_text: str,
        domain: str,
        complexity: str,
        requirement_type: str,
        priority: str,
        retries: int = 2,
    ) -> dict:
        """Generate user story from requirement.

        Uses circuit breaker pattern for resilience and adaptive timeout detection
        for optimal performance across different hardware configurations.

        Args:
            requirement_text: The requirement text
            domain: Requirement domain
            complexity: Requirement complexity
            requirement_type: Requirement type
            priority: Requirement priority
            retries: Number of retries on failure

        Returns:
            Dictionary with generated user story and metadata

        Raises:
            CircuitBreakerOpen: If circuit breaker is open (service degraded)
            GenerationError: If generation fails after retries
        """
        # Check circuit breaker before attempting
        if self.circuit_breaker.get_state() == "open":
            raise CircuitBreakerOpen(
                f"LLM service degraded. Circuit breaker is open. "
                f"Retry after {self.circuit_breaker.recovery_timeout}s"
            )

        # Create metrics for this request
        metric = LLMMetrics(
            provider=self.provider,
            model=self.model,
            timeout_used=self.timeout_detector.get_timeout(),
        )

        attempt = 0
        last_error = None

        while attempt <= retries:
            try:
                logger.info(
                    f"Generating user story (attempt {attempt + 1}/{retries + 1})",
                    extra={
                        "context": {
                            "requirement_text": requirement_text[:100],
                            "domain": domain,
                            "complexity": complexity,
                            "circuit_state": self.circuit_breaker.get_state(),
                        }
                    },
                )

                # Create LLM instance
                llm = get_llm_provider(
                    provider=self.provider,
                    model=self.model,
                    temperature=self.temperature - (attempt * 0.1),
                    max_tokens=self.max_tokens + (attempt * 500),
                )

                # Get prompt version dynamically (allows env var changes without restart)
                # Priority: 1) explicit override, 2) current env var, 3) default
                current_prompt_version = self._get_prompt_version()
                
                # Create prompt template with dynamically determined version
                prompt_template = create_user_story_prompt_template(
                    version=current_prompt_version
                )

                # Create LLM chain
                chain = LLMChain(llm=llm, prompt=prompt_template)

                # Format prompt context
                prompt_context = format_prompt_with_context(
                    requirement_text=requirement_text,
                    domain=domain,
                    complexity=complexity,
                    requirement_type=requirement_type,
                    priority=priority,
                )

                # Get adaptive timeout
                timeout = self.timeout_detector.get_timeout()

                # Run chain with adaptive timeout
                try:
                    logger.debug(
                        f"Invoking LLM chain",
                        extra={
                            "context": {
                                "timeout": timeout,
                                "prompt_context_keys": list(prompt_context.keys()) if isinstance(prompt_context, dict) else "N/A",
                            }
                        },
                    )
                    
                    start_time = time.time()
                    result = await asyncio.wait_for(
                        asyncio.to_thread(chain.invoke, prompt_context),
                        timeout=timeout,
                    )
                    elapsed_time = time.time() - start_time

                    # Record response time for calibration
                    self.timeout_detector.record_response_time(elapsed_time)

                    # Extract text from result if it's a dict
                    if isinstance(result, dict):
                        result = result.get("text", str(result))

                    logger.debug(
                        f"LLM chain invocation successful",
                        extra={
                            "context": {
                                "result_type": type(result).__name__,
                                "result_length": len(str(result)),
                                "elapsed_time": f"{elapsed_time:.2f}s",
                            }
                        },
                    )

                except asyncio.TimeoutError:
                    raise TimeoutError(
                        f"LLM generation timed out after {timeout:.1f} seconds",
                        details={"attempt": attempt + 1, "timeout": timeout},
                    )
                except Exception as e:
                    logger.debug(
                        f"LLM chain invocation failed",
                        extra={
                            "context": {
                                "error_type": type(e).__name__,
                                "error_message": str(e),
                                "error_details": repr(e),
                            }
                        },
                    )
                    raise

                logger.info(
                    "User story generated successfully",
                    extra={
                        "context": {
                            "attempt": attempt + 1,
                            "model": self.model,
                            "provider": self.provider,
                            "elapsed_time": f"{elapsed_time:.2f}s",
                            "timeout_used": f"{timeout:.2f}s",
                        }
                    },
                )

                # Record success metric
                metric.end_time = time.time()
                metric.success = True
                metric.retries = attempt
                _metrics_collector.record_metric(metric)

                # Reset circuit breaker on success
                self.circuit_breaker._on_success()

                return {
                    "user_story": result.strip(),
                    "model": self.model,
                    "provider": self.provider,
                    "temperature": self.temperature - (attempt * 0.1),
                    "max_tokens": self.max_tokens + (attempt * 500),
                    "prompt_version": current_prompt_version,  # Use the dynamically determined version
                }

            except TimeoutError:
                raise
            except Exception as e:
                last_error = e
                attempt += 1

                # Record failure in circuit breaker
                self.circuit_breaker._on_failure()

                if attempt <= retries:
                    logger.warning(
                        f"Generation attempt {attempt} failed, retrying...",
                        extra={
                            "context": {
                                "error_type": type(e).__name__,
                                "error": str(e),
                                "error_details": repr(e),
                                "attempt": attempt,
                                "next_temperature": self.temperature - (attempt * 0.1),
                                "circuit_state": self.circuit_breaker.get_state(),
                            }
                        },
                    )
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                else:
                    logger.error(
                        f"Generation failed after {retries + 1} attempts",
                        extra={
                            "context": {
                                "error_type": type(e).__name__,
                                "error": str(e),
                                "error_details": repr(e),
                                "requirement_text": requirement_text[:100],
                            }
                        },
                    )

        # All retries exhausted - record failure metric
        metric.end_time = time.time()
        metric.success = False
        metric.error = str(last_error)
        metric.retries = retries
        _metrics_collector.record_metric(metric)

        raise GenerationError(
            message="Failed to generate user story after retries",
            details={
                "attempts": retries + 1,
                "last_error": str(last_error),
                "requirement_text": requirement_text[:100],
                "circuit_state": self.circuit_breaker.get_state(),
            },
        )

    def estimate_cost(self, requirement_text: str) -> dict:
        """Estimate cost for generation."""
        prompt_tokens = self.token_counter.count_tokens(requirement_text)
        estimated_cost = self.token_counter.estimate_cost(
            prompt_tokens,
            self.max_tokens,
        )

        return {
            "estimated_prompt_tokens": prompt_tokens,
            "estimated_max_output_tokens": self.max_tokens,
            "estimated_cost": round(estimated_cost, 4),
            "model": self.model,
            "provider": self.provider,
        }

    def get_metrics(self) -> dict:
        """Get LLM service metrics.

        Returns:
            Dictionary with service metrics including:
            - Circuit breaker state and metrics
            - Timeout detection metrics
            - Request metrics (success rate, avg response time, etc.)
        """
        return {
            "circuit_breaker": self.circuit_breaker.get_metrics(),
            "timeout_detector": self.timeout_detector.get_metrics(),
            "global_metrics": _metrics_collector.get_summary(),
            "provider_metrics": _metrics_collector.get_metrics_by_provider(
                self.provider
            ),
        }

    def get_circuit_breaker_status(self) -> dict:
        """Get circuit breaker status.

        Returns:
            Dictionary with circuit breaker state and metrics
        """
        return {
            "state": self.circuit_breaker.get_state(),
            "metrics": self.circuit_breaker.get_metrics(),
        }

    def reset_metrics(self) -> None:
        """Reset all metrics (for testing or maintenance)."""
        _metrics_collector.reset()
        logger.info("LLM metrics reset")


    async def generate_from_prompt(
        self,
        prompt: str,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        timeout: Optional[float] = 30.0,
    ) -> dict:
        """Generate text from a custom prompt.

        Args:
            prompt: Custom prompt text
            temperature: Sampling temperature (overrides default)
            max_tokens: Maximum tokens to generate (overrides default)
            timeout: Timeout in seconds (default: 30.0)

        Returns:
            Dictionary with generated text, token count, and cost

        Raises:
            TimeoutError: If generation times out
            GenerationError: If generation fails
        """
        try:
            logger.info(
                "Generating from custom prompt",
                extra={
                    "context": {
                        "prompt_length": len(prompt),
                        "temperature": temperature or self.temperature,
                        "max_tokens": max_tokens or self.max_tokens,
                    }
                },
            )

            # Create LLM instance
            llm = get_llm_provider(
                provider=self.provider,
                model=self.model,
                temperature=temperature or self.temperature,
                max_tokens=max_tokens or self.max_tokens,
            )

            # Run generation with timeout
            start_time = time.time()
            try:
                result = await asyncio.wait_for(
                    asyncio.to_thread(llm.invoke, prompt),
                    timeout=timeout,
                )
                elapsed_time = time.time() - start_time

                # Extract text from result
                if isinstance(result, dict):
                    text = result.get("text", str(result))
                else:
                    text = str(result)

                # Estimate token count and cost
                prompt_tokens = self.token_counter.count_tokens(prompt)
                output_tokens = self.token_counter.count_tokens(text)
                cost_usd = self.token_counter.estimate_cost(prompt_tokens, output_tokens)

                logger.info(
                    "Custom prompt generation successful",
                    extra={
                        "context": {
                            "elapsed_time": f"{elapsed_time:.2f}s",
                            "output_length": len(text),
                            "token_count": output_tokens,
                            "cost_usd": f"${cost_usd:.4f}",
                        }
                    },
                )

                return {
                    "text": text.strip(),
                    "token_count": output_tokens,
                    "cost_usd": cost_usd,
                    "elapsed_time_ms": int(elapsed_time * 1000),
                    "model": self.model,
                    "provider": self.provider,
                }

            except asyncio.TimeoutError:
                raise TimeoutError(
                    f"Custom prompt generation timed out after {timeout:.1f} seconds",
                    details={"timeout": timeout},
                )

        except TimeoutError:
            raise
        except Exception as e:
            logger.error(
                "Custom prompt generation failed",
                extra={
                    "context": {
                        "error_type": type(e).__name__,
                        "error": str(e),
                    }
                },
            )
            raise GenerationError(
                message="Failed to generate from custom prompt",
                details={"error": str(e)},
            )
