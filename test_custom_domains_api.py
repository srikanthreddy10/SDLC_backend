"""Test custom domains API endpoint."""
import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

import httpx
from sqlalchemy import select
from core.database import AsyncSessionLocal
from core.models import User


async def test_api():
    """Test custom domains API endpoint."""
    # Get a user and their token
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).limit(1))
        user = result.scalar_one_or_none()
        
        if not user:
            print("❌ No users found")
            return
        
        print(f"✅ Found user: {user.email}")
        print(f"   ID: {user.id}")
        print(f"   Is active: {user.is_active}")
        print(f"   Is verified: {user.is_verified}")
    
    # Test without authentication
    print("\n--- Testing GET /api/users/custom-domains WITHOUT auth ---")
    async with httpx.AsyncClient() as client:
        response = await client.get("http://localhost:8000/api/users/custom-domains")
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text}")
    
    # Test with fake token
    print("\n--- Testing GET /api/users/custom-domains WITH fake token ---")
    async with httpx.AsyncClient() as client:
        response = await client.get(
            "http://localhost:8000/api/users/custom-domains",
            headers={"Authorization": "Bearer fake-token-12345"}
        )
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text}")
    
    # To test with real token, you need to login first
    print("\n--- Testing login to get real token ---")
    async with httpx.AsyncClient() as client:
        login_response = await client.post(
            "http://localhost:8000/api/auth/jwt/login",
            json={"username": user.email, "password": "password123"}
        )
        print(f"Login Status: {login_response.status_code}")
        if login_response.status_code == 200:
            token_data = login_response.json()
            print(f"Token received: {token_data.get('access_token', 'N/A')[:20]}...")
            
            # Test with real token
            print("\n--- Testing GET /api/users/custom-domains WITH real token ---")
            token = token_data.get('access_token')
            response = await client.get(
                "http://localhost:8000/api/users/custom-domains",
                headers={"Authorization": f"Bearer {token}"}
            )
            print(f"Status: {response.status_code}")
            print(f"Response: {response.json()}")
        else:
            print(f"Login failed: {login_response.text}")


if __name__ == "__main__":
    asyncio.run(test_api())
