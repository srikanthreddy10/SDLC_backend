"""
Human Metrics Service
Tracks, analyzes, and compares human performance with AI metrics
"""

from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, desc
import statistics
import json

from ..models.human_metrics import (
    HumanActivity, 
    HumanMetricsSummary, 
    AIHumanComparison, 
    ProductivityInsight
)
from ..models.user import User
from ..models.user_story import UserStory
from ..services.llm.llm_metrics import LLMMetricsCollector


class HumanMetricsService:
    """Service for tracking and analyzing human performance metrics"""
    
    def __init__(self, db: Session):
        self.db = db
        self.llm_metrics = LLMMetricsCollector()
    
    def start_activity(
        self, 
        user_id: int, 
        activity_type: str, 
        task_name: str,
        description: Optional[str] = None,
        story_id: Optional[int] = None,
        complexity_level: Optional[str] = None
    ) -> HumanActivity:
        """Start tracking a human activity"""
        
        activity = HumanActivity(
            user_id=user_id,
            activity_type=activity_type,
            task_name=task_name,
            description=description,
            story_id=story_id,
            complexity_level=complexity_level,
            start_time=datetime.utcnow()
        )
        
        self.db.add(activity)
        self.db.commit()
        self.db.refresh(activity)
        
        return activity
    
    def end_activity(
        self, 
        activity_id: int, 
        quality_score: Optional[float] = None,
        effort_level: Optional[str] = None,
        tools_used: Optional[List[str]] = None,
        interruptions: int = 0,
        collaboration_time: float = 0.0
    ) -> HumanActivity:
        """End tracking a human activity and calculate metrics"""
        
        activity = self.db.query(HumanActivity).filter(
            HumanActivity.id == activity_id
        ).first()
        
        if not activity:
            raise ValueError(f"Activity {activity_id} not found")
        
        if activity.end_time:
            raise ValueError(f"Activity {activity_id} already ended")
        
        end_time = datetime.utcnow()
        duration = (end_time - activity.start_time).total_seconds() / 60  # minutes
        
        activity.end_time = end_time
        activity.duration_minutes = duration
        activity.quality_score = quality_score
        activity.effort_level = effort_level
        activity.tools_used = tools_used
        activity.interruptions = interruptions
        activity.collaboration_time = collaboration_time
        
        self.db.commit()
        self.db.refresh(activity)
        
        # Update summary metrics
        self._update_summary_metrics(activity.user_id)
        
        return activity
    
    def get_user_activities(
        self, 
        user_id: int, 
        days: int = 30,
        activity_type: Optional[str] = None
    ) -> List[HumanActivity]:
        """Get user activities for a time period"""
        
        start_date = datetime.utcnow() - timedelta(days=days)
        
        query = self.db.query(HumanActivity).filter(
            and_(
                HumanActivity.user_id == user_id,
                HumanActivity.start_time >= start_date
            )
        )
        
        if activity_type:
            query = query.filter(HumanActivity.activity_type == activity_type)
        
        return query.order_by(desc(HumanActivity.start_time)).all()
    
    def calculate_phase_metrics(self, user_id: int, days: int = 30) -> Dict[str, Any]:
        """Calculate human metrics for each SDLC phase"""
        
        activities = self.get_user_activities(user_id, days)
        
        phase_metrics = {}
        phases = ['requirements', 'design', 'development', 'testing', 'deployment', 'maintenance']
        
        for phase in phases:
            phase_activities = [a for a in activities if a.activity_type == phase and a.duration_minutes]
            
            if not phase_activities:
                phase_metrics[phase] = {
                    'total_time_hours': 0,
                    'avg_time_per_task': 0,
                    'task_count': 0,
                    'avg_quality_score': 0,
                    'productivity_score': 0
                }
                continue
            
            total_time = sum(a.duration_minutes for a in phase_activities)
            avg_time = total_time / len(phase_activities)
            
            quality_scores = [a.quality_score for a in phase_activities if a.quality_score]
            avg_quality = statistics.mean(quality_scores) if quality_scores else 0
            
            # Calculate productivity score (quality / time ratio)
            productivity = (avg_quality / avg_time * 60) if avg_time > 0 else 0  # quality per hour
            
            phase_metrics[phase] = {
                'total_time_hours': round(total_time / 60, 2),
                'avg_time_per_task': round(avg_time, 1),
                'task_count': len(phase_activities),
                'avg_quality_score': round(avg_quality, 1),
                'productivity_score': round(productivity, 2),
                'interruptions_per_task': round(
                    sum(a.interruptions for a in phase_activities) / len(phase_activities), 1
                ),
                'collaboration_percentage': round(
                    sum(a.collaboration_time for a in phase_activities) / total_time * 100, 1
                ) if total_time > 0 else 0
            }
        
        return phase_metrics
    
    def compare_with_ai(
        self, 
        user_id: int, 
        task_type: str,
        task_description: str,
        human_time_minutes: float,
        human_quality_score: Optional[float] = None,
        ai_time_seconds: Optional[float] = None,
        ai_quality_score: Optional[float] = None,
        ai_model: Optional[str] = None,
        ai_tokens: Optional[int] = None,
        ai_cost: Optional[float] = None
    ) -> AIHumanComparison:
        """Create a comparison between human and AI performance"""
        
        # Get AI metrics if not provided
        if ai_time_seconds is None:
            ai_metrics = self.llm_metrics.get_summary()
            ai_time_seconds = ai_metrics.get('avg_response_time', 5.0)
        
        # Calculate efficiency ratios
        time_efficiency = (ai_time_seconds / 60) / human_time_minutes if human_time_minutes > 0 else 0
        quality_difference = (ai_quality_score or 0) - (human_quality_score or 0)
        
        # Estimate human cost (assuming $50/hour average)
        human_cost = (human_time_minutes / 60) * 50
        cost_efficiency = (ai_cost or 0.1) / human_cost if human_cost > 0 else 0
        
        # Determine winner
        winner, reason = self._determine_winner(
            time_efficiency, quality_difference, cost_efficiency
        )
        
        comparison = AIHumanComparison(
            user_id=user_id,
            task_type=task_type,
            task_description=task_description,
            human_time_minutes=human_time_minutes,
            human_quality_score=human_quality_score,
            ai_time_seconds=ai_time_seconds,
            ai_quality_score=ai_quality_score,
            ai_model_used=ai_model,
            ai_tokens_used=ai_tokens,
            ai_cost_usd=ai_cost,
            time_efficiency_ratio=time_efficiency,
            quality_difference=quality_difference,
            cost_per_minute_human=human_cost / human_time_minutes if human_time_minutes > 0 else 0,
            cost_efficiency_ratio=cost_efficiency,
            overall_winner=winner,
            winner_reason=reason
        )
        
        self.db.add(comparison)
        self.db.commit()
        self.db.refresh(comparison)
        
        return comparison
    
    def get_productivity_insights(self, user_id: int) -> List[Dict[str, Any]]:
        """Generate AI-powered productivity insights for the user"""
        
        activities = self.get_user_activities(user_id, days=30)
        
        if len(activities) < 5:
            return [{
                'type': 'insufficient_data',
                'title': 'Need More Data',
                'description': 'Track more activities to get personalized insights',
                'confidence': 100
            }]
        
        insights = []
        
        # Time pattern analysis
        time_insight = self._analyze_time_patterns(activities)
        if time_insight:
            insights.append(time_insight)
        
        # Quality trend analysis
        quality_insight = self._analyze_quality_trends(activities)
        if quality_insight:
            insights.append(quality_insight)
        
        # Interruption analysis
        interruption_insight = self._analyze_interruptions(activities)
        if interruption_insight:
            insights.append(interruption_insight)
        
        # Phase efficiency analysis
        efficiency_insight = self._analyze_phase_efficiency(activities)
        if efficiency_insight:
            insights.append(efficiency_insight)
        
        return insights
    
    def get_ai_human_comparison_summary(self, user_id: int, days: int = 30) -> Dict[str, Any]:
        """Get summary of AI vs Human performance comparisons"""
        
        start_date = datetime.utcnow() - timedelta(days=days)
        
        comparisons = self.db.query(AIHumanComparison).filter(
            and_(
                AIHumanComparison.user_id == user_id,
                AIHumanComparison.created_at >= start_date
            )
        ).all()
        
        if not comparisons:
            return {
                'total_comparisons': 0,
                'ai_wins': 0,
                'human_wins': 0,
                'ties': 0,
                'avg_time_efficiency': 0,
                'avg_quality_difference': 0,
                'avg_cost_efficiency': 0,
                'recommendations': ['Start tracking activities to see AI vs Human comparisons']
            }
        
        ai_wins = len([c for c in comparisons if c.overall_winner == 'ai'])
        human_wins = len([c for c in comparisons if c.overall_winner == 'human'])
        ties = len([c for c in comparisons if c.overall_winner == 'tie'])
        
        time_efficiencies = [c.time_efficiency_ratio for c in comparisons if c.time_efficiency_ratio]
        quality_diffs = [c.quality_difference for c in comparisons if c.quality_difference]
        cost_efficiencies = [c.cost_efficiency_ratio for c in comparisons if c.cost_efficiency_ratio]
        
        return {
            'total_comparisons': len(comparisons),
            'ai_wins': ai_wins,
            'human_wins': human_wins,
            'ties': ties,
            'ai_win_percentage': round(ai_wins / len(comparisons) * 100, 1),
            'human_win_percentage': round(human_wins / len(comparisons) * 100, 1),
            'avg_time_efficiency': round(statistics.mean(time_efficiencies), 3) if time_efficiencies else 0,
            'avg_quality_difference': round(statistics.mean(quality_diffs), 1) if quality_diffs else 0,
            'avg_cost_efficiency': round(statistics.mean(cost_efficiencies), 3) if cost_efficiencies else 0,
            'recommendations': self._generate_comparison_recommendations(comparisons)
        }
    
    def _update_summary_metrics(self, user_id: int):
        """Update aggregated metrics for the user"""
        
        # Get current week's activities
        week_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        week_start = week_start - timedelta(days=week_start.weekday())
        week_end = week_start + timedelta(days=7)
        
        activities = self.db.query(HumanActivity).filter(
            and_(
                HumanActivity.user_id == user_id,
                HumanActivity.start_time >= week_start,
                HumanActivity.start_time < week_end,
                HumanActivity.duration_minutes.isnot(None)
            )
        ).all()
        
        if not activities:
            return
        
        # Calculate phase times
        phase_times = {}
        phases = ['requirements', 'design', 'development', 'testing', 'deployment', 'maintenance']
        
        for phase in phases:
            phase_activities = [a for a in activities if a.activity_type == phase]
            phase_times[f'{phase}_time'] = sum(a.duration_minutes for a in phase_activities)
        
        # Calculate quality metrics
        quality_scores = [a.quality_score for a in activities if a.quality_score]
        avg_quality = statistics.mean(quality_scores) if quality_scores else None
        high_quality_count = len([q for q in quality_scores if q > 80])
        
        # Check if summary exists
        existing_summary = self.db.query(HumanMetricsSummary).filter(
            and_(
                HumanMetricsSummary.user_id == user_id,
                HumanMetricsSummary.period_start == week_start,
                HumanMetricsSummary.period_type == 'weekly'
            )
        ).first()
        
        if existing_summary:
            # Update existing
            for phase in phases:
                setattr(existing_summary, f'{phase}_time', phase_times.get(f'{phase}_time', 0))
            
            existing_summary.avg_quality_score = avg_quality
            existing_summary.total_tasks_completed = len(activities)
            existing_summary.high_quality_tasks = high_quality_count
            existing_summary.total_active_time = sum(a.duration_minutes for a in activities)
            existing_summary.total_interruptions = sum(a.interruptions for a in activities)
            existing_summary.updated_at = datetime.utcnow()
        else:
            # Create new summary
            summary = HumanMetricsSummary(
                user_id=user_id,
                period_type='weekly',
                period_start=week_start,
                period_end=week_end,
                avg_quality_score=avg_quality,
                total_tasks_completed=len(activities),
                high_quality_tasks=high_quality_count,
                total_active_time=sum(a.duration_minutes for a in activities),
                total_interruptions=sum(a.interruptions for a in activities),
                **phase_times
            )
            self.db.add(summary)
        
        self.db.commit()
    
    def _determine_winner(
        self, 
        time_efficiency: float, 
        quality_difference: float, 
        cost_efficiency: float
    ) -> Tuple[str, str]:
        """Determine winner between AI and Human based on metrics"""
        
        ai_score = 0
        human_score = 0
        
        # Time efficiency (AI faster = +1 for AI)
        if time_efficiency < 0.1:  # AI is 10x faster
            ai_score += 2
        elif time_efficiency < 0.5:  # AI is 2x faster
            ai_score += 1
        elif time_efficiency > 2:  # Human is 2x faster
            human_score += 1
        
        # Quality difference (positive = AI better)
        if quality_difference > 10:
            ai_score += 2
        elif quality_difference > 5:
            ai_score += 1
        elif quality_difference < -10:
            human_score += 2
        elif quality_difference < -5:
            human_score += 1
        
        # Cost efficiency (AI cheaper = +1 for AI)
        if cost_efficiency < 0.1:
            ai_score += 1
        elif cost_efficiency > 2:
            human_score += 1
        
        if ai_score > human_score:
            return 'ai', f'AI wins with {ai_score} vs {human_score} points (time: {time_efficiency:.2f}x, quality: {quality_difference:+.1f}, cost: {cost_efficiency:.2f}x)'
        elif human_score > ai_score:
            return 'human', f'Human wins with {human_score} vs {ai_score} points (time: {time_efficiency:.2f}x, quality: {quality_difference:+.1f}, cost: {cost_efficiency:.2f}x)'
        else:
            return 'tie', f'Tie with {ai_score} vs {human_score} points (time: {time_efficiency:.2f}x, quality: {quality_difference:+.1f}, cost: {cost_efficiency:.2f}x)'
    
    def _analyze_time_patterns(self, activities: List[HumanActivity]) -> Optional[Dict[str, Any]]:
        """Analyze time patterns in user activities"""
        
        if len(activities) < 10:
            return None
        
        # Group by hour of day
        hour_productivity = {}
        for activity in activities:
            if not activity.duration_minutes or not activity.quality_score:
                continue
            
            hour = activity.start_time.hour
            productivity = activity.quality_score / activity.duration_minutes * 60  # quality per hour
            
            if hour not in hour_productivity:
                hour_productivity[hour] = []
            hour_productivity[hour].append(productivity)
        
        # Find best and worst hours
        hour_averages = {
            hour: statistics.mean(scores) 
            for hour, scores in hour_productivity.items() 
            if len(scores) >= 2
        }
        
        if not hour_averages:
            return None
        
        best_hour = max(hour_averages, key=hour_averages.get)
        worst_hour = min(hour_averages, key=hour_averages.get)
        
        return {
            'type': 'time_pattern',
            'title': f'Peak Productivity at {best_hour}:00',
            'description': f'You are most productive at {best_hour}:00 and least productive at {worst_hour}:00',
            'confidence': 85,
            'recommendations': [
                f'Schedule complex tasks around {best_hour}:00',
                f'Use {worst_hour}:00 for routine or administrative tasks',
                'Track energy levels throughout the day'
            ]
        }
    
    def _analyze_quality_trends(self, activities: List[HumanActivity]) -> Optional[Dict[str, Any]]:
        """Analyze quality trends over time"""
        
        quality_activities = [a for a in activities if a.quality_score and a.duration_minutes]
        
        if len(quality_activities) < 10:
            return None
        
        # Sort by date and calculate trend
        quality_activities.sort(key=lambda x: x.start_time)
        recent_quality = statistics.mean([a.quality_score for a in quality_activities[-5:]])
        older_quality = statistics.mean([a.quality_score for a in quality_activities[:5]])
        
        trend = recent_quality - older_quality
        
        if abs(trend) < 5:
            return None
        
        if trend > 0:
            return {
                'type': 'quality_trend',
                'title': 'Quality Improving',
                'description': f'Your work quality has improved by {trend:.1f} points recently',
                'confidence': 80,
                'recommendations': [
                    'Continue current practices that are improving quality',
                    'Document what techniques are working well',
                    'Share insights with team members'
                ]
            }
        else:
            return {
                'type': 'quality_trend',
                'title': 'Quality Declining',
                'description': f'Your work quality has decreased by {abs(trend):.1f} points recently',
                'confidence': 80,
                'recommendations': [
                    'Take breaks to avoid burnout',
                    'Review and refine your processes',
                    'Consider pair programming or code reviews',
                    'Check if workload is too high'
                ]
            }
    
    def _analyze_interruptions(self, activities: List[HumanActivity]) -> Optional[Dict[str, Any]]:
        """Analyze interruption patterns"""
        
        activities_with_interruptions = [a for a in activities if a.interruptions > 0]
        
        if len(activities_with_interruptions) < 5:
            return None
        
        avg_interruptions = statistics.mean([a.interruptions for a in activities_with_interruptions])
        
        if avg_interruptions < 2:
            return None
        
        return {
            'type': 'interruption_analysis',
            'title': 'High Interruption Rate',
            'description': f'You average {avg_interruptions:.1f} interruptions per task',
            'confidence': 90,
            'recommendations': [
                'Block focused work time in your calendar',
                'Use "Do Not Disturb" modes during deep work',
                'Communicate your focus hours to team members',
                'Consider working from a quieter location'
            ]
        }
    
    def _analyze_phase_efficiency(self, activities: List[HumanActivity]) -> Optional[Dict[str, Any]]:
        """Analyze efficiency across SDLC phases"""
        
        phase_efficiency = {}
        phases = ['requirements', 'design', 'development', 'testing', 'deployment', 'maintenance']
        
        for phase in phases:
            phase_activities = [
                a for a in activities 
                if a.activity_type == phase and a.duration_minutes and a.quality_score
            ]
            
            if len(phase_activities) >= 3:
                efficiency = statistics.mean([
                    a.quality_score / a.duration_minutes * 60 
                    for a in phase_activities
                ])
                phase_efficiency[phase] = efficiency
        
        if len(phase_efficiency) < 2:
            return None
        
        best_phase = max(phase_efficiency, key=phase_efficiency.get)
        worst_phase = min(phase_efficiency, key=phase_efficiency.get)
        
        return {
            'type': 'phase_efficiency',
            'title': f'Strongest in {best_phase.title()}',
            'description': f'You are most efficient in {best_phase} and could improve in {worst_phase}',
            'confidence': 75,
            'recommendations': [
                f'Apply {best_phase} techniques to other phases',
                f'Seek training or mentoring for {worst_phase}',
                f'Allocate more time for {worst_phase} tasks initially'
            ]
        }
    
    def _generate_comparison_recommendations(self, comparisons: List[AIHumanComparison]) -> List[str]:
        """Generate recommendations based on AI vs Human comparisons"""
        
        recommendations = []
        
        ai_wins = len([c for c in comparisons if c.overall_winner == 'ai'])
        human_wins = len([c for c in comparisons if c.overall_winner == 'human'])
        
        if ai_wins > human_wins * 2:
            recommendations.extend([
                'Consider using AI for more routine tasks',
                'Focus human effort on creative and strategic work',
                'Develop AI prompting skills to improve efficiency'
            ])
        elif human_wins > ai_wins * 2:
            recommendations.extend([
                'Your human expertise is valuable - continue leveraging it',
                'Consider training AI models on your successful approaches',
                'Document your processes for knowledge sharing'
            ])
        else:
            recommendations.extend([
                'Use AI and human skills complementarily',
                'Let AI handle speed-focused tasks',
                'Apply human judgment for quality-critical work'
            ])
        
        # Quality-based recommendations
        quality_diffs = [c.quality_difference for c in comparisons if c.quality_difference]
        if quality_diffs:
            avg_quality_diff = statistics.mean(quality_diffs)
            if avg_quality_diff > 5:
                recommendations.append('AI is producing higher quality - learn from AI outputs')
            elif avg_quality_diff < -5:
                recommendations.append('Your quality exceeds AI - consider mentoring others')
        
        return recommendations[:5]  # Limit to top 5 recommendations