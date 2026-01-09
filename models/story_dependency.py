"""
Story Dependency Model - Tracks dependencies between user stories
Enables dependency management and workflow orchestration
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum as SQLEnum, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from enum import Enum
from datetime import datetime

from ..database import Base

class DependencyType(str, Enum):
    BLOCKS = "blocks"  # Story A blocks Story B
    DEPENDS_ON = "depends_on"  # Story A depends on Story B
    RELATED = "related"  # Stories are related but not blocking
    DUPLICATE = "duplicate"  # Stories are duplicates

class DependencyStatus(str, Enum):
    ACTIVE = "active"
    RESOLVED = "resolved"
    INVALID = "invalid"

class StoryDependency(Base):
    __tablename__ = "story_dependencies"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # The two stories involved in the dependency
    source_story_id = Column(Integer, ForeignKey("user_stories.id"), nullable=False)
    target_story_id = Column(Integer, ForeignKey("user_stories.id"), nullable=False)
    
    # Type and status of dependency
    dependency_type = Column(SQLEnum(DependencyType), nullable=False)
    status = Column(SQLEnum(DependencyStatus), default=DependencyStatus.ACTIVE, nullable=False)
    
    # Additional context
    description = Column(Text)
    resolution_notes = Column(Text)
    
    # Ownership and tracking
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    resolved_by_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    source_story = relationship("UserStory", foreign_keys=[source_story_id], back_populates="outgoing_dependencies")
    target_story = relationship("UserStory", foreign_keys=[target_story_id], back_populates="incoming_dependencies")
    created_by = relationship("User", foreign_keys=[created_by_id])
    resolved_by = relationship("User", foreign_keys=[resolved_by_id])
    
    # Ensure we don't have duplicate dependencies
    __table_args__ = (
        UniqueConstraint('source_story_id', 'target_story_id', 'dependency_type', name='unique_story_dependency'),
    )
    
    def resolve(self, resolved_by_id: int, resolution_notes: str = None):
        """Mark dependency as resolved"""
        self.status = DependencyStatus.RESOLVED
        self.resolved_by_id = resolved_by_id
        self.resolved_at = func.now()
        if resolution_notes:
            self.resolution_notes = resolution_notes
    
    def __repr__(self):
        return f"<StoryDependency(id={self.id}, {self.source_story_id} {self.dependency_type} {self.target_story_id})>"