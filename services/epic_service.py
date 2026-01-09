"""
Epic Service - Manages epic creation, user story grouping, and epic-level operations
"""

from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, desc
from datetime import datetime, timedelta

from ..models.epic import Epic, EpicStatus, EpicPriority
from ..models.user_story import UserStory, UserStoryStatus
from ..models.stakeholder import Stakeholder
from ..database import get_db

class EpicService:
    def __init__(self, db: Session = None):
        self.db = db or next(get_db())
    
    async def create_epic(
        self,
        title: str,
        description: str,
        created_by_id: int,
        priority: EpicPriority = EpicPriority.MEDIUM,
        business_value: int = 50,
        estimated_story_points: int = 0,
        product_owner_id: Optional[int] = None,
        start_date: Optional[datetime] = None,
        target_end_date: Optional[datetime] = None
    ) -> Epic:
        """Create a new epic"""
        
        epic = Epic(
            title=title,
            description=description,
            priority=priority,
            business_value=business_value,
            estimated_story_points=estimated_story_points,
            created_by_id=created_by_id,
            product_owner_id=product_owner_id,
            start_date=start_date,
            target_end_date=target_end_date
        )
        
        self.db.add(epic)
        self.db.commit()
        self.db.refresh(epic)
        
        return epic
    
    async def generate_epic_from_requirement(
        self,
        requirement: str,
        created_by_id: int,
        stakeholder_roles: List[str] = None,
        domain_context: str = None
    ) -> Dict[str, Any]:
        """Generate an epic with multiple user stories from a high-level requirement"""
        
        # This would use AI to break down a complex requirement into:
        # 1. Epic title and description
        # 2. Multiple user stories from different stakeholder perspectives
        # 3. Dependencies between stories
        # 4. Acceptance criteria for the epic
        
        # For now, let's create a structured approach
        epic_data = await self._analyze_requirement_for_epic(requirement, stakeholder_roles, domain_context)
        
        # Create the epic
        epic = await self.create_epic(
            title=epic_data["title"],
            description=epic_data["description"],
            created_by_id=created_by_id,
            priority=EpicPriority(epic_data.get("priority", "medium")),
            business_value=epic_data.get("business_value", 50),
            estimated_story_points=epic_data.get("estimated_points", 0)
        )
        
        # Create user stories for different stakeholders
        stories = []
        for story_data in epic_data["user_stories"]:
            story = await self._create_story_for_epic(epic.id, story_data, created_by_id)
            stories.append(story)
        
        # Create dependencies if specified
        if epic_data.get("dependencies"):
            await self._create_story_dependencies(stories, epic_data["dependencies"])
        
        return {
            "epic": epic,
            "user_stories": stories,
            "total_stories": len(stories),
            "estimated_timeline": epic_data.get("estimated_timeline"),
            "key_stakeholders": epic_data.get("stakeholders", [])
        }
    
    async def _analyze_requirement_for_epic(
        self, 
        requirement: str, 
        stakeholder_roles: List[str] = None,
        domain_context: str = None
    ) -> Dict[str, Any]:
        """Analyze requirement and generate epic structure with multiple user stories"""
        
        # Default stakeholder roles if not provided
        if not stakeholder_roles:
            stakeholder_roles = [
                "end_user", "product_owner", "developer", 
                "qa_engineer", "ui_ux_designer", "business_analyst"
            ]
        
        # This would typically use AI/LLM to analyze the requirement
        # For now, let's create a structured template
        
        # Extract key components from requirement
        epic_title = self._extract_epic_title(requirement)
        epic_description = self._extract_epic_description(requirement)
        
        # Generate user stories for each stakeholder perspective
        user_stories = []
        for role in stakeholder_roles:
            story = self._generate_story_for_stakeholder(requirement, role, domain_context)
            if story:
                user_stories.append(story)
        
        return {
            "title": epic_title,
            "description": epic_description,
            "priority": self._determine_priority(requirement),
            "business_value": self._estimate_business_value(requirement),
            "estimated_points": len(user_stories) * 5,  # Rough estimate
            "user_stories": user_stories,
            "stakeholders": stakeholder_roles,
            "estimated_timeline": f"{len(user_stories) * 2}-{len(user_stories) * 3} weeks",
            "dependencies": self._identify_story_dependencies(user_stories)
        }
    
    def _extract_epic_title(self, requirement: str) -> str:
        """Extract epic title from requirement"""
        # Simple extraction - in production, this would use NLP
        words = requirement.split()[:8]  # First 8 words
        title = " ".join(words)
        if len(requirement.split()) > 8:
            title += "..."
        return title.title()
    
    def _extract_epic_description(self, requirement: str) -> str:
        """Extract epic description from requirement"""
        return f"Epic to address: {requirement}\n\nThis epic encompasses multiple user stories to deliver comprehensive functionality across different stakeholder perspectives."
    
    def _determine_priority(self, requirement: str) -> str:
        """Determine epic priority based on requirement content"""
        high_priority_keywords = ["urgent", "critical", "asap", "immediately", "security", "compliance"]
        medium_priority_keywords = ["important", "needed", "required", "should"]
        
        req_lower = requirement.lower()
        
        if any(keyword in req_lower for keyword in high_priority_keywords):
            return "high"
        elif any(keyword in req_lower for keyword in medium_priority_keywords):
            return "medium"
        else:
            return "low"
    
    def _estimate_business_value(self, requirement: str) -> int:
        """Estimate business value (1-100) based on requirement"""
        value_keywords = {
            "revenue": 90, "profit": 90, "customer": 80, "user": 70,
            "efficiency": 60, "cost": 70, "time": 60, "quality": 65,
            "compliance": 85, "security": 85, "performance": 60
        }
        
        req_lower = requirement.lower()
        max_value = 50  # Default
        
        for keyword, value in value_keywords.items():
            if keyword in req_lower:
                max_value = max(max_value, value)
        
        return max_value
    
    def _generate_story_for_stakeholder(
        self, 
        requirement: str, 
        stakeholder_role: str, 
        domain_context: str = None
    ) -> Dict[str, Any]:
        """Generate a user story from a specific stakeholder perspective"""
        
        # Stakeholder perspective templates
        perspectives = {
            "end_user": "As an end user, I want to {functionality} so that I can {benefit}",
            "product_owner": "As a product owner, I want to {functionality} so that we can {business_value}",
            "developer": "As a developer, I want to {functionality} so that I can {technical_benefit}",
            "qa_engineer": "As a QA engineer, I want to {functionality} so that I can {quality_benefit}",
            "ui_ux_designer": "As a UI/UX designer, I want to {functionality} so that users can {user_experience}",
            "business_analyst": "As a business analyst, I want to {functionality} so that we can {process_improvement}",
            "scrum_master": "As a scrum master, I want to {functionality} so that the team can {team_benefit}",
            "stakeholder": "As a stakeholder, I want to {functionality} so that we can {strategic_benefit}"
        }
        
        if stakeholder_role not in perspectives:
            return None
        
        # Extract functionality and benefits based on stakeholder perspective
        story_components = self._extract_story_components(requirement, stakeholder_role)
        
        story_template = perspectives[stakeholder_role]
        story_text = story_template.format(**story_components)
        
        return {
            "title": f"{stakeholder_role.replace('_', ' ').title()} - {story_components.get('title', 'Feature')}",
            "story": story_text,
            "stakeholder_role": stakeholder_role,
            "acceptance_criteria": story_components.get("acceptance_criteria", []),
            "story_points": story_components.get("story_points", 3),
            "priority": story_components.get("priority", "medium")
        }
    
    def _extract_story_components(self, requirement: str, stakeholder_role: str) -> Dict[str, Any]:
        """Extract story components based on stakeholder perspective"""
        
        # This would use AI/NLP in production
        # For now, create reasonable defaults based on role
        
        base_functionality = requirement.lower().replace("i want to", "").replace("we need to", "").strip()
        
        role_mappings = {
            "end_user": {
                "functionality": f"use {base_functionality}",
                "benefit": "accomplish my goals efficiently",
                "title": "User Interface",
                "story_points": 5,
                "acceptance_criteria": [
                    "User can access the functionality",
                    "Interface is intuitive and user-friendly",
                    "User receives appropriate feedback"
                ]
            },
            "product_owner": {
                "functionality": f"deliver {base_functionality}",
                "business_value": "increase customer satisfaction and business value",
                "title": "Business Value",
                "story_points": 3,
                "acceptance_criteria": [
                    "Feature aligns with business objectives",
                    "Success metrics are defined and trackable",
                    "ROI is measurable"
                ]
            },
            "developer": {
                "functionality": f"implement {base_functionality}",
                "technical_benefit": "maintain code quality and system reliability",
                "title": "Technical Implementation",
                "story_points": 8,
                "acceptance_criteria": [
                    "Code follows established patterns and standards",
                    "Implementation is scalable and maintainable",
                    "Appropriate tests are included"
                ]
            },
            "qa_engineer": {
                "functionality": f"test {base_functionality}",
                "quality_benefit": "ensure the feature works correctly and reliably",
                "title": "Quality Assurance",
                "story_points": 5,
                "acceptance_criteria": [
                    "Test cases cover all scenarios",
                    "Automated tests are implemented where appropriate",
                    "Quality gates are met"
                ]
            },
            "ui_ux_designer": {
                "functionality": f"design {base_functionality}",
                "user_experience": "have an intuitive and enjoyable experience",
                "title": "User Experience",
                "story_points": 5,
                "acceptance_criteria": [
                    "Design follows UX best practices",
                    "User flows are optimized",
                    "Accessibility requirements are met"
                ]
            }
        }
        
        return role_mappings.get(stakeholder_role, {
            "functionality": base_functionality,
            "benefit": "achieve the desired outcome",
            "title": "General Feature",
            "story_points": 3,
            "acceptance_criteria": ["Feature works as expected"]
        })
    
    def _identify_story_dependencies(self, user_stories: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Identify dependencies between user stories"""
        dependencies = []
        
        # Simple dependency logic - in production, this would be more sophisticated
        for i, story in enumerate(user_stories):
            if story["stakeholder_role"] == "ui_ux_designer":
                # Design usually comes before development
                for j, other_story in enumerate(user_stories):
                    if other_story["stakeholder_role"] == "developer" and i != j:
                        dependencies.append({
                            "source_index": i,
                            "target_index": j,
                            "type": "blocks",
                            "description": "Design must be completed before development"
                        })
            
            elif story["stakeholder_role"] == "developer":
                # Development usually comes before QA
                for j, other_story in enumerate(user_stories):
                    if other_story["stakeholder_role"] == "qa_engineer" and i != j:
                        dependencies.append({
                            "source_index": i,
                            "target_index": j,
                            "type": "blocks",
                            "description": "Development must be completed before testing"
                        })
        
        return dependencies
    
    async def _create_story_for_epic(
        self, 
        epic_id: int, 
        story_data: Dict[str, Any], 
        created_by_id: int
    ) -> UserStory:
        """Create a user story associated with an epic"""
        
        story = UserStory(
            title=story_data["title"],
            story=story_data["story"],
            requirement=story_data["story"],  # Using story as requirement for now
            epic_id=epic_id,
            created_by_id=created_by_id,
            story_points=story_data.get("story_points", 3),
            priority=story_data.get("priority", "medium"),
            acceptance_criteria="\n".join(story_data.get("acceptance_criteria", []))
        )
        
        self.db.add(story)
        self.db.commit()
        self.db.refresh(story)
        
        return story
    
    async def _create_story_dependencies(
        self, 
        stories: List[UserStory], 
        dependencies: List[Dict[str, Any]]
    ):
        """Create dependencies between stories"""
        from ..models.story_dependency import StoryDependency, DependencyType
        
        for dep in dependencies:
            source_story = stories[dep["source_index"]]
            target_story = stories[dep["target_index"]]
            
            dependency = StoryDependency(
                source_story_id=source_story.id,
                target_story_id=target_story.id,
                dependency_type=DependencyType(dep["type"]),
                description=dep.get("description"),
                created_by_id=source_story.created_by_id
            )
            
            self.db.add(dependency)
        
        self.db.commit()
    
    async def get_epic_with_stories(self, epic_id: int) -> Optional[Epic]:
        """Get epic with all associated user stories"""
        return self.db.query(Epic).filter(Epic.id == epic_id).first()
    
    async def get_epics_for_user(self, user_id: int) -> List[Epic]:
        """Get all epics created by or assigned to a user"""
        return self.db.query(Epic).filter(
            or_(Epic.created_by_id == user_id, Epic.product_owner_id == user_id)
        ).order_by(desc(Epic.created_at)).all()
    
    async def update_epic_progress(self, epic_id: int) -> Epic:
        """Update epic progress based on user story completion"""
        epic = await self.get_epic_with_stories(epic_id)
        if not epic:
            return None
        
        # Update actual story points
        epic.actual_story_points = sum(
            story.story_points or 0 for story in epic.user_stories
        )
        
        # Update status based on progress
        progress = epic.progress_percentage
        if progress == 100:
            epic.status = EpicStatus.COMPLETED
            epic.actual_end_date = datetime.now()
        elif progress > 0:
            epic.status = EpicStatus.IN_PROGRESS
            if not epic.start_date:
                epic.start_date = datetime.now()
        
        self.db.commit()
        self.db.refresh(epic)
        
        return epic