#!/usr/bin/env python
"""Check what story IDs exist in the database."""

import sys
import os

# Add the backend directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Set up environment
os.environ.setdefault("DATABASE_URL", "sqlite:///./test.db")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from core.models import UserStoryFeedback, QualityScore, Base

# Create engine and session
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./test.db")
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
db = SessionLocal()

try:
    # Get all user story feedback records
    feedbacks = db.query(UserStoryFeedback).all()
    print(f"Found {len(feedbacks)} user story feedback records:")
    
    for feedback in feedbacks[:10]:  # Show first 10
        print(f"\n  ID: {feedback.id}")
        print(f"  User ID: {feedback.user_id}")
        print(f"  Requirement: {feedback.requirement_text[:50]}...")
        print(f"  Model Version: {feedback.model_version}")
        print(f"  Domain: {feedback.requirement_domain}")
        print(f"  Complexity: {feedback.requirement_complexity}")
        print(f"  Type: {feedback.requirement_type}")
        
        # Check if quality score exists
        quality_score = db.query(QualityScore).filter(
            QualityScore.user_story_id == feedback.id
        ).first()
        
        if quality_score:
            print(f"  Quality Score: {quality_score.overall_quality_score}")
        else:
            print(f"  Quality Score: NOT FOUND")
    
    if len(feedbacks) == 0:
        print("  No records found in database")
    
    print(f"\n\nTotal records: {len(feedbacks)}")
    
finally:
    db.close()
