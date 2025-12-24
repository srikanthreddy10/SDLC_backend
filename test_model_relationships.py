"""Test SQLAlchemy model relationships."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from core.models import Base, User, UserStoryFeedback, Log

# Create in-memory SQLite database for testing
engine = create_engine("sqlite:///:memory:")
Base.metadata.create_all(engine)
Session = sessionmaker(bind=engine)
session = Session()

print("✅ Database schema created successfully")

# Test User model
from uuid import uuid4
test_user = User(
    user_id=uuid4(),
    email="test@example.com",
    roles="user"
)
session.add(test_user)
session.commit()
print(f"✅ User created: {test_user.email}")

# Test UserStoryFeedback with relationship
feedback = UserStoryFeedback(
    requirement_text="Test requirement",
    generated_user_story="Test story",
    clarity_score="8",
    completeness_score="7",
    accuracy_score="9",
    actionability_score="8",
    scope_score="7",
    user_id=test_user.user_id
)
session.add(feedback)
session.commit()
print(f"✅ Feedback created with user_id: {feedback.user_id}")

# Test relationship
user_feedbacks = test_user.feedbacks
print(f"✅ User has {len(user_feedbacks)} feedback(s)")
print(f"✅ Feedback belongs to user: {feedback.user.email}")

# Test Log with optional user_id
log = Log(
    level="INFO",
    component="test",
    message="Test log",
    user_id=test_user.user_id
)
session.add(log)
session.commit()
print(f"✅ Log created with user_id: {log.user_id}")

print("\n🎉 All relationship tests passed!")
