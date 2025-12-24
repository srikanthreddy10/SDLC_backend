"""Health check endpoints."""

from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from core.database import get_db
from log_config import get_logger

router = APIRouter(prefix="/health", tags=["health"])
logger = get_logger(__name__)


@router.get("")
async def health_check() -> Dict[str, str]:
    """Basic health check endpoint."""
    logger.info("Health check requested")
    return {"status": "healthy"}


@router.get("/db")
async def health_check_db(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Database connectivity check."""
    try:
        db.execute(text("SELECT 1"))
        logger.info("Database health check passed")
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        logger.error(f"Database health check failed: {str(e)}")
        return {"status": "unhealthy", "database": "disconnected", "error": str(e)}


@router.get("/redis")
async def health_check_redis() -> Dict[str, Any]:
    """Redis connectivity check."""
    try:
        import redis

        from core.config import get_settings

        settings = get_settings()
        r = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
            decode_responses=True,
        )
        r.ping()
        logger.info("Redis health check passed")
        return {"status": "healthy", "redis": "connected"}
    except Exception as e:
        logger.error(f"Redis health check failed: {str(e)}")
        return {"status": "unhealthy", "redis": "disconnected", "error": str(e)}


@router.get("/liveness")
async def liveness_probe() -> Dict[str, str]:
    """Kubernetes liveness probe endpoint."""
    logger.debug("Liveness probe requested")
    return {"status": "alive"}
