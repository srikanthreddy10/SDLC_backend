#!/usr/bin/env python
"""Detailed debugging to find the exact source of the ValueError."""

import requests
import json
import sys
import os

# Add the backend directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Set up environment
os.environ.setdefault("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/ai_feature_generator")

def test_database_directly():
    """Test the database directly to see what data we have."""
    print("🔍 Testing database directly...")
    
    try:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from core.models import UserStoryFeedback, QualityScore
        
        DATABASE_URL = os.environ.get("DATABASE_URL")
        engine = create_engine(DATABASE_URL)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        db = SessionLocal()
        
        # Get the story that's causing issues
        story_id = "95e13b99-0a26-4a03-9bb0-3f551931221d"
        
        print(f"   Looking for story: {story_id}")
        
        # Get feedback record
        feedback = db.query(UserStoryFeedback).filter(
            UserStoryFeedback.id == story_id
        ).first()
        
        if not feedback:
            print("   ❌ Feedback record not found")
            return False
        
        print("   ✅ Feedback record found:")
        print(f"      ID: {feedback.id}")
        print(f"      User ID: {feedback.user_id}")
        print(f"      Model version: {repr(feedback.model_version)}")
        print(f"      Prompt version: {repr(feedback.prompt_version)}")
        print(f"      Domain: {repr(feedback.requirement_domain)}")
        print(f"      Complexity: {repr(feedback.requirement_complexity)}")
        print(f"      Type: {repr(feedback.requirement_type)}")
        print(f"      Created at: {feedback.created_at}")
        
        # Get quality score
        quality_score = db.query(QualityScore).filter(
            QualityScore.user_story_id == story_id
        ).first()
        
        if not quality_score:
            print("   ❌ Quality score record not found")
            return False
        
        print("   ✅ Quality score record found:")
        print(f"      ID: {quality_score.id}")
        print(f"      EARS: {repr(quality_score.ears_compliance_score)}")
        print(f"      Semantic: {repr(quality_score.semantic_coherence_score)}")
        print(f"      Specificity: {repr(quality_score.specificity_score)}")
        print(f"      Completeness: {repr(quality_score.completeness_score)}")
        print(f"      Confidence: {repr(quality_score.confidence_score)}")
        print(f"      Overall: {repr(quality_score.overall_quality_score)}")
        
        # Test the conversion logic
        print("\n   🧪 Testing conversion logic:")
        
        try:
            from api.schemas.user_story_schemas import QualityScores, GenerationMetadata
            
            # Test quality scores conversion
            quality_scores = QualityScores(
                ears_compliance_score=float(quality_score.ears_compliance_score or 0),
                semantic_coherence_score=float(quality_score.semantic_coherence_score or 0),
                specificity_score=float(quality_score.specificity_score or 0),
                completeness_score=float(quality_score.completeness_score or 0),
                confidence_score=float(quality_score.confidence_score or 0),
                overall_quality_score=float(quality_score.overall_quality_score or 0),
            )
            print("      ✅ Quality scores conversion successful")
            
            # Test metadata building
            metadata = GenerationMetadata(
                requirement_id=str(feedback.id),
                user_story_id=str(feedback.id),
                model_version=feedback.model_version or "unknown",
                prompt_version=feedback.prompt_version or "unknown",
                generation_timestamp=int(feedback.created_at.timestamp()),
                generation_time_ms=0,
                domain=feedback.requirement_domain or "unknown",
                complexity=feedback.requirement_complexity or "unknown",
                requirement_type=feedback.requirement_type or "unknown",
                priority="P1",
            )
            print("      ✅ Metadata building successful")
            
            return True
            
        except Exception as conversion_error:
            print(f"      ❌ Conversion failed: {str(conversion_error)}")
            print(f"         Error type: {type(conversion_error).__name__}")
            import traceback
            traceback.print_exc()
            return False
        
        finally:
            db.close()
            
    except Exception as e:
        print(f"   ❌ Database test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

def test_repository_method():
    """Test the repository method directly."""
    print("\n🔍 Testing repository method directly...")
    
    try:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from repositories.user_story_repository import UserStoryRepository
        
        DATABASE_URL = os.environ.get("DATABASE_URL")
        engine = create_engine(DATABASE_URL)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        db = SessionLocal()
        
        repository = UserStoryRepository(db)
        story_id = "95e13b99-0a26-4a03-9bb0-3f551931221d"
        
        print(f"   Testing repository.get_user_story_with_quality_score('{story_id}')")
        
        result = repository.get_user_story_with_quality_score(story_id)
        
        if result is None:
            print("   ❌ Repository returned None")
            return False
        
        feedback, quality_score = result
        print("   ✅ Repository returned data successfully")
        print(f"      Feedback ID: {feedback.id}")
        print(f"      Quality Score ID: {quality_score.id}")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Repository test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()

def test_endpoint_logic():
    """Test the endpoint logic step by step."""
    print("\n🔍 Testing endpoint logic step by step...")
    
    try:
        # Import everything we need
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from repositories.user_story_repository import UserStoryRepository
        from api.schemas.user_story_schemas import (
            QualityScores, GenerationMetadata, UserStoryDetailResponse
        )
        from core.models import User
        
        DATABASE_URL = os.environ.get("DATABASE_URL")
        engine = create_engine(DATABASE_URL)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        db = SessionLocal()
        
        repository = UserStoryRepository(db)
        story_id = "95e13b99-0a26-4a03-9bb0-3f551931221d"
        
        print(f"   Step 1: Getting story from repository...")
        result = repository.get_user_story_with_quality_score(story_id)
        
        if not result:
            print("   ❌ No result from repository")
            return False
        
        feedback, quality_score = result
        print("   ✅ Got data from repository")
        
        print(f"   Step 2: Building quality scores...")
        try:
            quality_scores = QualityScores(
                ears_compliance_score=float(quality_score.ears_compliance_score or 0),
                semantic_coherence_score=float(quality_score.semantic_coherence_score or 0),
                specificity_score=float(quality_score.specificity_score or 0),
                completeness_score=float(quality_score.completeness_score or 0),
                confidence_score=float(quality_score.confidence_score or 0),
                overall_quality_score=float(quality_score.overall_quality_score or 0),
            )
            print("   ✅ Quality scores built successfully")
        except Exception as score_error:
            print(f"   ❌ Quality scores failed: {str(score_error)}")
            raise
        
        print(f"   Step 3: Building metadata...")
        try:
            metadata = GenerationMetadata(
                requirement_id=str(feedback.id),
                user_story_id=str(feedback.id),
                model_version=feedback.model_version or "unknown",
                prompt_version=feedback.prompt_version or "unknown",
                generation_timestamp=int(feedback.created_at.timestamp()),
                generation_time_ms=0,
                domain=feedback.requirement_domain or "unknown",
                complexity=feedback.requirement_complexity or "unknown",
                requirement_type=feedback.requirement_type or "unknown",
                priority="P1",
            )
            print("   ✅ Metadata built successfully")
        except Exception as metadata_error:
            print(f"   ❌ Metadata failed: {str(metadata_error)}")
            raise
        
        print(f"   Step 4: Building full response...")
        try:
            response = UserStoryDetailResponse(
                id=str(feedback.id),
                requirement_text=feedback.requirement_text,
                generated_story=feedback.generated_user_story,
                quality_scores=quality_scores,
                metadata=metadata,
                feedback=None,
                created_at=feedback.created_at.isoformat(),
                updated_at=feedback.updated_at.isoformat(),
            )
            print("   ✅ Full response built successfully")
            print(f"      Response ID: {response.id}")
            return True
        except Exception as response_error:
            print(f"   ❌ Response building failed: {str(response_error)}")
            raise
        
    except Exception as e:
        print(f"   ❌ Endpoint logic test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()

if __name__ == "__main__":
    print("🔧 Detailed Error Debugging")
    print("=" * 50)
    
    # Test 1: Database directly
    db_ok = test_database_directly()
    
    # Test 2: Repository method
    repo_ok = test_repository_method()
    
    # Test 3: Endpoint logic
    endpoint_ok = test_endpoint_logic()
    
    print("\n" + "=" * 50)
    print("📋 SUMMARY:")
    print(f"   Database direct test: {'✅ PASS' if db_ok else '❌ FAIL'}")
    print(f"   Repository method test: {'✅ PASS' if repo_ok else '❌ FAIL'}")
    print(f"   Endpoint logic test: {'✅ PASS' if endpoint_ok else '❌ FAIL'}")
    
    if db_ok and repo_ok and endpoint_ok:
        print("\n✅ All tests passed - the issue might be elsewhere")
        print("   The error might be in the FastAPI request handling or middleware")
    else:
        print("\n❌ Found the issue - check the failed test above")
    
    sys.exit(0 if (db_ok and repo_ok and endpoint_ok) else 1)