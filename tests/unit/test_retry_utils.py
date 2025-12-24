"""
Tests for retry utility module

Tests exponential backoff retry logic for:
- LLM API calls
- GitHub API calls
- Email delivery
- Webhook retries
"""

import pytest
import asyncio
import time
from unittest.mock import Mock, patch, call, AsyncMock
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from retry_utils import (
    RetryConfig,
    execute_with_retry_sync,
    execute_with_retry_async,
    retry_sync,
    retry_async,
    RETRY_CONFIG_LLM,
    RETRY_CONFIG_GITHUB,
    RETRY_CONFIG_EMAIL,
    RETRY_CONFIG_WEBHOOK,
)


class TestRetryConfig:
    """Tests for RetryConfig"""

    def test_retry_config_initialization_defaults(self):
        """Test RetryConfig initialization with defaults"""
        config = RetryConfig()
        assert config.max_retries == 3
        assert config.initial_delay == 2.0
        assert config.max_delay == 8.0
        assert config.backoff_multiplier == 2.0
        assert config.jitter is True

    def test_retry_config_initialization_custom(self):
        """Test RetryConfig initialization with custom values"""
        config = RetryConfig(
            max_retries=5,
            initial_delay=1.0,
            max_delay=30.0,
            backoff_multiplier=3.0,
            jitter=False,
        )
        assert config.max_retries == 5
        assert config.initial_delay == 1.0
        assert config.max_delay == 30.0
        assert config.backoff_multiplier == 3.0
        assert config.jitter is False


    def test_calculate_delay_exponential_backoff(self):
        """Test exponential backoff delay calculation"""
        config = RetryConfig(
            initial_delay=2.0,
            max_delay=8.0,
            backoff_multiplier=2.0,
            jitter=False,
        )

        # Attempt 0: 2 * 2^0 = 2
        assert config.calculate_delay(0) == 2.0

        # Attempt 1: 2 * 2^1 = 4
        assert config.calculate_delay(1) == 4.0

        # Attempt 2: 2 * 2^2 = 8
        assert config.calculate_delay(2) == 8.0

        # Attempt 3: 2 * 2^3 = 16, capped at 8
        assert config.calculate_delay(3) == 8.0

    def test_predefined_retry_configs(self):
        """Test predefined retry configurations"""
        # LLM config
        assert RETRY_CONFIG_LLM.max_retries == 3
        assert RETRY_CONFIG_LLM.initial_delay == 2.0
        assert RETRY_CONFIG_LLM.max_delay == 8.0

        # GitHub config
        assert RETRY_CONFIG_GITHUB.max_retries == 3
        assert RETRY_CONFIG_GITHUB.initial_delay == 2.0
        assert RETRY_CONFIG_GITHUB.max_delay == 8.0

        # Email config
        assert RETRY_CONFIG_EMAIL.max_retries == 3
        assert RETRY_CONFIG_EMAIL.initial_delay == 2.0
        assert RETRY_CONFIG_EMAIL.max_delay == 8.0

        # Webhook config (more retries, longer max delay)
        assert RETRY_CONFIG_WEBHOOK.max_retries == 5
        assert RETRY_CONFIG_WEBHOOK.initial_delay == 2.0
        assert RETRY_CONFIG_WEBHOOK.max_delay == 60.0


