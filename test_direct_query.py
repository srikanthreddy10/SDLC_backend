#!/usr/bin/env python
"""
Direct test of the repository query without full API dependencies.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from sqlalchemy.orm import sessionmaker
from core.database import engine
from core.models import User, UserStoryFeedback, QualityScore
from repositories.user_story_repository import UserStoryRepository

def print_section(title):
    """Print a formatted section header."""
    print(f"\n{'='*80}")
    print(f"  {title}")
    print(f"{'='*80}\n")

def test_query():
    """Test the repository query directly."""
    print_section("DIRECT REPOSITORY QUERY TEST")
    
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
        print(f"Feedback user_id: {feedback.user_id}")
        
        # Create repository
        repo = UserStoryRepository(session)
        
        # Test the query
        print(f"\nCalling repository.get_user_story_with_quality_score()...")
        result = repo.get_user_story_with_quality_score(story_id=story_id)
        
        if result:
            fb, qs = result
            print(f"✅ Query successful!")
            print(f"\nFeedback:")
            print(f"  ID: {fb.id}")
            print(f"  User ID: {fb.user_id}")
            print(f"  Requirement: {fb.requirement_text[:50]}...")
            print(f"  Generated Story: {fb.generated_user_story[:100]}...")
            
            print(f"\nQuality Score:")
            print(f"  ID: {qs.id}")
            print(f"  User Story ID: {qs.user_story_id}")
            print(f"  Overall Score: {qs.overall_quality_score}")
            print(f"  EARS Compliance: {qs.ears_compliance_score}")
            
            # Verify the data matches
            if fb.id == qs.user_story_id:
                print(f"\n✅ Feedback ID matches Quality Score user_story_id")
            else:
                print(f"\n❌ Feedback ID DOES NOT match Quality Score user_story_id")
                return False
            
            return True
        else:
            print(f"❌ Query returned None")
            return False
    
    except Exception as e:
        print(f"❌ Query failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    finally:
        session.close()

def test_with_user_id():
    """Test querying by user_id."""
    print_section("QUERY BY USER_ID TEST")
    
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # Get a user
        user = session.query(User).first()
        
        if not user:
            print("❌ No users found")
            return False
        
        print(f"User: {user.email}")
        print(f"  id: {user.id}")
        print(f"  user_id: {user.user_id}")
        
        # Get feedbacks for this user
        feedbacks = session.query(UserStoryFeedback).filter(
            UserStoryFeedback.user_id == user.user_id
        ).all()
        
        print(f"\nFeedbacks for this user: {len(feedbacks)}")
        
        if feedbacks:
            print(f"✅ Found {len(feedbacks)} feedbacks for user")
            
            # Test getting one
            fb = feedbacks[0]
            repo = UserStoryRepository(session)
            result = repo.get_user_story_with_quality_score(story_id=str(fb.id))
            
            if result:
                print(f"✅ Successfully retrieved feedback {fb.id}")
                return True
            else:
                print(f"❌ Failed to retrieve feedback {fb.id}")
                return False
        else:
            print(f"⚠️  No feedbacks found for this user")
            return True
    
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    finally:
        session.close()

def main():
    """Run all tests."""
    print("\n" + "="*80)
    print("  DIRECT REPOSITORY QUERY TEST")
    print("="*80)
    
    results = {
        "Direct Query Test": test_query(),
        "Query by User ID Test": test_with_user_id(),
    }
    
    print_section("SUMMARY")
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status}: {test_name}")
    
    all_passed = all(results.values())
    print(f"\nOverall: {'✅ ALL TESTS PASSED' if all_passed else '❌ SOME TESTS FAILED'}")
    
    return 0 if all_passed else 1

if __name__ == "__main__":
    sys.exit(main())
