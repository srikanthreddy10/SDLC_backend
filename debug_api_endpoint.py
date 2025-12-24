#!/usr/bin/env python
"""Debug script to test the actual API endpoint and reproduce the error."""

import sys
import os
import asyncio
import json
from datetime import datetime

# Add the backend directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Set up environment
os.environ.setdefault("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/ai_feature_generator")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Import the FastAPI app
from api.main import app
from core.models import UserStoryFeedback, QualityScore, User, Base
from api.dependencies import get_db

# Create test database connection
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/ai_feature_generator")

def test_api_endpoint():
    """Test the actual API endpoint to reproduce the error."""
    print("🔍 Starting API endpoint debugging...")
    
    # Create test client
    client = TestClient(app)
    
    # First, let's check if we can connect to the database
    try:
        engine = create_engine(DATABASE_URL)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        db = SessionLocal()
        
        # Check if we have any user story feedback records
        feedbacks = db.query(UserStoryFeedback).limit(5).all()
        print(f"📊 Found {len(feedbacks)} user story feedback records in database")
        
        if len(feedbacks) == 0:
            print("❌ No user story feedback records found. Creating a test record...")
            
            # Create a test user first
            test_user = User(
                user_id="test-user-123",
                email="test@example.com",
                hashed_password="test",
                is_active=True,
                is_superuser=False,
                is_verified=True
            )
            db.add(test_user)
            db.flush()
            
            # Create a test feedback record
            test_feedback = UserStoryFeedback(
                id="test-story-123",
                requirement_text="Test requirement",
                generated_user_story="Test user story",
                clarity_score="0",
                completeness_score="0", 
                accuracy_score="0",
                actionability_score="0",
                scope_score="0",
                user_id="test-user-123",
                model_version=None,  # This is nullable - potential issue
                prompt_version=None,  # This is nullable - potential issue
                requirement_domain=None,  # This is nullable - potential issue
                requirement_complexity=None,  # This is nullable - potential issue
                requirement_type=None,  # This is nullable - potential issue
            )
            db.add(test_feedback)
            db.flush()
            
            # Create a test quality score
            test_quality_score = QualityScore(
                user_story_id="test-story-123",
                ears_compliance_score="0.8",
                semantic_coherence_score="0.85",
                specificity_score="0.9",
                completeness_score="0.75",
                confidence_score="0.88",
                overall_quality_score="0.84",
            )
            db.add(test_quality_score)
            db.commit()
            
            print("✅ Created test records")
            story_id = "test-story-123"
        else:
            # Use the first existing record
            story_id = feedbacks[0].id
            print(f"📝 Using existing story ID: {story_id}")
            
            # Check the nullable fields
            feedback = feedbacks[0]
            print(f"   Model version: {feedback.model_version}")
            print(f"   Prompt version: {feedback.prompt_version}")
            print(f"   Domain: {feedback.requirement_domain}")
            print(f"   Complexity: {feedback.requirement_complexity}")
            print(f"   Type: {feedback.requirement_type}")
            
            # Check if quality score exists
            quality_score = db.query(QualityScore).filter(
                QualityScore.user_story_id == story_id
            ).first()
            
            if quality_score:
                print(f"   Quality scores found:")
                print(f"     Overall: {quality_score.overall_quality_score}")
                print(f"     EARS: {quality_score.ears_compliance_score}")
            else:
                print("❌ No quality score found for this story")
        
        db.close()
        
    except Exception as db_error:
        print(f"❌ Database connection failed: {str(db_error)}")
        print(f"   Error type: {type(db_error).__name__}")
        return False
    
    # Now test the API endpoint
    print(f"\n🚀 Testing API endpoint: GET /api/user-stories/{story_id}")
    
    try:
        # We need to authenticate first - let's try without auth to see what happens
        response = client.get(f"/api/user-stories/{story_id}")
        
        print(f"📊 Response status: {response.status_code}")
        print(f"📊 Response headers: {dict(response.headers)}")
        
        if response.status_code == 401:
            print("🔐 Authentication required - this is expected")
            print("   The endpoint requires authentication, but the error we're debugging")
            print("   should occur after authentication, during response building")
            return True
        
        try:
            response_json = response.json()
            print(f"📊 Response body: {json.dumps(response_json, indent=2)}")
            
            if response.status_code == 400 and response_json.get("detail", {}).get("message") == "Invalid story ID format":
                print("🎯 REPRODUCED THE ERROR!")
                print("   This confirms the issue is in the response building logic")
                return False
            else:
                print("✅ No error - endpoint working correctly")
                return True
                
        except json.JSONDecodeError:
            print(f"📊 Response body (raw): {response.text}")
            
    except Exception as api_error:
        print(f"❌ API test failed: {str(api_error)}")
        print(f"   Error type: {type(api_error).__name__}")
        import traceback
        traceback.print_exc()
        return False
    
    return True

def test_pydantic_validation():
    """Test Pydantic validation with None values."""
    print("\n🧪 Testing Pydantic validation with None values...")
    
    from api.schemas.user_story_schemas import GenerationMetadata, QualityScores
    
    # Test quality scores with None values
    try:
        quality_scores = QualityScores(
            ears_compliance_score=float(None or 0),  # This should work
            semantic_coherence_score=float("0.85"),
            specificity_score=float("0.9"),
            completeness_score=float("0.75"),
            confidence_score=float("0.88"),
            overall_quality_score=float("0.84"),
        )
        print("✅ Quality scores validation passed")
    except Exception as e:
        print(f"❌ Quality scores validation failed: {str(e)}")
        return False
    
    # Test metadata with None values
    try:
        metadata = GenerationMetadata(
            requirement_id="test-id",
            user_story_id="test-id",
            model_version=None or "unknown",  # This should work
            prompt_version=None or "unknown",
            generation_timestamp=int(datetime.utcnow().timestamp()),
            generation_time_ms=0,
            domain=None or "unknown",
            complexity=None or "unknown",
            requirement_type=None or "unknown",
            priority="P1",
        )
        print("✅ Metadata validation passed")
        return True
    except Exception as e:
        print(f"❌ Metadata validation failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🔧 API Endpoint Debugging Tool")
    print("=" * 50)
    
    # Test Pydantic validation first
    pydantic_ok = test_pydantic_validation()
    
    # Test API endpoint
    api_ok = test_api_endpoint()
    
    print("\n" + "=" * 50)
    print("📋 SUMMARY:")
    print(f"   Pydantic validation: {'✅ PASS' if pydantic_ok else '❌ FAIL'}")
    print(f"   API endpoint test: {'✅ PASS' if api_ok else '❌ FAIL'}")
    
    if not pydantic_ok or not api_ok:
        print("\n🎯 ISSUE IDENTIFIED - Check the output above for details")
        sys.exit(1)
    else:
        print("\n✅ All tests passed - issue may be environment-specific")
        sys.exit(0)