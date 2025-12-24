"""LLM metrics and monitoring endpoints."""

from fastapi import APIRouter, Depends

from api.dependencies import get_llm_service
from log_config import get_logger
from services.llm.llm_chain_service import LLMChainService

logger = get_logger(__name__)

router = APIRouter(prefix="/api/llm", tags=["llm-monitoring"])


@router.get(
    "/metrics",
    summary="Get LLM service metrics",
    description="Get comprehensive metrics about LLM service performance, circuit breaker status, and timeout detection",
)
async def get_llm_metrics(
    service: LLMChainService = Depends(get_llm_service),
) -> dict:
    """Get LLM service metrics.

    Returns:
        Dictionary containing:
        - circuit_breaker: Circuit breaker state and metrics
        - timeout_detector: Timeout detection metrics
        - global_metrics: Overall service metrics
        - provider_metrics: Provider-specific metrics

    Example response:
    ```json
    {
        "circuit_breaker": {
            "state": "closed",
            "failure_count": 0,
            "failure_threshold": 5,
            "recovery_timeout": 60
        },
        "timeout_detector": {
            "provider": "ollama",
            "model": "mistral",
            "detected_timeout": 120.0,
            "is_calibrated": true,
            "avg_response_time": "45.23s"
        },
        "global_metrics": {
            "total_requests": 42,
            "total_successes": 40,
            "total_failures": 2,
            "success_rate": "95.2%",
            "avg_response_time": "45.12s"
        }
    }
    ```
    """
    logger.info("LLM metrics requested")
    return service.get_metrics()


@router.get(
    "/circuit-breaker/status",
    summary="Get circuit breaker status",
    description="Get current circuit breaker state and metrics",
)
async def get_circuit_breaker_status(
    service: LLMChainService = Depends(get_llm_service),
) -> dict:
    """Get circuit breaker status.

    Returns:
        Dictionary containing:
        - state: Current circuit breaker state (closed, open, half_open)
        - metrics: Detailed circuit breaker metrics

    Example response:
    ```json
    {
        "state": "closed",
        "metrics": {
            "state": "closed",
            "failure_count": 0,
            "failure_threshold": 5,
            "recovery_timeout": 60,
            "last_failure_time": null,
            "time_since_state_change": 3600.5
        }
    }
    ```
    """
    logger.info("Circuit breaker status requested")
    return service.get_circuit_breaker_status()


@router.post(
    "/metrics/reset",
    summary="Reset metrics",
    description="Reset all LLM service metrics (admin only)",
)
async def reset_metrics(
    service: LLMChainService = Depends(get_llm_service),
) -> dict:
    """Reset all metrics.

    This endpoint resets all collected metrics. Useful for testing or
    starting fresh after maintenance.

    Returns:
        Confirmation message
    """
    logger.warning("LLM metrics reset requested")
    service.reset_metrics()
    return {"message": "LLM metrics reset successfully"}


@router.get(
    "/health/detailed",
    summary="Get detailed LLM health",
    description="Get detailed health information including circuit breaker and timeout detection",
)
async def get_detailed_health(
    service: LLMChainService = Depends(get_llm_service),
) -> dict:
    """Get detailed LLM health information.

    Returns:
        Dictionary containing:
        - status: Overall health status (healthy, degraded, unhealthy)
        - circuit_breaker_state: Current circuit breaker state
        - timeout_calibrated: Whether timeout has been calibrated
        - metrics: Service metrics

    Example response:
    ```json
    {
        "status": "healthy",
        "circuit_breaker_state": "closed",
        "timeout_calibrated": true,
        "metrics": {
            "success_rate": "95.2%",
            "avg_response_time": "45.12s",
            "total_requests": 42
        }
    }
    ```
    """
    metrics = service.get_metrics()
    circuit_state = metrics["circuit_breaker"]["state"]

    # Determine overall health
    if circuit_state == "open":
        status = "unhealthy"
    elif circuit_state == "half_open":
        status = "degraded"
    else:
        status = "healthy"

    return {
        "status": status,
        "circuit_breaker_state": circuit_state,
        "timeout_calibrated": metrics["timeout_detector"]["is_calibrated"],
        "metrics": metrics["global_metrics"],
    }
