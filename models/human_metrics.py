"""
Human Metrics Model
Tracks human time and performance metrics for comparison with AI metrics
"""

from sqlalchemy import Column, Integer, String, Float, DateTime, Text, Boolean, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
from typing import Dict, Any, Optional

from ..core.database import Base


class HumanActivity(Base):
    """Track human activities and time spent on SDLC tasks"""
    __tablename__ = "human_activities"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    activity_type = Column(String(50), nullable=False)  # requirements, design, development, testing, deployment, maintenance
    task_name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    
    # Time tracking
    start_time = Column(DateTime, nullable=False, default=datetime.utcnow)
    end_time = Column(DateTime, nullable=True)
    duration_minutes = Column(Float, nullable=True)  # Calculated duration in minutes
    
    # Quality metrics
    quality_score = Column(Float, nullable=True)  # Self-assessed or peer-reviewed quality (1-100)
    complexity_level = Column(String(20), nullable=True)  # simple, medium, complex
    effort_level = Column(String(20), nullable=True)  # low, medium, high
    
    # Context
    story_id = Column(Integer, ForeignKey("user_stories.id"), nullable=True)
    sprint_id = Column(String(50), nullable=True)
    
    # Metadata
    tools_used = Column(JSON, nullable=True)  # List of tools/technologies used
    interruptions = Column(Integer, default=0)  # Number of interruptions during task
    collaboration_time = Column(Float, default=0.0)  # Time spent in meetings/collaboration
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="human_activities")
    story = relationship("UserStory", back_populates="human_activities")


class HumanMetricsSummary(Base):
    """Aggregated human metrics for comparison with AI metrics"""
    __tablename__ = "human_metrics_summary"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Time period
    period_type = Column(String(20), nullable=False)  # daily, weekly, monthly, sprint
    period_start = Column(DateTime, nullable=False)
    period_end = Column(DateTime, nullable=False)
    
    # Phase-wise metrics
    requirements_time = Column(Float, default=0.0)  # Total time in minutes
    design_time = Column(Float, default=0.0)
    development_time = Column(Float, default=0.0)
    testing_time = Column(Float, default=0.0)
    deployment_time = Column(Float, default=0.0)
    maintenance_time = Column(Float, default=0.0)
    
    # Quality metrics
    avg_quality_score = Column(Float, nullable=True)
    total_tasks_completed = Column(Integer, default=0)
    high_quality_tasks = Column(Integer, default=0)  # Tasks with quality > 80
    
    # Productivity metrics
    total_active_time = Column(Float, default=0.0)  # Actual working time
    total_interruptions = Column(Integer, default=0)
    collaboration_percentage = Column(Float, default=0.0)  # % of time in collaboration
    
    # Comparison with AI
    ai_comparison_data = Column(JSON, nullable=True)  # Store AI vs Human comparison
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="human_metrics_summaries")


class AIHumanComparison(Base):
    """Direct comparison between AI and Human performance metrics"""
    __tablename__ = "ai_human_comparisons"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Task details
    task_type = Column(String(50), nullable=False)  # story_generation, requirements_analysis, etc.
    task_description = Column(Text, nullable=False)
    complexity_level = Column(String(20), nullable=False)
    
    # Human metrics
    human_time_minutes = Column(Float, nullable=False)
    human_quality_score = Column(Float, nullable=True)
    human_iterations = Column(Integer, default=1)
    human_tools_used = Column(JSON, nullable=True)
    
    # AI metrics
    ai_time_seconds = Column(Float, nullable=False)
    ai_quality_score = Column(Float, nullable=True)
    ai_model_used = Column(String(100), nullable=True)
    ai_tokens_used = Column(Integer, nullable=True)
    ai_cost_usd = Column(Float, nullable=True)
    
    # Comparison results
    time_efficiency_ratio = Column(Float, nullable=True)  # AI time / Human time
    quality_difference = Column(Float, nullable=True)  # AI quality - Human quality
    cost_per_minute_human = Column(Float, nullable=True)  # Estimated human cost per minute
    cost_efficiency_ratio = Column(Float, nullable=True)  # AI cost / Human cost
    
    # Winner determination
    overall_winner = Column(String(20), nullable=True)  # human, ai, tie
    winner_reason = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="ai_human_comparisons")


class ProductivityInsight(Base):
    """AI-generated insights about human productivity patterns"""
    __tablename__ = "productivity_insights"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Insight details
    insight_type = Column(String(50), nullable=False)  # time_pattern, quality_trend, efficiency_tip
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    
    # Supporting data
    confidence_score = Column(Float, nullable=False)  # 0-100
    data_points_analyzed = Column(Integer, nullable=False)
    time_period_days = Column(Integer, nullable=False)
    
    # Recommendations
    recommended_actions = Column(JSON, nullable=True)  # List of actionable recommendations
    expected_improvement = Column(String(100), nullable=True)  # Expected outcome
    
    # Status
    is_active = Column(Boolean, default=True)
    user_feedback = Column(String(20), nullable=True)  # helpful, not_helpful, implemented
    
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)  # When insight becomes stale
    
    # Relationships
    user = relationship("User", back_populates="productivity_insights")