#!/usr/bin/env python
"""
Test the actual API endpoint to verify the fix works.
"""

import sys
import os
import asyncio
import json
from uuid import uuid4

sys.path.insert(0, os.path.dirname(__file__))

from sqlalchemy.orm import sessionmaker
from core.database import engine
from core.models import User, UserStoryFeedback, QualityScore
from api.routes.user_story_routes import get_user_story_by_id
from api.dependencies import get_user_story_repository
from auth.fastapi_users_config import current_active_user
from unittest.mock import MagicMock, AsyncMock

def print_section(title):
    """Print a formatted section header."""
    print(f"\n{'='*80}")
    print(f"  {title}")
    print(f"{'='*80}\n")

async def test_endpoint():
    """Test the GET /api/user-stories/{story_id} endpoint."""
    print_section("TESTING API ENDPOINT")
    
    # Get database session
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # Get a feedback record
        feedback = session.query(UserStoryFeedback).first()
        
        if not feedback:
            print("❌ No feedback records found")
            return False
        
        story_id = str(feedback.id)
        print(f"Testing with story_id: {story_id}")
        
        # Get the user
        user = session.query(User).filter(User.user_id == feedback.user_id).first()
        
        if not user:
            print(f"❌ User not found for user_id: {feedback.user_id}")
            return False
        
        print(f"User: {user.email} (id={user.id}, user_id={user.user_id})")
        
        # Mock the dependencies
        mock_user = MagicMock(spec=User)
        mock_user.id = user.id
        mock_user.user_id = user.user_id
        mock_user.roles = []
        
        # Create a mock repository
        from repositories.user_story_repository import UserStoryRepository
        repo = UserStoryRepository(session)
        
        # Call the endpoint
        print(f"\nCalling endpoint with story_id={story_id}...")
        try:
            result = await get_user_story_by_id(
                story_id=story_id,
                current_user=mock_user,
                repository=repo
            )
            
            print(f"✅ Endpoint call successful!")
            print(f"\nResponse:")
            print(f"  ID: {result.id}")
            print(f"  Generated Story: {result.generated_story[:100]}...")
            print(f"  Overall Quality Score: {result.quality_scores.overall_quality_score}")
            print(f"  Created At: {result.created_at}")
            
            return True
        
        except Exception as e:
            print(f"❌ Endpoint call failed: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    finally:
        session.close()

async def main():
    """Run the test."""
    print("\n" + "="*80)
    print("  API ENDPOINT TEST")
    print("="*80)
    
    success = await test_endpoint()
    
    print_section("RESULT")
    if success:
        print("✅ API ENDPOINT TEST PASSED")
        return 0
    else:
        print("❌ API ENDPOINT TEST FAILED")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
