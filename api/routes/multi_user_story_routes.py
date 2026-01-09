"""
Multi-User Story API Routes
Handles epic creation, dependency management, and stakeholder views
"""

from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel

from database import get_db
from services.epic_service import EpicService
from models.epic import Epic, EpicStatus, EpicPriority
from models.user_story import UserStory
from models.stakeholder import Stakeholder, StakeholderRole
from models.story_dependency import StoryDependency, DependencyType

router = APIRouter(prefix="/api/multi-user-stories", tags=["Multi-User Stories"])

# Pydantic Models for API
class EpicCreateRequest(BaseModel):
    title: str
    description: str
    priority: str = "medium"
    business_value: int = 50
    estimated_story_points: int = 0
    product_owner_id: Optional[int] = None
    start_date: Optional[str] = None
    target_end_date: Optional[str] = None

class MultiUserStoryGenerateRequest(BaseModel):
    requirement: str
    stakeholder_roles: Optional[List[str]] = None
    domain_context: Optional[str] = None
    created_by_id: int

class StoryDependencyRequest(BaseModel):
    source_story_id: int
    target_story_id: int
    dependency_type: str
    description: Optional[str] = None

class EpicResponse(BaseModel):
    id: int
    title: str
    description: str
    status: str
    priority: str
    business_value: int
    progress_percentage: float
    total_stories: int
    completed_stories: int
    estimated_story_points: int
    actual_story_points: int
    created_at: str
    
    class Config:
        from_attributes = True

class MultiUserStoryResponse(BaseModel):
    epic: EpicResponse
    user_stories: List[Dict[str, Any]]
    total_stories: int
    estimated_timeline: str
    key_stakeholders: List[str]

@router.post("/generate-epic", response_model=MultiUserStoryResponse)
async def generate_multi_user_story_epic(
    request: MultiUserStoryGenerateRequest,
    db: Session = Depends(get_db)
):
    """Generate an epic with multiple user stories from different stakeholder perspectives"""
    
    try:
        epic_service = EpicService(db)
        
        result = await epic_service.generate_epic_from_requirement(
            requirement=request.requirement,
            created_by_id=request.created_by_id,
            stakeholder_roles=request.stakeholder_roles,
            domain_context=request.domain_context
        )
        
        # Convert to response format
        epic_response = EpicResponse(
            id=result["epic"].id,
            title=result["epic"].title,
            description=result["epic"].description,
            status=result["epic"].status.value,
            priority=result["epic"].priority.value,
            business_value=result["epic"].business_value,
            progress_percentage=result["epic"].progress_percentage,
            total_stories=result["epic"].total_stories,
            completed_stories=result["epic"].completed_stories,
            estimated_story_points=result["epic"].estimated_story_points,
            actual_story_points=result["epic"].actual_story_points,
            created_at=result["epic"].created_at.isoformat()
        )
        
        # Convert user stories
        user_stories_data = []
        for story in result["user_stories"]:
            user_stories_data.append({
                "id": story.id,
                "title": story.title,
                "story": story.story,
                "status": story.status.value,
                "priority": story.priority.value,
                "story_points": story.story_points,
                "acceptance_criteria": story.acceptance_criteria,
                "created_at": story.created_at.isoformat()
            })
        
        return MultiUserStoryResponse(
            epic=epic_response,
            user_stories=user_stories_data,
            total_stories=result["total_stories"],
            estimated_timeline=result["estimated_timeline"],
            key_stakeholders=result["key_stakeholders"]
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate multi-user story epic: {str(e)}"
        )

@router.post("/epics", response_model=EpicResponse)
async def create_epic(
    request: EpicCreateRequest,
    created_by_id: int,
    db: Session = Depends(get_db)
):
    """Create a new epic manually"""
    
    try:
        epic_service = EpicService(db)
        
        epic = await epic_service.create_epic(
            title=request.title,
            description=request.description,
            created_by_id=created_by_id,
            priority=EpicPriority(request.priority),
            business_value=request.business_value,
            estimated_story_points=request.estimated_story_points,
            product_owner_id=request.product_owner_id
        )
        
        return EpicResponse(
            id=epic.id,
            title=epic.title,
            description=epic.description,
            status=epic.status.value,
            priority=epic.priority.value,
            business_value=epic.business_value,
            progress_percentage=epic.progress_percentage,
            total_stories=epic.total_stories,
            completed_stories=epic.completed_stories,
            estimated_story_points=epic.estimated_story_points,
            actual_story_points=epic.actual_story_points,
            created_at=epic.created_at.isoformat()
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create epic: {str(e)}"
        )

