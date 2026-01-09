"""FastAPI application entry point."""

print("[DEBUG] Starting main.py execution")

from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.security import HTTPBearer

# Load .env file FIRST before any other imports
# This ensures os.getenv() calls throughout the application see the values
env_file = Path(__file__).parent.parent.parent / ".env"
if env_file.exists():
    load_dotenv(env_file, override=True)

from api.routes.health_routes import router as health_router
from core.config import get_settings
from log_config import setup_logging

# Setup logging
setup_logging()

# Get settings
settings = get_settings()

# Validate required settings
settings.validate_required_settings()

# Create FastAPI app with security scheme
app = FastAPI(
    title="AI Feature Generator",
    description="AI-powered platform for generating user stories with feedback loop",
    version="1.0.0",
    debug=settings.app_debug,
)

# Add HTTPBearer security scheme for Swagger documentation
security = HTTPBearer()


# Custom OpenAPI schema to include security scheme
def custom_openapi():
    """Generate custom OpenAPI schema with security scheme."""
    if app.openapi_schema:
        return app.openapi_schema
    
    openapi_schema = get_openapi(
        title="AI Feature Generator",
        version="1.0.0",
        description="AI-powered platform for generating user stories with feedback loop",
        routes=app.routes,
    )
    
    # Add security scheme - use OAuth2PasswordBearer to match FastAPI-Users
    openapi_schema["components"]["securitySchemes"] = {
        "OAuth2PasswordBearer": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "Enter your JWT token (without 'Bearer' prefix)",
        }
    }
    
    # Security is already added by FastAPI-Users dependencies
    # No need to manually add security requirements
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi

# Add global exception handler for debugging
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    import traceback
    print(f"Global exception: {exc}")
    print(traceback.format_exc())
    from fastapi.responses import JSONResponse
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc), "traceback": traceback.format_exc()}
    )

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health_router)

# Import and include FastAPI-Users routes
from auth.fastapi_users_config import fastapi_users, auth_backend, get_user_manager
from auth.schemas import UserCreate, UserRead, UserUpdate
from auth.login_routes import router as login_router
from auth.register_with_token import get_register_router_with_token

# Use custom login router with simplified request format
app.include_router(
    login_router,
    prefix="/api/auth/jwt",
    tags=["auth"],
)

# Custom registration router that returns token (replaces default FastAPI-Users router)
app.include_router(
    get_register_router_with_token(),
    prefix="/api/auth",
    tags=["auth"],
)

app.include_router(
    fastapi_users.get_reset_password_router(),
    prefix="/api/auth",
    tags=["auth"],
)

app.include_router(
    fastapi_users.get_verify_router(UserRead),
    prefix="/api/auth",
    tags=["auth"],
)

app.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
    prefix="/api/users",
    tags=["users"],
)

# Import and include user story routes
from api.routes.user_story_routes import router as user_story_router
app.include_router(user_story_router)

# Import and include test routes (temporarily disabled)
# from api.routes.test_routes import router as test_router
# print("[DEBUG] Including test router")
# app.include_router(test_router)

# Import and include custom user routes
from api.routes.user_routes import router as user_routes_router
app.include_router(user_routes_router)

# Import and include LLM metrics routes
from api.routes.llm_metrics_routes import router as llm_metrics_router
app.include_router(llm_metrics_router)

# Import and include OAuth2 routes
from api.routes.oauth2_routes import router as oauth2_router
app.include_router(oauth2_router)

# Import and include Enterprise Dashboard routes
from api.routes.enterprise_routes import router as enterprise_router
app.include_router(enterprise_router)

# Import and include Multi-User Story routes
from api.routes.multi_user_story_routes import router as multi_user_story_router
app.include_router(multi_user_story_router)

# Import and include N8N Orchestration routes
from api.routes.orchestration_routes import router as orchestration_router
app.include_router(orchestration_router)

# Import and include Human Metrics routes
from api.routes.human_metrics_routes import router as human_metrics_router
app.include_router(human_metrics_router)


@app.on_event("startup")
async def startup_event() -> None:
    """Startup event handler."""
    from core.database import init_db
    from log_config import get_logger

    logger = get_logger(__name__)
    
    # Initialize database tables
    init_db()
    logger.info("Database initialized")
    logger.info("Application started")


@app.on_event("shutdown")
async def shutdown_event() -> None:
    """Shutdown event handler."""
    from log_config import get_logger

    logger = get_logger(__name__)
    logger.info("Application shutdown")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.app_debug,
    )
