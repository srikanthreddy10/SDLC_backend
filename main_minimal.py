"""Minimal FastAPI application for login testing."""

print("[DEBUG] Starting minimal main.py execution")

from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Load .env file FIRST
env_file = Path(__file__).parent.parent.parent / ".env"
if env_file.exists():
    load_dotenv(env_file, override=True)

from core.config import get_settings

# Get settings
settings = get_settings()

# Create FastAPI app
app = FastAPI(
    title="AI Feature Generator - Minimal",
    description="Minimal version for login testing",
    version="1.0.0",
    debug=True,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health check route
@app.get("/health")
async def health_check():
    return {"status": "ok", "message": "Minimal backend is running"}

# Import and include FastAPI-Users routes
from auth.fastapi_users_config import fastapi_users, auth_backend
from auth.schemas import UserCreate, UserRead, UserUpdate
from auth.login_routes import router as login_router

# Use custom login router
app.include_router(
    login_router,
    prefix="/api/auth/jwt",
    tags=["auth"],
)

# Registration router
app.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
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

@app.on_event("startup")
async def startup_event() -> None:
    """Startup event handler."""
    from core.database import init_db
    
    # Initialize database tables
    init_db()
    print("Database initialized")
    print("Minimal application started")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main_minimal:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )

# Add missing API endpoints that the frontend expects
@app.get("/api/enterprise/metrics")
async def get_enterprise_metrics():
    return {
        "totalProjects": 12,
        "activeUsers": 45,
        "completedStories": 234,
        "avgVelocity": 8.5,
        "currentSprint": {
            "sprintName": "Sprint 24.1",
            "velocity": 42
        }
    }

@app.get("/api/enterprise/ai-impact")
async def get_ai_impact():
    return {
        "timeReduction": 35,
        "qualityImprovement": 28,
        "costSavings": 150000
    }

@app.get("/api/user-stories/stats")
async def get_user_story_stats():
    return {
        "totalStories": 156,
        "completedStories": 89,
        "inProgressStories": 34,
        "pendingStories": 33
    }