@router.get("/epics", response_model=List[EpicResponse])
async def get_user_epics(
    user_id: int,
    db: Session = Depends(get_db)
):
    """Get all epics for a user"""
    
    try:
        epic_service = EpicService(db)
        epics = await epic_service.get_epics_for_user(user_id)
        
        return [
            EpicResponse(
                id=epic.id,
                title=epic.title,
                description=epic.description,
                status=epic.status.value,
                priority=epic.priority.value,
                business_value=epic.business_value,
                progress_percentage=epic.progress_percentage,
                total_stories=epic.total_stories,
                completed_stories=epic.completed_stories,
                estimated_story_points=epic.estimated_story_points,
                actual_story_points=epic.actual_story_points,
                created_at=epic.created_at.isoformat()
            )
            for epic in epics
        ]
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get epics: {str(e)}"
        )

@router.get("/epics/{epic_id}", response_model=Dict[str, Any])
async def get_epic_details(
    epic_id: int,
    db: Session = Depends(get_db)
):
    """Get detailed epic information with user stories"""
    
    try:
        epic_service = EpicService(db)
        epic = await epic_service.get_epic_with_stories(epic_id)
        
        if not epic:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Epic not found"
            )
        
        # Get user stories with dependencies
        user_stories = []
        for story in epic.user_stories:
            story_data = {
                "id": story.id,
                "title": story.title,
                "story": story.story,
                "status": story.status.value,
                "priority": story.priority.value,
                "story_points": story.story_points,
                "acceptance_criteria": story.acceptance_criteria,
                "is_blocked": story.is_blocked,
                "dependencies": [
                    {
                        "id": dep.id,
                        "source_story_id": dep.source_story_id,
                        "dependency_type": dep.dependency_type.value,
                        "description": dep.description
                    }
                    for dep in story.incoming_dependencies
                ],
                "blocking": [
                    {
                        "id": dep.id,
                        "target_story_id": dep.target_story_id,
                        "dependency_type": dep.dependency_type.value,
                        "description": dep.description
                    }
                    for dep in story.outgoing_dependencies
                ],
                "created_at": story.created_at.isoformat()
            }
            user_stories.append(story_data)
        
        return {
            "epic": {
                "id": epic.id,
                "title": epic.title,
                "description": epic.description,
                "status": epic.status.value,
                "priority": epic.priority.value,
                "business_value": epic.business_value,
                "progress_percentage": epic.progress_percentage,
                "total_stories": epic.total_stories,
                "completed_stories": epic.completed_stories,
                "estimated_story_points": epic.estimated_story_points,
                "actual_story_points": epic.actual_story_points,
                "created_at": epic.created_at.isoformat()
            },
            "user_stories": user_stories,
            "dependencies_count": sum(len(story.incoming_dependencies) for story in epic.user_stories),
            "blocked_stories_count": sum(1 for story in epic.user_stories if story.is_blocked)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get epic details: {str(e)}"
        )

@router.post("/dependencies")
async def create_story_dependency(
    request: StoryDependencyRequest,
    created_by_id: int,
    db: Session = Depends(get_db)
):
    """Create a dependency between two user stories"""
    
    try:
        # Validate stories exist
        source_story = db.query(UserStory).filter(UserStory.id == request.source_story_id).first()
        target_story = db.query(UserStory).filter(UserStory.id == request.target_story_id).first()
        
        if not source_story or not target_story:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or both stories not found"
            )
        
        # Create dependency
        dependency = StoryDependency(
            source_story_id=request.source_story_id,
            target_story_id=request.target_story_id,
            dependency_type=DependencyType(request.dependency_type),
            description=request.description,
            created_by_id=created_by_id
        )
        
        db.add(dependency)
        db.commit()
        db.refresh(dependency)
        
        return {
            "id": dependency.id,
            "source_story_id": dependency.source_story_id,
            "target_story_id": dependency.target_story_id,
            "dependency_type": dependency.dependency_type.value,
            "description": dependency.description,
            "status": dependency.status.value,
            "created_at": dependency.created_at.isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create dependency: {str(e)}"
        )

