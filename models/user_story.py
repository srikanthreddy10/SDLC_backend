"""
Enhanced User Story Model with Multi-User Story Support
Supports epics, dependencies, stakeholders, and releases
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, Float, ForeignKey, Enum as SQLEnum, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from enum import Enum
from datetime import datetime
from typing import List, Optional

from ..database import Base

class UserStoryStatus(str, Enum):
    BACKLOG = "backlog"
    READY = "ready"
    IN_PROGRESS = "in_progress"
    IN_REVIEW = "in_review"
    TESTING = "testing"
    DONE = "done"
    BLOCKED = "blocked"
    CANCELLED = "cancelled"

class UserStoryPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class UserStoryType(str, Enum):
    FEATURE = "feature"
    BUG = "bug"
    TECHNICAL_DEBT = "technical_debt"
    SPIKE = "spike"
    IMPROVEMENT = "improvement"

class UserStory(Base):
    __tablename__ = "user_stories"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    story = Column(Text, nullable=False)  # The actual user story text
    description = Column(Text)  # Additional description
    
    # Original requirement that generated this story
    requirement = Column(Text, nullable=False)
    additional_context = Column(Text)
    
    # Status and Priority
    status = Column(SQLEnum(UserStoryStatus), default=UserStoryStatus.BACKLOG, nullable=False)
    priority = Column(SQLEnum(UserStoryPriority), default=UserStoryPriority.MEDIUM, nullable=False)
    story_type = Column(SQLEnum(UserStoryType), default=UserStoryType.FEATURE, nullable=False)
    
    # Estimation
    story_points = Column(Integer)  # Fibonacci: 1, 2, 3, 5, 8, 13, 21
    estimated_hours = Column(Float)
    actual_hours = Column(Float)
    
    # Quality and AI metrics
    quality_score = Column(Float, default=0.0)
    ai_confidence = Column(Float, default=0.0)
    
    # Acceptance Criteria (JSON or separate table)
    acceptance_criteria = Column(Text)  # JSON string or plain text
    
    # Epic and Release associations
    epic_id = Column(Integer, ForeignKey("epics.id"), nullable=True)
    
    # Ownership and assignment
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    assigned_to_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    product_owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    # Sprint assignment
    sprint_id = Column(Integer, nullable=True)  # Will be added when Sprint model is created
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    
    # Relationships
    epic = relationship("Epic", back_populates="user_stories")
    created_by = relationship("User", foreign_keys=[created_by_id])
    assigned_to = relationship("User", foreign_keys=[assigned_to_id])
    product_owner = relationship("User", foreign_keys=[product_owner_id])
    
    # Dependencies
    outgoing_dependencies = relationship(
        "StoryDependency", 
        foreign_keys="StoryDependency.source_story_id",
        back_populates="source_story",
        cascade="all, delete-orphan"
    )
    incoming_dependencies = relationship(
        "StoryDependency", 
        foreign_keys="StoryDependency.target_story_id",
        back_populates="target_story"
    )
    
    # Stakeholders
    stakeholders = relationship("Stakeholder", secondary="stakeholder_stories", back_populates="user_stories")
    
    # Releases
    releases = relationship("Release", secondary="story_releases", back_populates="user_stories")
    
    # Comments/Feedback (if implemented)
    # comments = relationship("UserStoryComment", back_populates="user_story")
    
    @property
    def is_blocked(self) -> bool:
        """Check if story is blocked by dependencies"""
        if self.status == UserStoryStatus.BLOCKED:
            return True
        
        # Check if any blocking dependencies are unresolved
        for dep in self.incoming_dependencies:
            if (dep.dependency_type.value == "blocks" and 
                dep.status.value == "active" and 
                dep.source_story.status not in [UserStoryStatus.DONE, UserStoryStatus.CANCELLED]):
                return True
        return False
    
    @property
    def blocking_stories(self) -> List['UserStory']:
        """Get stories that this story is blocking"""
        blocked_stories = []
        for dep in self.outgoing_dependencies:
            if (dep.dependency_type.value == "blocks" and 
                dep.status.value == "active"):
                blocked_stories.append(dep.target_story)
        return blocked_stories
    
    @property
    def dependent_stories(self) -> List['UserStory']:
        """Get stories that this story depends on"""
        dependencies = []
        for dep in self.incoming_dependencies:
            if (dep.dependency_type.value in ["blocks", "depends_on"] and 
                dep.status.value == "active"):
                dependencies.append(dep.source_story)
        return dependencies
    
    @property
    def progress_percentage(self) -> float:
        """Calculate progress based on status"""
        status_progress = {
            UserStoryStatus.BACKLOG: 0.0,
            UserStoryStatus.READY: 10.0,
            UserStoryStatus.IN_PROGRESS: 50.0,
            UserStoryStatus.IN_REVIEW: 75.0,
            UserStoryStatus.TESTING: 90.0,
            UserStoryStatus.DONE: 100.0,
            UserStoryStatus.BLOCKED: 0.0,
            UserStoryStatus.CANCELLED: 0.0
        }
        return status_progress.get(self.status, 0.0)
    
    @property
    def is_overdue(self) -> bool:
        """Check if story is overdue (would need sprint/deadline info)"""
        # This would be implemented when Sprint model is added
        return False
    
    def add_dependency(self, target_story: 'UserStory', dependency_type: str, created_by_id: int, description: str = None):
        """Add a dependency to another story"""
        from .story_dependency import StoryDependency, DependencyType
        
        dependency = StoryDependency(
            source_story_id=self.id,
            target_story_id=target_story.id,
            dependency_type=DependencyType(dependency_type),
            description=description,
            created_by_id=created_by_id
        )
        return dependency
    
    def __repr__(self):
        return f"<UserStory(id={self.id}, title='{self.title}', status='{self.status}')>"