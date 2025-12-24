"""Test custom domains endpoint."""
import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from sqlalchemy import select
from core.database import get_async_session_context
from core.models import User


async def test_custom_domains():
    """Test custom domains functionality."""
    async with get_async_session_context() as session:
        # Get first user
        result = await session.execute(select(User).limit(1))
        user = result.scalar_one_or_none()
        
        if not user:
            print("❌ No users found in database")
            return
        
        print(f"✅ Found user: {user.email}")
        print(f"   ID: {user.id}")
        print(f"   Custom domains: {user.custom_domains}")
        print(f"   Is active: {user.is_active}")
        print(f"   Is verified: {user.is_verified}")
        
        # Check if custom_domains column exists and is accessible
        if hasattr(user, 'custom_domains'):
            print("✅ custom_domains column exists")
            
            # Test adding a domain
            if user.custom_domains is None:
                user.custom_domains = []
            
            test_domain = "test-domain"
            if test_domain not in user.custom_domains:
                user.custom_domains.append(test_domain)
                session.add(user)
                await session.commit()
                await session.refresh(user)
                print(f"✅ Added test domain: {user.custom_domains}")
            else:
                print(f"✅ Test domain already exists: {user.custom_domains}")
        else:
            print("❌ custom_domains column does not exist")


if __name__ == "__main__":
    asyncio.run(test_custom_domains())
