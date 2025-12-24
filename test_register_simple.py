"""Simple test to verify registration works and password is hashed."""
import sys
sys.path.insert(0, '.')

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

# Test registration
print("Testing registration...")
response = client.post(
    "/api/auth/register",
    json={"email": "newuser@example.com", "password": "securepass123"},
)

print(f"Status: {response.status_code}")
if response.status_code == 201:
    data = response.json()
    print(f"✓ User created: {data['email']}")
    print(f"  ID: {data['id']}")
    
    # Check if password was hashed
    from core.database import SessionLocal
    from core.models import User
    db = SessionLocal()
    user = db.query(User).filter(User.email == "newuser@example.com").first()
    if user:
        print(f"  Hashed password: {user.hashed_password[:20]}...")
        if user.hashed_password != "securepass123":
            print("✓ Password is properly hashed!")
        else:
            print("✗ ERROR: Password is NOT hashed!")
    db.close()
else:
    print(f"✗ Registration failed: {response.text}")