class TestRetrySyncDecorator:
    """Tests for retry_sync decorator"""

    def test_retry_sync_success_first_attempt(self):
        """Test successful execution on first attempt"""
        mock_func = Mock(return_value="success")
        config = RetryConfig(max_retries=3)

        @retry_sync(config, "test_operation")
        def test_func():
            return mock_func()

        result = test_func()
        assert result == "success"
        assert mock_func.call_count == 1

    def test_retry_sync_success_after_retries(self):
        """Test successful execution after retries"""
        mock_func = Mock(side_effect=[ValueError("fail"), ValueError("fail"), "success"])
        config = RetryConfig(max_retries=3, initial_delay=0.01, max_delay=0.05)

        @retry_sync(config, "test_operation", retryable_exceptions=(ValueError,))
        def test_func():
            return mock_func()

        result = test_func()
        assert result == "success"
        assert mock_func.call_count == 3

    def test_retry_sync_failure_all_retries(self):
        """Test failure after all retries exhausted"""
        mock_func = Mock(side_effect=ValueError("persistent error"))
        config = RetryConfig(max_retries=2, initial_delay=0.01, max_delay=0.05)

        @retry_sync(config, "test_operation", retryable_exceptions=(ValueError,))
        def test_func():
            return mock_func()

        with pytest.raises(ValueError, match="persistent error"):
            test_func()

        assert mock_func.call_count == 3  # 1 initial + 2 retries


    def test_retry_sync_non_retryable_exception(self):
        """Test that non-retryable exceptions are not retried"""
        mock_func = Mock(side_effect=RuntimeError("non-retryable"))
        config = RetryConfig(max_retries=3)

        @retry_sync(config, "test_operation", retryable_exceptions=(ValueError,))
        def test_func():
            return mock_func()

        with pytest.raises(RuntimeError, match="non-retryable"):
            test_func()

        assert mock_func.call_count == 1  # No retries


class TestExecuteWithRetrySyncFunction:
    """Tests for execute_with_retry_sync function"""

    def test_execute_with_retry_sync_success(self):
        """Test successful sync execution"""
        mock_func = Mock(return_value="success")
        config = RetryConfig(max_retries=3)

        result = execute_with_retry_sync(
            mock_func,
            config,
            "test_op",
            (Exception,),
            "value1",
            kwarg1="value2",
        )

        assert result == "success"
        mock_func.assert_called_once_with("value1", kwarg1="value2")

    def test_execute_with_retry_sync_with_retries(self):
        """Test sync execution with retries"""
        mock_func = Mock(side_effect=[ValueError("fail"), "success"])
        config = RetryConfig(max_retries=2, initial_delay=0.01, max_delay=0.05)

        result = execute_with_retry_sync(
            func=mock_func,
            config=config,
            operation_name="test_op",
            retryable_exceptions=(ValueError,),
        )

        assert result == "success"
        assert mock_func.call_count == 2

    def test_execute_with_retry_sync_failure(self):
        """Test sync execution failure"""
        mock_func = Mock(side_effect=ValueError("persistent error"))
        config = RetryConfig(max_retries=1, initial_delay=0.01, max_delay=0.05)

        with pytest.raises(ValueError, match="persistent error"):
            execute_with_retry_sync(
                func=mock_func,
                config=config,
                operation_name="test_op",
                retryable_exceptions=(ValueError,),
            )

        assert mock_func.call_count == 2  # 1 initial + 1 retry



class TestRetryAsyncDecorator:
    """Tests for retry_async decorator"""

    @pytest.mark.asyncio
    async def test_retry_async_success_first_attempt(self):
        """Test successful async execution on first attempt"""
        mock_func = AsyncMock(return_value="success")
        config = RetryConfig(max_retries=3)

        @retry_async(config, "test_operation")
        async def test_func():
            return await mock_func()

        result = await test_func()
        assert result == "success"
        assert mock_func.call_count == 1

    @pytest.mark.asyncio
    async def test_retry_async_success_after_retries(self):
        """Test successful async execution after retries"""
        mock_func = AsyncMock(
            side_effect=[ValueError("fail"), ValueError("fail"), "success"]
        )
        config = RetryConfig(max_retries=3, initial_delay=0.01, max_delay=0.05)

        @retry_async(config, "test_operation", retryable_exceptions=(ValueError,))
        async def test_func():
            return await mock_func()

        result = await test_func()
        assert result == "success"
        assert mock_func.call_count == 3

    @pytest.mark.asyncio
    async def test_retry_async_failure_all_retries(self):
        """Test async failure after all retries exhausted"""
        mock_func = AsyncMock(side_effect=ValueError("persistent error"))
        config = RetryConfig(max_retries=2, initial_delay=0.01, max_delay=0.05)

        @retry_async(config, "test_operation", retryable_exceptions=(ValueError,))
        async def test_func():
            return await mock_func()

        with pytest.raises(ValueError, match="persistent error"):
            await test_func()

        assert mock_func.call_count == 3  # 1 initial + 2 retries


