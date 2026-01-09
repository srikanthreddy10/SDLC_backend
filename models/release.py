"""
Release Model - Groups epics and user stories for release planning
Represents a software release containing multiple features/epics
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, Table
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
from typing import List

from ..database import Base

# Association table for many-to-many relationship between releases and epics
epic_releases = Table(
    'epic_releases',
    Base.metadata,
    Column('epic_id', Integer, ForeignKey('epics.id'), primary_key=True),
    Column('release_id', Integer, ForeignKey('releases.id'), primary_key=True)
)

# Association table for many-to-many relationship between releases and user stories
story_releases = Table(
    'story_releases',
    Base.metadata,
    Column('user_story_id', Integer, ForeignKey('user_stories.id'), primary_key=True),
    Column('release_id', Integer, ForeignKey('releases.id'), primary_key=True)
)

class Release(Base):
    __tablename__ = "releases"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    version = Column(String(50), nullable=False, unique=True)
    description = Column(Text)
    
    # Timeline
    planned_start_date = Column(DateTime, nullable=True)
    planned_end_date = Column(DateTime, nullable=True)
    actual_start_date = Column(DateTime, nullable=True)
    actual_end_date = Column(DateTime, nullable=True)
    
    # Status
    is_released = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    
    # Release Notes
    release_notes = Column(Text)
    
    # Ownership
    release_manager_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_by_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Metadata
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    epics = relationship("Epic", secondary=epic_releases, back_populates="releases")
    user_stories = relationship("UserStory", secondary=story_releases, back_populates="releases")
    release_manager = relationship("User", foreign_keys=[release_manager_id])
    created_by = relationship("User", foreign_keys=[created_by_id])
    
    @property
    def total_story_points(self) -> int:
        """Calculate total story points across all epics and stories"""
        epic_points = sum(epic.actual_story_points or epic.estimated_story_points or 0 for epic in self.epics)
        story_points = sum(story.story_points or 0 for story in self.user_stories if not story.epic_id)
        return epic_points + story_points
    
    @property
    def completed_story_points(self) -> int:
        """Calculate completed story points"""
        completed_points = 0
        
        # Points from completed stories in epics
        for epic in self.epics:
            completed_points += sum(
                story.story_points or 0 
                for story in epic.user_stories 
                if story.status == "completed"
            )
        
        # Points from standalone completed stories
        completed_points += sum(
            story.story_points or 0 
            for story in self.user_stories 
            if story.status == "completed" and not story.epic_id
        )
        
        return completed_points
    
    @property
    def progress_percentage(self) -> float:
        """Calculate release progress percentage"""
        total = self.total_story_points
        if total == 0:
            return 0.0
        return (self.completed_story_points / total) * 100
    
    @property
    def is_overdue(self) -> bool:
        """Check if release is overdue"""
        if not self.planned_end_date or self.is_released:
            return False
        return datetime.now() > self.planned_end_date
    
    def __repr__(self):
        return f"<Release(id={self.id}, name='{self.name}', version='{self.version}')>"