"""
Human Metrics API Routes
Endpoints for tracking human performance and comparing with AI metrics
"""

from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel

from core.database import get_db
from auth.fastapi_users_config import current_active_user
from core.models import User
from services.human_metrics_service import HumanMetricsService

router = APIRouter(prefix="/api/human-metrics", tags=["human-metrics"])


class StartActivityRequest(BaseModel):
    activity_type: str  # requirements, design, development, testing, deployment, maintenance
    task_name: str
    description: Optional[str] = None
    story_id: Optional[int] = None
    complexity_level: Optional[str] = None  # simple, medium, complex


class EndActivityRequest(BaseModel):
    quality_score: Optional[float] = None  # 1-100
    effort_level: Optional[str] = None  # low, medium, high
    tools_used: Optional[List[str]] = None
    interruptions: int = 0
    collaboration_time: float = 0.0  # minutes spent in meetings/collaboration


class AIComparisonRequest(BaseModel):
    task_type: str
    task_description: str
    human_time_minutes: float
    human_quality_score: Optional[float] = None
    ai_time_seconds: Optional[float] = None
    ai_quality_score: Optional[float] = None
    ai_model: Optional[str] = None
    ai_tokens: Optional[int] = None
    ai_cost: Optional[float] = None


class ActivityResponse(BaseModel):
    id: int
    activity_type: str
    task_name: str
    description: Optional[str]
    start_time: datetime
    end_time: Optional[datetime]
    duration_minutes: Optional[float]
    quality_score: Optional[float]
    effort_level: Optional[str]
    tools_used: Optional[List[str]]
    interruptions: int
    collaboration_time: float


class PhaseMetricsResponse(BaseModel):
    requirements: Dict[str, Any]
    design: Dict[str, Any]
    development: Dict[str, Any]
    testing: Dict[str, Any]
    deployment: Dict[str, Any]
    maintenance: Dict[str, Any]


class ComparisonSummaryResponse(BaseModel):
    total_comparisons: int
    ai_wins: int
    human_wins: int
    ties: int
    ai_win_percentage: float
    human_win_percentage: float
    avg_time_efficiency: float
    avg_quality_difference: float
    avg_cost_efficiency: float
    recommendations: List[str]


