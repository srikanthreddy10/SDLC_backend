"""Token counting and cost calculation utilities."""

import tiktoken
from typing import Optional

from core.config import get_settings

settings = get_settings()


class TokenCounter:
    """Token counter for LLM usage tracking."""

    # Token costs per 1K tokens (as of 2024)
    COSTS_PER_1K_TOKENS = {
        "gpt-4-turbo": {"input": 0.01, "output": 0.03},
        "gpt-4": {"input": 0.03, "output": 0.06},
        "gpt-3.5-turbo": {"input": 0.0005, "output": 0.0015},
        "claude-opus": {"input": 0.015, "output": 0.075},
        "claude-sonnet": {"input": 0.003, "output": 0.015},
        "claude-haiku": {"input": 0.00025, "output": 0.00125},
    }

    def __init__(self, model: str = "gpt-4-turbo") -> None:
        """Initialize token counter."""
        self.model = model
        self.encoding = self._get_encoding(model)

    def _get_encoding(self, model: str) -> tiktoken.Encoding:
        """Get tiktoken encoding for model."""
        try:
            return tiktoken.encoding_for_model(model)
        except KeyError:
            # Fallback to cl100k_base encoding
            return tiktoken.get_encoding("cl100k_base")

    def count_tokens(self, text: str) -> int:
        """Count tokens in text."""
        return len(self.encoding.encode(text))

    def count_messages_tokens(self, messages: list) -> int:
        """Count tokens in messages."""
        total_tokens = 0
        for message in messages:
            total_tokens += 4  # Message overhead
            for key, value in message.items():
                total_tokens += self.count_tokens(str(value))
        return total_tokens

    def calculate_cost(
        self,
        input_tokens: int,
        output_tokens: int,
    ) -> float:
        """Calculate cost for token usage."""
        costs = self.COSTS_PER_1K_TOKENS.get(
            self.model,
            {"input": 0.01, "output": 0.03},
        )

        input_cost = (input_tokens / 1000) * costs["input"]
        output_cost = (output_tokens / 1000) * costs["output"]

        return input_cost + output_cost

    def estimate_cost(self, prompt_tokens: int, max_output_tokens: int) -> float:
        """Estimate cost for prompt and max output tokens."""
        costs = self.COSTS_PER_1K_TOKENS.get(
            self.model,
            {"input": 0.01, "output": 0.03},
        )

        input_cost = (prompt_tokens / 1000) * costs["input"]
        output_cost = (max_output_tokens / 1000) * costs["output"]

        return input_cost + output_cost


class CostTracker:
    """Track LLM costs and usage."""

    def __init__(self) -> None:
        """Initialize cost tracker."""
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cost = 0.0
        self.requests_count = 0

    def add_usage(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int,
    ) -> None:
        """Add token usage."""
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.requests_count += 1

        counter = TokenCounter(model)
        cost = counter.calculate_cost(input_tokens, output_tokens)
        self.total_cost += cost

    def get_summary(self) -> dict:
        """Get usage summary."""
        return {
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_tokens": self.total_input_tokens + self.total_output_tokens,
            "total_cost": round(self.total_cost, 4),
            "requests_count": self.requests_count,
            "average_cost_per_request": (
                round(self.total_cost / self.requests_count, 4)
                if self.requests_count > 0
                else 0
            ),
        }
