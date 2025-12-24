#!/usr/bin/env python
"""
Diagnostic script to investigate the user story view details issue.
This script will:
1. Check database schema
2. Query actual data
3. Test the repository methods
4. Identify the root cause
"""

import sys
import os
from datetime import datetime
from uuid import uuid4

# Add backend to path
sys.path.insert(0, os.path.dirname(__file__))

from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker
from core.models import Base, User, UserStoryFeedback, QualityScore
from repositories.user_story_repository import UserStoryRepository
from core.config import get_settings

settings = get_settings()

def print_section(title):
    """Print a formatted section header."""
    print(f"\n{'='*80}")
    print(f"  {title}")
    print(f"{'='*80}\n")

def check_database_schema():
    """Check the database schema."""
    print_section("1. DATABASE SCHEMA CHECK")
    
    engine = create_engine(settings.database_url)
    inspector = inspect(engine)
    
    # Check user_story_feedback table
    print("UserStoryFeedback columns:")
    if 'user_story_feedback' in inspector.get_table_names():
        for col in inspector.get_columns('user_story_feedback'):
            print(f"  - {col['name']}: {col['type']} (nullable={col['nullable']})")
    else:
        print("  ❌ Table 'user_story_feedback' does not exist!")
        return False
    
    # Check quality_score table
    print("\nQualityScore columns:")
    if 'quality_score' in inspector.get_table_names():
        for col in inspector.get_columns('quality_score'):
            print(f"  - {col['name']}: {col['type']} (nullable={col['nullable']})")
    else:
        print("  ❌ Table 'quality_score' does not exist!")
        return False
    
    # Check user table
    print("\nUser columns:")
    if 'user' in inspector.get_table_names():
        for col in inspector.get_columns('user'):
            print(f"  - {col['name']}: {col['type']} (nullable={col['nullable']})")
    else:
        print("  ❌ Table 'user' does not exist!")
        return False
    
    # Check foreign keys
    print("\nForeign Keys:")
    fks = inspector.get_foreign_keys('user_story_feedback')
    if fks:
        for fk in fks:
            print(f"  - {fk['constrained_columns']} -> {fk['referred_table']}.{fk['referred_columns']}")
    else:
        print("  ⚠️  No foreign keys found on user_story_feedback!")
    
    return True

def check_data():
    """Check actual data in the database."""
    print_section("2. DATA CHECK")
    
    engine = create_engine(settings.database_url)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # Check users
        users = session.query(User).all()
        print(f"Total users: {len(users)}")
        if users:
            print("\nUser details:")
            for user in users[:3]:  # Show first 3
                print(f"  - id={user.id}, user_id={user.user_id}, email={user.email}")
        
        # Check user_story_feedback
        feedbacks = session.query(UserStoryFeedback).all()
        print(f"\nTotal user story feedbacks: {len(feedbacks)}")
        if feedbacks:
            print("\nFeedback details (first 3):")
            for fb in feedbacks[:3]:
                print(f"  - id={fb.id}")
                print(f"    user_id={fb.user_id}")
                print(f"    requirement_text={fb.requirement_text[:50]}...")
        
        # Check quality_score
        scores = session.query(QualityScore).all()
        print(f"\nTotal quality scores: {len(scores)}")
        if scores:
            print("\nQuality score details (first 3):")
            for score in scores[:3]:
                print(f"  - id={score.id}")
                print(f"    user_story_id={score.user_story_id}")
                print(f"    overall_quality_score={score.overall_quality_score}")
        
        # Check for mismatches
        print("\n" + "-"*80)
        print("MISMATCH CHECK:")
        print("-"*80)
        
        if feedbacks and scores:
            # Check if all feedbacks have corresponding quality scores
            feedback_ids = {fb.id for fb in feedbacks}
            score_story_ids = {score.user_story_id for score in scores}
            
            missing_scores = feedback_ids - score_story_ids
            if missing_scores:
                print(f"❌ {len(missing_scores)} feedbacks missing quality scores:")
                for fid in list(missing_scores)[:5]:
                    print(f"   - {fid}")
            else:
                print("✅ All feedbacks have corresponding quality scores")
            
            # Check user_id references
            if users:
                user_ids = {u.user_id for u in users if u.user_id}
                feedback_user_ids = {fb.user_id for fb in feedbacks}
                
                invalid_refs = feedback_user_ids - user_ids
                if invalid_refs:
                    print(f"❌ {len(invalid_refs)} feedbacks have invalid user_id references:")
                    for uid in list(invalid_refs)[:5]:
                        print(f"   - {uid}")
                else:
                    print("✅ All feedbacks have valid user_id references")
        
        return len(feedbacks) > 0
    
    finally:
        session.close()

