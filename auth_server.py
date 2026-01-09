"""Simple authentication test server."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

app = FastAPI(title="Simple Auth Test")

# Add CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for testing
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

class LoginRequest(BaseModel):
    email: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

# Simple in-memory user store for testing
test_users = {
    "test@example.com": "testpassword123",
    "admin@example.com": "admin123"
}

@app.get("/health")
async def health():
    return {"status": "ok", "message": "Simple auth test server running"}

@app.post("/api/auth/jwt/login", response_model=LoginResponse)
async def login(request: LoginRequest):
    """Simple login endpoint for testing."""
    if request.email not in test_users:
        raise HTTPException(status_code=400, detail="LOGIN_BAD_CREDENTIALS")
    
    if test_users[request.email] != request.password:
        raise HTTPException(status_code=400, detail="LOGIN_BAD_CREDENTIALS")
    
    # Return a fake JWT token for testing
    return LoginResponse(
        access_token="fake-jwt-token-for-testing",
        token_type="bearer"
    )

@app.post("/api/auth/register")
async def register(request: LoginRequest):
    """Simple registration endpoint for testing."""
    if request.email in test_users:
        raise HTTPException(status_code=400, detail="User already exists")
    
    test_users[request.email] = request.password
    
    return {
        "id": "fake-uuid",
        "email": request.email,
        "is_active": True,
        "is_verified": False,
        "is_superuser": False,
        "access_token": "fake-jwt-token-for-testing",
        "token_type": "bearer"
    }

@app.get("/api/users/me")
async def get_current_user():
    """Get current user endpoint for testing."""
    return {
        "user_id": "fake-uuid",
        "email": "test@example.com",
        "roles": ["user"],
        "created_at": "2024-01-01T00:00:00Z"
    }

if __name__ == "__main__":
    print("Starting simple auth test server...")
    print("Test users:")
    for email, password in test_users.items():
        print(f"  {email} : {password}")
    
    uvicorn.run(app, host="0.0.0.0", port=8000)