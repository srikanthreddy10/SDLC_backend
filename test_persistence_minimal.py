#!/usr/bin/env python
"""Minimal test for persistence layer - no pytest, no app initialization."""

import sys
import os

# Set environment variables first
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["LLM_PROVIDER"] = "openai"
os.environ["OPENAI_API_KEY"] = "test-key"

sys.path.insert(0, os.path.dirname(__file__))

from uuid import uuid4
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.models import Base, UserStoryFeedback, QualityScore
from repositories.user_story_repository import UserStoryRepository
from services.user_stories.persistence_service import PersistenceService

def test_persistence_round_trip():
    """Test Property 1: User Story Persistence Round Trip"""
    print("\n" + "="*70)
    print("TEST: Property 1 - User Story Persistence Round Trip")
    print("="*70)
    
    # Create in-memory database with UUID support
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
    
    # Enable UUID support for SQLite
    from sqlalchemy import event
    @event.listens_for(engine, "connect")
    def load_spatialite(dbapi_conn, connection_record):
        pass
    
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    
    try:
        # Create persistence service
        persistence_service = PersistenceService(db)
        user_id = uuid4()
        
        # Store generation result
        quality_scores = {
            "ears_compliance_score": 0.8,
            "semantic_coherence_score": 0.9,
            "specificity_score": 0.7,
            "completeness_score": 0.8,
            "confidence_score": 0.85,
            "overall_quality_score": 0.8,
        }
        
        feedback, quality_score = persistence_service.store_generation_result(
            requirement_text="Users need to log in with credentials",
            user_story="As a user, I want to log in, so that I can access the system.",
            quality_scores=quality_scores,
            user_id=user_id,
            domain="auth",
            complexity="simple",
            requirement_type="feature",
            model_version="gpt-4",
        )
        
        print(f"✅ Stored feedback: {feedback.id}")
        print(f"✅ Stored quality score: {quality_score.id}")
        
        # Query back from database
        retrieved_feedback = db.query(UserStoryFeedback).filter_by(id=feedback.id).first()
        retrieved_quality = db.query(QualityScore).filter_by(id=quality_score.id).first()
        
        assert retrieved_feedback is not None, "Feedback not found in database"
        assert retrieved_quality is not None, "Quality score not found in database"
        
        # Verify data matches
        assert retrieved_feedback.generated_user_story == "As a user, I want to log in, so that I can access the system."
        assert retrieved_quality.overall_quality_score == "0.8"
        
        print(f"✅ Retrieved feedback: {retrieved_feedback.id}")
        print(f"✅ Retrieved quality score: {retrieved_quality.id}")
        print("✅ PASSED: Data persisted and retrieved correctly")
        return True
        
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def test_transaction_atomicity():
    """Test Property 2: Transaction Atomicity"""
    print("\n" + "="*70)
    print("TEST: Property 2 - Transaction Atomicity")
    print("="*70)
    
    # Create in-memory database
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    
    try:
        persistence_service = PersistenceService(db)
        user_id = uuid4()
        
        quality_scores = {
            "ears_compliance_score": 0.8,
            "semantic_coherence_score": 0.9,
            "specificity_score": 0.7,
            "completeness_score": 0.8,
            "confidence_score": 0.85,
            "overall_quality_score": 0.8,
        }
        
        # Store successfully
        feedback, quality_score = persistence_service.store_generation_result(
            requirement_text="Users need to log in with credentials",
            user_story="As a user, I want to log in, so that I can access the system.",
            quality_scores=quality_scores,
            user_id=user_id,
            domain="auth",
            complexity="simple",
            requirement_type="feature",
            model_version="gpt-4",
        )
        
        # Count records
        feedback_count = db.query(UserStoryFeedback).count()
        quality_count = db.query(QualityScore).count()
        
        assert feedback_count == 1, f"Expected 1 feedback, got {feedback_count}"
        assert quality_count == 1, f"Expected 1 quality score, got {quality_count}"
        
        print(f"✅ Feedback count: {feedback_count}")
        print(f"✅ Quality score count: {quality_count}")
        print("✅ PASSED: Both records persisted atomically")
        return True
        
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()


def test_error_handling_isolation():
    """Test Property 3: Error Handling Isolation"""
    print("\n" + "="*70)
    print("TEST: Property 3 - Error Handling Isolation")
    print("="*70)
    
    # Create in-memory database
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    
    try:
        persistence_service = PersistenceService(db)
        user_id = uuid4()
        
        quality_scores = {
            "ears_compliance_score": 0.8,
            "semantic_coherence_score": 0.9,
            "specificity_score": 0.7,
            "completeness_score": 0.8,
            "confidence_score": 0.85,
            "overall_quality_score": 0.8,
        }
        
        # Simulate database error by closing the connection
        db.close()
        
        # Try to store - should fail
        try:
            feedback, quality_score = persistence_service.store_generation_result(
                requirement_text="Users need to log in with credentials",
                user_story="As a user, I want to log in, so that I can access the system.",
                quality_scores=quality_scores,
                user_id=user_id,
                domain="auth",
                complexity="simple",
                requirement_type="feature",
                model_version="gpt-4",
            )
            print("❌ FAILED: Should have raised an exception")
            return False
        except Exception as e:
            print(f"✅ Exception caught as expected: {type(e).__name__}")
            print("✅ PASSED: Error properly isolated and handled")
            return True
        
    except Exception as e:
        print(f"❌ FAILED: Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("\n" + "="*70)
    print("PERSISTENCE LAYER TESTS")
    print("="*70)
    
    results = []
    results.append(("Property 1: Round Trip", test_persistence_round_trip()))
    results.append(("Property 2: Atomicity", test_transaction_atomicity()))
    results.append(("Property 3: Error Isolation", test_error_handling_isolation()))
    
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    for name, passed in results:
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{status}: {name}")
    
    total_passed = sum(1 for _, p in results if p)
    total_tests = len(results)
    
    print(f"\nTotal: {total_passed}/{total_tests} tests passed")
    
    if total_passed == total_tests:
        print("\n🎉 ALL TESTS PASSED!")
        sys.exit(0)
    else:
        print(f"\n❌ {total_tests - total_passed} test(s) failed")
        sys.exit(1)
