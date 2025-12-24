#!/usr/bin/env python
"""
Simple test without Unicode characters to verify the fix.
"""

import sys
import os
import asyncio

sys.path.insert(0, os.path.dirname(__file__))

from sqlalchemy.orm import sessionmaker
from core.database import engine
from core.models import User, UserStoryFeedback, QualityScore
from repositories.user_story_repository import UserStoryRepository
from api.routes.user_story_routes import get_user_story_by_id
from unittest.mock import MagicMock

async def test_endpoint():
    """Test the endpoint."""
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # Get a feedback record
        feedback = session.query(UserStoryFeedback).first()
        
        if not feedback:
            print("FAIL: No feedback records found")
            return False
        
        story_id = str(feedback.id)
        print(f"Testing with story_id: {story_id}")
        
        # Get the user
        user = session.query(User).filter(User.user_id == feedback.user_id).first()
        
        if not user:
            print(f"FAIL: User not found for user_id: {feedback.user_id}")
            return False
        
        print(f"User: {user.email}")
        
        # Mock the user
        mock_user = MagicMock(spec=User)
        mock_user.id = user.id
        mock_user.user_id = user.user_id
        mock_user.roles = []
        
        # Create repository
        repo = UserStoryRepository(session)
        
        # Call the endpoint
        print(f"Calling endpoint...")
        try:
            result = await get_user_story_by_id(
                story_id=story_id,
                current_user=mock_user,
                repository=repo
            )
            
            print(f"SUCCESS: Endpoint returned data")
            print(f"  ID: {result.id}")
            print(f"  Quality Score: {result.quality_scores.overall_quality_score}")
            print(f"  Metadata requirement_id: {result.metadata.requirement_id}")
            print(f"  Metadata user_story_id: {result.metadata.user_story_id}")
            
            return True
        
        except Exception as e:
            print(f"FAIL: Endpoint call failed")
            print(f"  Error: {str(e)}")
            print(f"  Type: {type(e).__name__}")
            import traceback
            traceback.print_exc()
            return False
    
    finally:
        session.close()

async def main():
    """Run the test."""
    print("=" * 80)
    print("SIMPLE ENDPOINT TEST")
    print("=" * 80)
    
    success = await test_endpoint()
    
    print("=" * 80)
    if success:
        print("RESULT: PASS")
        return 0
    else:
        print("RESULT: FAIL")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
