"""
Stakeholder Model - Represents different stakeholder types and their perspectives
Enables multi-stakeholder views and role-based story generation
"""

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum as SQLEnum, Table
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from enum import Enum
from datetime import datetime

from ..database import Base

class StakeholderRole(str, Enum):
    PRODUCT_OWNER = "product_owner"
    SCRUM_MASTER = "scrum_master"
    DEVELOPER = "developer"
    QA_ENGINEER = "qa_engineer"
    UI_UX_DESIGNER = "ui_ux_designer"
    BUSINESS_ANALYST = "business_analyst"
    ARCHITECT = "architect"
    DEVOPS_ENGINEER = "devops_engineer"
    CUSTOMER = "customer"
    END_USER = "end_user"
    STAKEHOLDER = "stakeholder"
    PROJECT_MANAGER = "project_manager"

class StakeholderType(str, Enum):
    INTERNAL = "internal"  # Team members, employees
    EXTERNAL = "external"  # Customers, partners
    EXECUTIVE = "executive"  # C-level, directors

# Association table for stakeholder-story relationships
stakeholder_stories = Table(
    'stakeholder_stories',
    Base.metadata,
    Column('stakeholder_id', Integer, ForeignKey('stakeholders.id'), primary_key=True),
    Column('user_story_id', Integer, ForeignKey('user_stories.id'), primary_key=True)
)

class Stakeholder(Base):
    __tablename__ = "stakeholders"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=True, index=True)
    
    # Role and Type
    role = Column(SQLEnum(StakeholderRole), nullable=False)
    stakeholder_type = Column(SQLEnum(StakeholderType), default=StakeholderType.INTERNAL, nullable=False)
    
    # Additional Information
    department = Column(String(100))
    title = Column(String(100))
    organization = Column(String(255))
    
    # Contact and preferences
    phone = Column(String(50))
    preferred_communication = Column(String(50))  # email, slack, teams, etc.
    
    # Context for story generation
    domain_expertise = Column(Text)  # Areas of expertise
    pain_points = Column(Text)  # Known challenges they face
    goals = Column(Text)  # What they want to achieve
    
    # User association (if they have a system account)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    
    # Status
    is_active = Column(String(10), default="active")  # active, inactive, archived
    
    # Metadata
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="stakeholder_profile")
    user_stories = relationship("UserStory", secondary=stakeholder_stories, back_populates="stakeholders")
    
    @property
    def display_name(self) -> str:
        """Get display name for UI"""
        if self.title and self.organization:
            return f"{self.name} - {self.title} at {self.organization}"
        elif self.title:
            return f"{self.name} - {self.title}"
        else:
            return self.name
    
    @property
    def role_display(self) -> str:
        """Get human-readable role name"""
        role_names = {
            StakeholderRole.PRODUCT_OWNER: "Product Owner",
            StakeholderRole.SCRUM_MASTER: "Scrum Master",
            StakeholderRole.DEVELOPER: "Developer",
            StakeholderRole.QA_ENGINEER: "QA Engineer",
            StakeholderRole.UI_UX_DESIGNER: "UI/UX Designer",
            StakeholderRole.BUSINESS_ANALYST: "Business Analyst",
            StakeholderRole.ARCHITECT: "Architect",
            StakeholderRole.DEVOPS_ENGINEER: "DevOps Engineer",
            StakeholderRole.CUSTOMER: "Customer",
            StakeholderRole.END_USER: "End User",
            StakeholderRole.STAKEHOLDER: "Stakeholder",
            StakeholderRole.PROJECT_MANAGER: "Project Manager"
        }
        return role_names.get(self.role, self.role.value)
    
    def get_story_perspective(self) -> str:
        """Get the perspective this stakeholder brings to user stories"""
        perspectives = {
            StakeholderRole.PRODUCT_OWNER: "business value and feature prioritization",
            StakeholderRole.SCRUM_MASTER: "process efficiency and team collaboration",
            StakeholderRole.DEVELOPER: "technical implementation and code quality",
            StakeholderRole.QA_ENGINEER: "testing, quality assurance, and bug prevention",
            StakeholderRole.UI_UX_DESIGNER: "user experience and interface design",
            StakeholderRole.BUSINESS_ANALYST: "requirements analysis and business processes",
            StakeholderRole.ARCHITECT: "system design and technical architecture",
            StakeholderRole.DEVOPS_ENGINEER: "deployment, infrastructure, and operations",
            StakeholderRole.CUSTOMER: "business needs and ROI",
            StakeholderRole.END_USER: "usability and day-to-day functionality",
            StakeholderRole.STAKEHOLDER: "strategic alignment and outcomes",
            StakeholderRole.PROJECT_MANAGER: "timeline, resources, and coordination"
        }
        return perspectives.get(self.role, "general perspective")
    
    def __repr__(self):
        return f"<Stakeholder(id={self.id}, name='{self.name}', role='{self.role}')>"