@router.get("/stakeholder-perspectives")
async def get_stakeholder_perspectives():
    """Get available stakeholder roles and their perspectives"""
    
    perspectives = {
        "end_user": {
            "name": "End User",
            "description": "Focus on usability and day-to-day functionality",
            "perspective": "User experience and practical usage"
        },
        "product_owner": {
            "name": "Product Owner",
            "description": "Focus on business value and feature prioritization",
            "perspective": "Business value and strategic alignment"
        },
        "developer": {
            "name": "Developer",
            "description": "Focus on technical implementation and code quality",
            "perspective": "Technical feasibility and implementation"
        },
        "qa_engineer": {
            "name": "QA Engineer",
            "description": "Focus on testing, quality assurance, and bug prevention",
            "perspective": "Quality assurance and testing strategy"
        },
        "ui_ux_designer": {
            "name": "UI/UX Designer",
            "description": "Focus on user experience and interface design",
            "perspective": "User interface and experience design"
        },
        "business_analyst": {
            "name": "Business Analyst",
            "description": "Focus on requirements analysis and business processes",
            "perspective": "Business process and requirements analysis"
        },
        "scrum_master": {
            "name": "Scrum Master",
            "description": "Focus on process efficiency and team collaboration",
            "perspective": "Process improvement and team dynamics"
        },
        "stakeholder": {
            "name": "Stakeholder",
            "description": "Focus on strategic alignment and outcomes",
            "perspective": "Strategic business outcomes"
        }
    }
    
    return {
        "stakeholder_roles": perspectives,
        "recommended_combinations": [
            ["end_user", "product_owner", "developer", "qa_engineer"],
            ["end_user", "ui_ux_designer", "developer", "business_analyst"],
            ["product_owner", "scrum_master", "developer", "stakeholder"]
        ]
    }

@router.get("/dashboard-metrics")
async def get_multi_user_story_metrics(
    user_id: int,
    db: Session = Depends(get_db)
):
    """Get metrics for multi-user story dashboard"""
    
    try:
        # Get user's epics
        epics = db.query(Epic).filter(Epic.created_by_id == user_id).all()
        
        # Calculate metrics
        total_epics = len(epics)
        completed_epics = len([e for e in epics if e.status == EpicStatus.COMPLETED])
        in_progress_epics = len([e for e in epics if e.status == EpicStatus.IN_PROGRESS])
        
        total_stories = sum(e.total_stories for e in epics)
        completed_stories = sum(e.completed_stories for e in epics)
        
        # Get dependencies
        all_dependencies = db.query(StoryDependency).join(
            UserStory, StoryDependency.source_story_id == UserStory.id
        ).filter(UserStory.created_by_id == user_id).all()
        
        active_dependencies = len([d for d in all_dependencies if d.status.value == "active"])
        blocked_stories = len(set(d.target_story_id for d in all_dependencies 
                                if d.dependency_type.value == "blocks" and d.status.value == "active"))
        
        return {
            "epics": {
                "total": total_epics,
                "completed": completed_epics,
                "in_progress": in_progress_epics,
                "completion_rate": (completed_epics / total_epics * 100) if total_epics > 0 else 0
            },
            "user_stories": {
                "total": total_stories,
                "completed": completed_stories,
                "completion_rate": (completed_stories / total_stories * 100) if total_stories > 0 else 0
            },
            "dependencies": {
                "total": len(all_dependencies),
                "active": active_dependencies,
                "blocked_stories": blocked_stories
            },
            "avg_epic_progress": sum(e.progress_percentage for e in epics) / len(epics) if epics else 0
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get metrics: {str(e)}"
        )