@router.post("/activities/start", response_model=ActivityResponse)
async def start_activity(
    request: StartActivityRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Start tracking a human activity"""
    try:
        service = HumanMetricsService(db)
        
        activity = service.start_activity(
            user_id=current_user.id,
            activity_type=request.activity_type,
            task_name=request.task_name,
            description=request.description,
            story_id=request.story_id,
            complexity_level=request.complexity_level
        )
        
        return ActivityResponse(
            id=activity.id,
            activity_type=activity.activity_type,
            task_name=activity.task_name,
            description=activity.description,
            start_time=activity.start_time,
            end_time=activity.end_time,
            duration_minutes=activity.duration_minutes,
            quality_score=activity.quality_score,
            effort_level=activity.effort_level,
            tools_used=activity.tools_used,
            interruptions=activity.interruptions,
            collaboration_time=activity.collaboration_time
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to start activity: {str(e)}")


@router.post("/activities/{activity_id}/end", response_model=ActivityResponse)
async def end_activity(
    activity_id: int,
    request: EndActivityRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """End tracking a human activity"""
    try:
        service = HumanMetricsService(db)
        
        activity = service.end_activity(
            activity_id=activity_id,
            quality_score=request.quality_score,
            effort_level=request.effort_level,
            tools_used=request.tools_used,
            interruptions=request.interruptions,
            collaboration_time=request.collaboration_time
        )
        
        return ActivityResponse(
            id=activity.id,
            activity_type=activity.activity_type,
            task_name=activity.task_name,
            description=activity.description,
            start_time=activity.start_time,
            end_time=activity.end_time,
            duration_minutes=activity.duration_minutes,
            quality_score=activity.quality_score,
            effort_level=activity.effort_level,
            tools_used=activity.tools_used,
            interruptions=activity.interruptions,
            collaboration_time=activity.collaboration_time
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to end activity: {str(e)}")


@router.get("/activities", response_model=List[ActivityResponse])
async def get_activities(
    days: int = Query(30, description="Number of days to look back"),
    activity_type: Optional[str] = Query(None, description="Filter by activity type"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get user's tracked activities"""
    try:
        service = HumanMetricsService(db)
        
        activities = service.get_user_activities(
            user_id=current_user.id,
            days=days,
            activity_type=activity_type
        )
        
        return [
            ActivityResponse(
                id=activity.id,
                activity_type=activity.activity_type,
                task_name=activity.task_name,
                description=activity.description,
                start_time=activity.start_time,
                end_time=activity.end_time,
                duration_minutes=activity.duration_minutes,
                quality_score=activity.quality_score,
                effort_level=activity.effort_level,
                tools_used=activity.tools_used,
                interruptions=activity.interruptions,
                collaboration_time=activity.collaboration_time
            )
            for activity in activities
        ]
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get activities: {str(e)}")


@router.get("/phase-metrics", response_model=PhaseMetricsResponse)
async def get_phase_metrics(
    days: int = Query(30, description="Number of days to analyze"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get human performance metrics for each SDLC phase"""
    try:
        service = HumanMetricsService(db)
        
        metrics = service.calculate_phase_metrics(
            user_id=current_user.id,
            days=days
        )
        
        return PhaseMetricsResponse(**metrics)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get phase metrics: {str(e)}")


@router.post("/compare-with-ai")
async def compare_with_ai(
    request: AIComparisonRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a comparison between human and AI performance"""
    try:
        service = HumanMetricsService(db)
        
        comparison = service.compare_with_ai(
            user_id=current_user.id,
            task_type=request.task_type,
            task_description=request.task_description,
            human_time_minutes=request.human_time_minutes,
            human_quality_score=request.human_quality_score,
            ai_time_seconds=request.ai_time_seconds,
            ai_quality_score=request.ai_quality_score,
            ai_model=request.ai_model,
            ai_tokens=request.ai_tokens,
            ai_cost=request.ai_cost
        )
        
        return {
            "id": comparison.id,
            "task_type": comparison.task_type,
            "task_description": comparison.task_description,
            "human_time_minutes": comparison.human_time_minutes,
            "human_quality_score": comparison.human_quality_score,
            "ai_time_seconds": comparison.ai_time_seconds,
            "ai_quality_score": comparison.ai_quality_score,
            "time_efficiency_ratio": comparison.time_efficiency_ratio,
            "quality_difference": comparison.quality_difference,
            "cost_efficiency_ratio": comparison.cost_efficiency_ratio,
            "overall_winner": comparison.overall_winner,
            "winner_reason": comparison.winner_reason,
            "created_at": comparison.created_at
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create comparison: {str(e)}")


@router.get("/comparison-summary", response_model=ComparisonSummaryResponse)
async def get_comparison_summary(
    days: int = Query(30, description="Number of days to analyze"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get summary of AI vs Human performance comparisons"""
    try:
        service = HumanMetricsService(db)
        
        summary = service.get_ai_human_comparison_summary(
            user_id=current_user.id,
            days=days
        )
        
        return ComparisonSummaryResponse(**summary)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get comparison summary: {str(e)}")


@router.get("/productivity-insights")
async def get_productivity_insights(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get AI-generated productivity insights"""
    try:
        service = HumanMetricsService(db)
        
        insights = service.get_productivity_insights(current_user.id)
        
        return {
            "insights": insights,
            "generated_at": datetime.utcnow().isoformat(),
            "user_id": current_user.id
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get productivity insights: {str(e)}")


@router.get("/dashboard")
async def get_human_metrics_dashboard(
    days: int = Query(30, description="Number of days to analyze"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get comprehensive human metrics dashboard data"""
    try:
        service = HumanMetricsService(db)
        
        # Get all metrics
        phase_metrics = service.calculate_phase_metrics(current_user.id, days)
        comparison_summary = service.get_ai_human_comparison_summary(current_user.id, days)
        insights = service.get_productivity_insights(current_user.id)
        recent_activities = service.get_user_activities(current_user.id, days=7)
        
        # Calculate summary statistics
        total_time_hours = sum(
            metrics.get('total_time_hours', 0) 
            for metrics in phase_metrics.values()
        )
        
        avg_quality = sum(
            metrics.get('avg_quality_score', 0) 
            for metrics in phase_metrics.values() 
            if metrics.get('avg_quality_score', 0) > 0
        ) / len([m for m in phase_metrics.values() if m.get('avg_quality_score', 0) > 0]) if any(m.get('avg_quality_score', 0) > 0 for m in phase_metrics.values()) else 0
        
        total_tasks = sum(
            metrics.get('task_count', 0) 
            for metrics in phase_metrics.values()
        )
        
        # Calculate productivity trends
        completed_activities = [a for a in recent_activities if a.duration_minutes and a.quality_score]
        productivity_trend = []
        
        if len(completed_activities) >= 7:
            # Group by day and calculate daily productivity
            daily_productivity = {}
            for activity in completed_activities:
                day = activity.start_time.date()
                if day not in daily_productivity:
                    daily_productivity[day] = []
                
                productivity = activity.quality_score / activity.duration_minutes * 60  # quality per hour
                daily_productivity[day].append(productivity)
            
            # Get last 7 days
            for i in range(6, -1, -1):
                day = (datetime.utcnow() - timedelta(days=i)).date()
                if day in daily_productivity:
                    avg_productivity = sum(daily_productivity[day]) / len(daily_productivity[day])
                    productivity_trend.append(round(avg_productivity, 2))
                else:
                    productivity_trend.append(0)
        
        return {
            "summary": {
                "total_time_hours": round(total_time_hours, 1),
                "avg_quality_score": round(avg_quality, 1),
                "total_tasks_completed": total_tasks,
                "active_days": len(set(a.start_time.date() for a in recent_activities)),
                "productivity_score": round(avg_quality * total_tasks / max(total_time_hours, 1), 1)
            },
            "phase_metrics": phase_metrics,
            "ai_comparison": comparison_summary,
            "productivity_insights": insights,
            "productivity_trend": productivity_trend,
            "recent_activities_count": len(recent_activities),
            "generated_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get dashboard data: {str(e)}")


@router.delete("/activities/{activity_id}")
async def delete_activity(
    activity_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a tracked activity"""
    try:
        from models.human_metrics import HumanActivity
        
        activity = db.query(HumanActivity).filter(
            HumanActivity.id == activity_id,
            HumanActivity.user_id == current_user.id
        ).first()
        
        if not activity:
            raise HTTPException(status_code=404, detail="Activity not found")
        
        db.delete(activity)
        db.commit()
        
        return {"message": "Activity deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete activity: {str(e)}")


@router.get("/export")
async def export_metrics(
    days: int = Query(90, description="Number of days to export"),
    format: str = Query("json", description="Export format: json or csv"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Export human metrics data"""
    try:
        service = HumanMetricsService(db)
        
        activities = service.get_user_activities(current_user.id, days)
        phase_metrics = service.calculate_phase_metrics(current_user.id, days)
        comparison_summary = service.get_ai_human_comparison_summary(current_user.id, days)
        
        export_data = {
            "export_date": datetime.utcnow().isoformat(),
            "user_id": current_user.id,
            "period_days": days,
            "activities": [
                {
                    "id": a.id,
                    "activity_type": a.activity_type,
                    "task_name": a.task_name,
                    "start_time": a.start_time.isoformat() if a.start_time else None,
                    "end_time": a.end_time.isoformat() if a.end_time else None,
                    "duration_minutes": a.duration_minutes,
                    "quality_score": a.quality_score,
                    "effort_level": a.effort_level,
                    "interruptions": a.interruptions,
                    "collaboration_time": a.collaboration_time
                }
                for a in activities
            ],
            "phase_metrics": phase_metrics,
            "ai_comparison_summary": comparison_summary
        }
        
        if format.lower() == "csv":
            # Convert to CSV format (simplified)
            import csv
            import io
            
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Write activities CSV
            writer.writerow([
                "ID", "Activity Type", "Task Name", "Start Time", "End Time", 
                "Duration (min)", "Quality Score", "Effort Level", "Interruptions", "Collaboration Time"
            ])
            
            for activity in export_data["activities"]:
                writer.writerow([
                    activity["id"],
                    activity["activity_type"],
                    activity["task_name"],
                    activity["start_time"],
                    activity["end_time"],
                    activity["duration_minutes"],
                    activity["quality_score"],
                    activity["effort_level"],
                    activity["interruptions"],
                    activity["collaboration_time"]
                ])
            
            return {
                "format": "csv",
                "data": output.getvalue(),
                "filename": f"human_metrics_{current_user.id}_{datetime.utcnow().strftime('%Y%m%d')}.csv"
            }
        
        return {
            "format": "json",
            "data": export_data,
            "filename": f"human_metrics_{current_user.id}_{datetime.utcnow().strftime('%Y%m%d')}.json"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to export metrics: {str(e)}")


@router.get("/health")
async def health_check():
    """Health check for human metrics service"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "human-metrics",
        "version": "1.0.0"
    }