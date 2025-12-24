"""Error handling middleware for FastAPI."""

from typing import Callable

from fastapi import Request, status
from fastapi.responses import JSONResponse

from errors.error_handler import AppError, ErrorCode, ErrorResponse
from log_config import get_logger

logger = get_logger(__name__)


async def error_handling_middleware(
    request: Request,
    call_next: Callable,
) -> JSONResponse:
    """Error handling middleware."""
    try:
        response = await call_next(request)
        return response
    except AppError as e:
        # Log the error with context
        logger.error(
            f"Application error: {e.message}",
            extra={
                "context": {
                    "error_id": e.error_id,
                    "error_code": e.error_code,
                    "status_code": e.status_code,
                    "path": request.url.path,
                    "method": request.method,
                }
            },
        )

        # Return error response
        return JSONResponse(
            status_code=e.status_code,
            content=e.to_response().model_dump(),
        )
    except Exception as e:
        # Log unexpected error
        error_id = str(__import__("uuid").uuid4())
        logger.error(
            f"Unexpected error: {str(e)}",
            extra={
                "context": {
                    "error_id": error_id,
                    "error_code": ErrorCode.INTERNAL_SERVER_ERROR.value,
                    "path": request.url.path,
                    "method": request.method,
                    "exception": str(e),
                }
            },
        )

        # Return generic error response
        error_response = ErrorResponse(
            error_id=error_id,
            error_code=ErrorCode.INTERNAL_SERVER_ERROR.value,
            message="An unexpected error occurred",
            timestamp=__import__("datetime").datetime.utcnow().isoformat(),
        )

        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_response.model_dump(),
        )