def test_repository_query():
    """Test the repository query method."""
    print_section("3. REPOSITORY QUERY TEST")
    
    engine = create_engine(settings.database_url)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        repo = UserStoryRepository(session)
        
        # Get a feedback record
        feedback = session.query(UserStoryFeedback).first()
        
        if not feedback:
            print("❌ No feedback records found to test")
            return False
        
        story_id = str(feedback.id)
        print(f"Testing with story_id: {story_id}")
        
        # Test the repository method
        print("\nCalling repository.get_user_story_with_quality_score()...")
        try:
            result = repo.get_user_story_with_quality_score(story_id=story_id)
            
            if result:
                fb, qs = result
                print(f"✅ Query successful!")
                print(f"   Feedback ID: {fb.id}")
                print(f"   Quality Score ID: {qs.id}")
                print(f"   Overall Score: {qs.overall_quality_score}")
                return True
            else:
                print(f"❌ Query returned None")
                
                # Debug: Try separate queries
                print("\nDebug: Testing separate queries...")
                fb_direct = session.query(UserStoryFeedback).filter(
                    UserStoryFeedback.id == story_id
                ).first()
                print(f"  Feedback query result: {fb_direct is not None}")
                
                qs_direct = session.query(QualityScore).filter(
                    QualityScore.user_story_id == story_id
                ).first()
                print(f"  Quality score query result: {qs_direct is not None}")
                
                return False
        
        except Exception as e:
            print(f"❌ Query failed with error: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    finally:
        session.close()

def test_user_id_consistency():
    """Test user_id consistency."""
    print_section("4. USER_ID CONSISTENCY CHECK")
    
    engine = create_engine(settings.database_url)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # Get a user
        user = session.query(User).first()
        
        if not user:
            print("❌ No users found")
            return False
        
        print(f"User details:")
        print(f"  id (UUID): {user.id}")
        print(f"  user_id (String): {user.user_id}")
        print(f"  id as string: {str(user.id)}")
        
        # Check if they match
        if user.user_id == str(user.id):
            print(f"\n✅ user_id matches str(id)")
        else:
            print(f"\n❌ user_id DOES NOT match str(id)")
            print(f"   This could cause foreign key issues!")
        
        # Get feedbacks for this user
        feedbacks = session.query(UserStoryFeedback).filter(
            UserStoryFeedback.user_id == user.user_id
        ).all()
        
        print(f"\nFeedbacks for this user (user_id={user.user_id}): {len(feedbacks)}")
        
        # Try with str(id)
        feedbacks_by_id = session.query(UserStoryFeedback).filter(
            UserStoryFeedback.user_id == str(user.id)
        ).all()
        
        print(f"Feedbacks for this user (str(id)={str(user.id)}): {len(feedbacks_by_id)}")
        
        return True
    
    finally:
        session.close()

def main():
    """Run all diagnostics."""
    print("\n" + "="*80)
    print("  USER STORY VIEW DETAILS - DIAGNOSTIC REPORT")
    print("="*80)
    
    results = {
        "Schema Check": check_database_schema(),
        "Data Check": check_data(),
        "User ID Consistency": test_user_id_consistency(),
        "Repository Query Test": test_repository_query(),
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
