"""SQLAlchemy models for the application."""

import uuid
from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import JSON, TIMESTAMP, Boolean, Column, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.types import TypeDecorator, CHAR

Base = declarative_base()


def generate_uuid() -> str:
    """Generate a UUID string."""
    return str(uuid.uuid4())


class GUID(TypeDecorator):
    """Platform-independent GUID type.
    
    Uses PostgreSQL's UUID type, otherwise uses CHAR(36), storing as stringified hex values.
    """
    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == 'postgresql':
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        else:
            return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value, dialect):
        """Convert UUID to string for storage."""
        if value is None:
            return value
        if not isinstance(value, UUID):
            # If it's already a string, try to validate it as UUID
            try:
                value = UUID(value)
            except (ValueError, AttributeError):
                return value
        # Always store as string
        return str(value)

    def process_result_value(self, value, dialect):
        """Convert string back to UUID."""
        if value is None:
            return value
        if isinstance(value, UUID):
            return value
        # Convert string to UUID
        try:
            return UUID(value)
        except (ValueError, AttributeError):
            return value
        return UUID(value) if value else None


class User(Base):
    """User model - enhanced for FastAPI-Users."""

    __tablename__ = "user"

    # FastAPI-Users required fields
    id = Column(GUID(), primary_key=True, default=uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_superuser = Column(Boolean, default=False, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)

    # Existing custom fields (preserved for backward compatibility)
    user_id = Column(String(36), unique=True, nullable=True)  # Legacy identifier
    github_username = Column(String(255), unique=True, nullable=True)
    github_id = Column(String(255), unique=True, nullable=True)
    password_hash = Column(String(255), nullable=True)  # Legacy field
    roles = Column(String(255), default="user", nullable=False)

    # Custom domains for user story generation
    custom_domains = Column(JSON, default=list, nullable=False)

    # Timestamps
    created_at = Column(TIMESTAMP, default=datetime.utcnow, nullable=False)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    feedbacks = relationship("UserStoryFeedback", back_populates="user")
    stakeholder_profile = relationship("Stakeholder", back_populates="user", uselist=False)


class UserStoryFeedback(Base):
    """User story feedback model."""

    __tablename__ = "user_story_feedback"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    requirement_text = Column(Text, nullable=False)
    generated_user_story = Column(Text, nullable=False)
    clarity_score = Column(String(10), nullable=False)
    completeness_score = Column(String(10), nullable=False)
    accuracy_score = Column(String(10), nullable=False)
    actionability_score = Column(String(10), nullable=False)
    scope_score = Column(String(10), nullable=False)
    missing_tags = Column(String(1000), nullable=True)
    wrong_tags = Column(String(1000), nullable=True)
    feedback_notes = Column(Text, nullable=True)
    user_id = Column(String(36), ForeignKey("user.user_id"), nullable=False)
    model_version = Column(String(255), nullable=True)
    prompt_version = Column(String(255), nullable=True)
    requirement_domain = Column(String(100), nullable=True)
    requirement_complexity = Column(String(50), nullable=True)
    requirement_type = Column(String(50), nullable=True)
    user_role = Column(String(50), nullable=True)
    user_experience_level = Column(String(50), nullable=True)
    created_at = Column(TIMESTAMP, default=datetime.utcnow, nullable=False)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="feedbacks")


class QualityScore(Base):
    """Quality score model."""

    __tablename__ = "quality_score"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_story_id = Column(String(36), nullable=False)
    ears_compliance_score = Column(String(10), nullable=False)
    semantic_coherence_score = Column(String(10), nullable=False)
    specificity_score = Column(String(10), nullable=False)
    completeness_score = Column(String(10), nullable=False)
    overall_quality_score = Column(String(10), nullable=False)
    confidence_score = Column(String(10), nullable=False)
    created_at = Column(TIMESTAMP, default=datetime.utcnow, nullable=False)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)


class Pattern(Base):
    """Pattern model."""

    __tablename__ = "pattern"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    pattern_type = Column(String(100), nullable=False)
    dimension = Column(String(100), nullable=True)
    group_by = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)
    affected_count = Column(String(20), nullable=True)
    total_count = Column(String(20), nullable=True)
    confidence_score = Column(String(10), nullable=True)
    recommendation = Column(Text, nullable=True)
    created_at = Column(TIMESTAMP, default=datetime.utcnow, nullable=False)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)


class PromptVersion(Base):
    """Prompt version model."""

    __tablename__ = "prompt_version"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    version = Column(String(50), unique=True, nullable=False)
    template = Column(Text, nullable=False)
    temperature = Column(String(10), nullable=True)
    max_tokens = Column(String(20), nullable=True)
    top_p = Column(String(10), nullable=True)
    quality_score = Column(String(10), nullable=True)
    is_active = Column(String(10), default="false", nullable=False)
    created_at = Column(TIMESTAMP, default=datetime.utcnow, nullable=False)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)


class Log(Base):
    """Log model."""

    __tablename__ = "log"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    timestamp = Column(TIMESTAMP, default=datetime.utcnow, nullable=False)
    level = Column(String(20), nullable=False)
    component = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    context = Column(JSON, nullable=True)
    user_id = Column(String(36), ForeignKey("user.user_id"), nullable=True)
    created_at = Column(TIMESTAMP, default=datetime.utcnow, nullable=False)