class TestExecuteWithRetryAsyncFunction:
    """Tests for execute_with_retry_async function"""

    @pytest.mark.asyncio
    async def test_execute_with_retry_async_success(self):
        """Test successful async execution"""
        mock_func = AsyncMock(return_value="success")
        config = RetryConfig(max_retries=3)

        result = await execute_with_retry_async(
            mock_func,
            config,
            "test_op",
            (Exception,),
            "value1",
            kwarg1="value2",
        )

        assert result == "success"
        mock_func.assert_called_once_with("value1", kwarg1="value2")

    @pytest.mark.asyncio
    async def test_execute_with_retry_async_with_retries(self):
        """Test async execution with retries"""
        mock_func = AsyncMock(side_effect=[ValueError("fail"), "success"])
        config = RetryConfig(max_retries=2, initial_delay=0.01, max_delay=0.05)

        result = await execute_with_retry_async(
            func=mock_func,
            config=config,
            operation_name="test_op",
            retryable_exceptions=(ValueError,),
        )

        assert result == "success"
        assert mock_func.call_count == 2

    @pytest.mark.asyncio
    async def test_execute_with_retry_async_failure(self):
        """Test async execution failure"""
        mock_func = AsyncMock(side_effect=ValueError("persistent error"))
        config = RetryConfig(max_retries=1, initial_delay=0.01, max_delay=0.05)

        with pytest.raises(ValueError, match="persistent error"):
            await execute_with_retry_async(
                func=mock_func,
                config=config,
                operation_name="test_op",
                retryable_exceptions=(ValueError,),
            )

        assert mock_func.call_count == 2  # 1 initial + 1 retry


class TestRetryIntegration:
    """Integration tests for retry logic"""

    def test_llm_retry_config_for_api_calls(self):
        """Test LLM retry config is suitable for API calls"""
        config = RETRY_CONFIG_LLM
        assert config.max_retries == 3
        assert config.initial_delay == 2.0
        assert config.max_delay == 8.0

        # Verify delays increase exponentially (with jitter tolerance)
        delays = [config.calculate_delay(i) for i in range(config.max_retries)]
        # With jitter, delays should be within reasonable bounds
        assert all(d >= config.initial_delay for d in delays)  # All >= initial
        assert all(d <= config.max_delay for d in delays)  # All <= max

    def test_webhook_retry_config_for_resilience(self):
        """Test webhook retry config is suitable for webhooks"""
        config = RETRY_CONFIG_WEBHOOK
        assert config.max_retries == 5
        assert config.initial_delay == 2.0
        assert config.max_delay == 60.0

        # Verify more retries and longer max delay for webhooks
        delays = [config.calculate_delay(i) for i in range(config.max_retries)]
        assert len(delays) == 5
        assert delays[-1] <= 60.0

    def test_multiple_exception_types(self):
        """Test retry with multiple exception types"""
        mock_func = Mock(
            side_effect=[
                ValueError("error1"),
                RuntimeError("error2"),
                "success",
            ]
        )
        config = RetryConfig(max_retries=3, initial_delay=0.01, max_delay=0.05)

        result = execute_with_retry_sync(
            func=mock_func,
            config=config,
            operation_name="multi_exception_test",
            retryable_exceptions=(ValueError, RuntimeError),
        )

        assert result == "success"
        assert mock_func.call_count == 3
