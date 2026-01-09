"""
Epic Model - Groups related user stories together
Represents a large body of work that can be broken down into multiple user stories
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, Float, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from enum import Enum
from datetime import datetime
from typing import List, Optional

from ..database import Base

class EpicStatus(str, Enum):
    PLANNING = "planning"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ON_HOLD = "on_hold"
    CANCELLED = "cancelled"

class EpicPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class Epic(Base):
    __tablename__ = "epics"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    description = Column(Text)
    
    # Status and Priority
    status = Column(SQLEnum(EpicStatus), default=EpicStatus.PLANNING, nullable=False)
    priority = Column(SQLEnum(EpicPriority), default=EpicPriority.MEDIUM, nullable=False)
    
    # Business Value and Effort
    business_value = Column(Integer, default=0)  # 1-100 scale
    estimated_story_points = Column(Integer, default=0)
    actual_story_points = Column(Integer, default=0)
    
    # Timeline
    start_date = Column(DateTime, nullable=True)
    target_end_date = Column(DateTime, nullable=True)
    actual_end_date = Column(DateTime, nullable=True)
    
    # Ownership
    product_owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Metadata
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    user_stories = relationship("UserStory", back_populates="epic", cascade="all, delete-orphan")
    product_owner = relationship("User", foreign_keys=[product_owner_id])
    created_by = relationship("User", foreign_keys=[created_by_id])
    releases = relationship("Release", secondary="epic_releases", back_populates="epics")
    
    @property
    def progress_percentage(self) -> float:
        """Calculate completion percentage based on user stories"""
        if not self.user_stories:
            return 0.0
        
        completed_stories = sum(1 for story in self.user_stories if story.status == "completed")
        return (completed_stories / len(self.user_stories)) * 100
    
    @property
    def total_stories(self) -> int:
        """Total number of user stories in this epic"""
        return len(self.user_stories)
    
    @property
    def completed_stories(self) -> int:
        """Number of completed user stories"""
        return sum(1 for story in self.user_stories if story.status == "completed")
    
    @property
    def in_progress_stories(self) -> int:
        """Number of in-progress user stories"""
        return sum(1 for story in self.user_stories if story.status == "in_progress")
    
    def __repr__(self):
        return f"<Epic(id={self.id}, title='{self.title}', status='{self.status}')>"