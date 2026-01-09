"""
N8N Orchestration API Routes
Provides endpoints for workflow orchestration management and monitoring
"""

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import json
import logging
from pydantic import BaseModel

from auth.fastapi_users_config import current_active_user
from core.models import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/orchestration", tags=["orchestration"])

# Pydantic models for request/response
class WorkflowExecution(BaseModel):
    id: str
    workflow_name: str
    epic_id: str
    story_id: str
    status: str
    current_phase: str
    started_at: str
    completed_at: Optional[str] = None
    duration: Optional[int] = None
    error_message: Optional[str] = None
    phases: Optional[Dict[str, Any]] = None

class OrchestrationMetrics(BaseModel):
    timestamp: str
    total_executions: int
    completed_executions: int
    failed_executions: int
    running_executions: int
    success_rate: float
    average_duration_seconds: float
    phase_metrics: Dict[str, Dict[str, int]]
    active_epics: int
    stories_processed_today: int

class PhaseStatus(BaseModel):
    active_count: int
    completed_today: int
    failed_today: int

class WorkflowHealth(BaseModel):
    overall_health: str
    success_rate: float
    error_rate: float
    total_executions: int
    health_score: float

class OrchestrationDashboardData(BaseModel):
    metrics: OrchestrationMetrics
    recent_executions: List[WorkflowExecution]
    phase_status: Dict[str, PhaseStatus]
    workflow_health: WorkflowHealth

class TriggerWorkflowRequest(BaseModel):
    workflow_name: str
    epic_id: str
    story_id: str
    payload: Dict[str, Any]

class TriggerWorkflowResponse(BaseModel):
    success: bool
    execution_id: Optional[str] = None
    message: str
    error: Optional[str] = None

# Mock data for demonstration (replace with actual database/service calls)
def get_mock_orchestration_data() -> OrchestrationDashboardData:
    """Generate mock orchestration data for demonstration"""
    
    # Mock metrics
    metrics = OrchestrationMetrics(
        timestamp=datetime.now().isoformat(),
        total_executions=47,
        completed_executions=42,
        failed_executions=3,
        running_executions=2,
        success_rate=89.4,
        average_duration_seconds=1847.5,
        phase_metrics={
            "requirements": {"total": 12, "completed": 11, "failed": 1, "running": 0},
            "design": {"total": 10, "completed": 9, "failed": 0, "running": 1},
            "development": {"total": 15, "completed": 13, "failed": 1, "running": 1},
            "testing": {"total": 8, "completed": 7, "failed": 1, "running": 0},
            "deployment": {"total": 2, "completed": 2, "failed": 0, "running": 0}
        },
        active_epics=5,
        stories_processed_today=23
    )
    
    # Mock recent executions
    recent_executions = [
        WorkflowExecution(
            id="exec_001",
            workflow_name="SDLC Main Orchestration",
            epic_id="EPIC-001",
            story_id="STORY-123",
            status="running",
            current_phase="Development",
            started_at=(datetime.now() - timedelta(minutes=30)).isoformat(),
            duration=1800
        ),
        WorkflowExecution(
            id="exec_002",
            workflow_name="Phase 1: Requirements - Notion",
            epic_id="EPIC-002",
            story_id="STORY-124",
            status="completed",
            current_phase="Requirements",
            started_at=(datetime.now() - timedelta(hours=1)).isoformat(),
            completed_at=(datetime.now() - timedelta(minutes=40)).isoformat(),
            duration=1200
        ),
        WorkflowExecution(
            id="exec_003",
            workflow_name="Phase 3: Development - Kiro",
            epic_id="EPIC-001",
            story_id="STORY-125",
            status="failed",
            current_phase="Development",
            started_at=(datetime.now() - timedelta(hours=2)).isoformat(),
            completed_at=(datetime.now() - timedelta(hours=1, minutes=40)).isoformat(),
            duration=1200,
            error_message="API timeout during code generation"
        ),
        WorkflowExecution(
            id="exec_004",
            workflow_name="Phase 4: Testing - Playwright",
            epic_id="EPIC-003",
            story_id="STORY-126",
            status="completed",
            current_phase="Testing",
            started_at=(datetime.now() - timedelta(hours=3)).isoformat(),
            completed_at=(datetime.now() - timedelta(hours=2, minutes=30)).isoformat(),
            duration=1800
        ),
        WorkflowExecution(
            id="exec_005",
            workflow_name="Phase 5: Deployment - GitLab",
            epic_id="EPIC-002",
            story_id="STORY-127",
            status="completed",
            current_phase="Deployment",
            started_at=(datetime.now() - timedelta(hours=4)).isoformat(),
            completed_at=(datetime.now() - timedelta(hours=3, minutes=45)).isoformat(),
            duration=900
        )
    ]
    
    # Mock phase status
    phase_status = {
        "requirements": PhaseStatus(active_count=0, completed_today=8, failed_today=1),
        "design": PhaseStatus(active_count=1, completed_today=6, failed_today=0),
        "development": PhaseStatus(active_count=1, completed_today=5, failed_today=1),
        "testing": PhaseStatus(active_count=0, completed_today=4, failed_today=1),
        "deployment": PhaseStatus(active_count=0, completed_today=2, failed_today=0)
    }
    
    # Mock workflow health
    workflow_health = WorkflowHealth(
        overall_health="good",
        success_rate=89.4,
        error_rate=6.4,
        total_executions=47,
        health_score=89.4
    )
    
    return OrchestrationDashboardData(
        metrics=metrics,
        recent_executions=recent_executions,
        phase_status=phase_status,
        workflow_health=workflow_health
    )

@router.get("/dashboard", response_model=OrchestrationDashboardData)
async def get_orchestration_dashboard(
    current_user: User = Depends(current_active_user)
):
    """Get comprehensive orchestration dashboard data"""
    try:
        logger.info(f"Fetching orchestration dashboard data for user {current_user.id}")
        
        # In a real implementation, this would fetch data from:
        # - N8N API for workflow executions
        # - Database for historical metrics
        # - Integration service for real-time status
        
        dashboard_data = get_mock_orchestration_data()
        
        return dashboard_data
        
    except Exception as e:
        logger.error(f"Error fetching orchestration dashboard: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch orchestration dashboard data")

@router.get("/metrics", response_model=OrchestrationMetrics)
async def get_orchestration_metrics(
    current_user: User = Depends(current_active_user)
):
    """Get current orchestration metrics"""
    try:
        logger.info(f"Fetching orchestration metrics for user {current_user.id}")
        
        dashboard_data = get_mock_orchestration_data()
        return dashboard_data.metrics
        
    except Exception as e:
        logger.error(f"Error fetching orchestration metrics: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch orchestration metrics")

@router.get("/executions", response_model=List[WorkflowExecution])
async def get_recent_executions(
    limit: int = 20,
    current_user: User = Depends(current_active_user)
):
    """Get recent workflow executions"""
    try:
        logger.info(f"Fetching recent executions (limit: {limit}) for user {current_user.id}")
        
        dashboard_data = get_mock_orchestration_data()
        executions = dashboard_data.recent_executions[:limit]
        
        return executions
        
    except Exception as e:
        logger.error(f"Error fetching recent executions: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch recent executions")

@router.get("/executions/{execution_id}", response_model=WorkflowExecution)
async def get_execution_status(
    execution_id: str,
    current_user: User = Depends(current_active_user)
):
    """Get status of a specific workflow execution"""
    try:
        logger.info(f"Fetching execution status for {execution_id} by user {current_user.id}")
        
        dashboard_data = get_mock_orchestration_data()
        
        # Find execution by ID
        execution = next(
            (exec for exec in dashboard_data.recent_executions if exec.id == execution_id),
            None
        )
        
        if not execution:
            raise HTTPException(status_code=404, detail="Execution not found")
        
        return execution
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching execution status: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch execution status")

@router.get("/phases/status")
async def get_phase_status(
    current_user: User = Depends(current_active_user)
):
    """Get phase status summary"""
    try:
        logger.info(f"Fetching phase status for user {current_user.id}")
        
        dashboard_data = get_mock_orchestration_data()
        return dashboard_data.phase_status
        
    except Exception as e:
        logger.error(f"Error fetching phase status: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch phase status")

@router.get("/health", response_model=WorkflowHealth)
async def get_workflow_health(
    current_user: User = Depends(current_active_user)
):
    """Get workflow health metrics"""
    try:
        logger.info(f"Fetching workflow health for user {current_user.id}")
        
        dashboard_data = get_mock_orchestration_data()
        return dashboard_data.workflow_health
        
    except Exception as e:
        logger.error(f"Error fetching workflow health: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch workflow health")

@router.post("/trigger", response_model=TriggerWorkflowResponse)
async def trigger_workflow(
    request: TriggerWorkflowRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(current_active_user)
):
    """Trigger a new workflow execution"""
    try:
        logger.info(f"Triggering workflow {request.workflow_name} for epic {request.epic_id}, story {request.story_id}")
        
        # In a real implementation, this would:
        # 1. Validate the workflow name and payload
        # 2. Call the n8n webhook endpoint
        # 3. Store the execution record
        # 4. Return the execution ID
        
        # Mock response
        execution_id = f"exec_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Simulate background task to monitor execution
        # background_tasks.add_task(monitor_workflow_execution, execution_id)
        
        return TriggerWorkflowResponse(
            success=True,
            execution_id=execution_id,
            message=f"Workflow {request.workflow_name} triggered successfully"
        )
        
    except Exception as e:
        logger.error(f"Error triggering workflow: {str(e)}")
        return TriggerWorkflowResponse(
            success=False,
            message="Failed to trigger workflow",
            error=str(e)
        )

@router.post("/executions/{execution_id}/cancel")
async def cancel_execution(
    execution_id: str,
    current_user: User = Depends(current_active_user)
):
    """Cancel a running workflow execution"""
    try:
        logger.info(f"Cancelling execution {execution_id} by user {current_user.id}")
        
        # In a real implementation, this would:
        # 1. Check if execution exists and is running
        # 2. Call n8n API to cancel the execution
        # 3. Update the execution status in database
        
        return {"success": True, "message": f"Execution {execution_id} cancelled successfully"}
        
    except Exception as e:
        logger.error(f"Error cancelling execution: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to cancel execution")

@router.post("/executions/{execution_id}/retry", response_model=TriggerWorkflowResponse)
async def retry_execution(
    execution_id: str,
    current_user: User = Depends(current_active_user)
):
    """Retry a failed workflow execution"""
    try:
        logger.info(f"Retrying execution {execution_id} by user {current_user.id}")
        
        # In a real implementation, this would:
        # 1. Get the original execution data
        # 2. Create a new execution with the same parameters
        # 3. Trigger the workflow again
        
        new_execution_id = f"exec_retry_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        return TriggerWorkflowResponse(
            success=True,
            execution_id=new_execution_id,
            message=f"Execution {execution_id} retried successfully as {new_execution_id}"
        )
        
    except Exception as e:
        logger.error(f"Error retrying execution: {str(e)}")
        return TriggerWorkflowResponse(
            success=False,
            message="Failed to retry execution",
            error=str(e)
        )

@router.get("/executions/{execution_id}/logs")
async def get_execution_logs(
    execution_id: str,
    current_user: User = Depends(current_active_user)
):
    """Get workflow execution logs"""
    try:
        logger.info(f"Fetching logs for execution {execution_id} by user {current_user.id}")
        
        # Mock logs
        logs = [
            f"[{datetime.now().isoformat()}] Workflow execution started",
            f"[{datetime.now().isoformat()}] Phase 1: Requirements - Processing...",
            f"[{datetime.now().isoformat()}] Notion page created successfully",
            f"[{datetime.now().isoformat()}] Email notification sent to product owner",
            f"[{datetime.now().isoformat()}] Phase 1: Requirements - Completed",
            f"[{datetime.now().isoformat()}] Phase 2: Design - Starting...",
        ]
        
        return {
            "logs": logs,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error fetching execution logs: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch execution logs")

@router.get("/templates")
async def get_workflow_templates(
    current_user: User = Depends(current_active_user)
):
    """Get available workflow templates"""
    try:
        logger.info(f"Fetching workflow templates for user {current_user.id}")
        
        templates = [
            {
                "name": "SDLC Main Orchestration",
                "description": "Complete SDLC workflow from requirements to deployment",
                "phases": ["Requirements", "Design", "Development", "Testing", "Deployment"],
                "estimated_duration": 7200  # 2 hours
            },
            {
                "name": "Phase 1: Requirements - Notion",
                "description": "Requirements gathering and analysis using Notion AI",
                "phases": ["Requirements"],
                "estimated_duration": 1800  # 30 minutes
            },
            {
                "name": "Phase 2: Design - Erasor",
                "description": "Design and architecture using Erasor.ai",
                "phases": ["Design"],
                "estimated_duration": 2400  # 40 minutes
            },
            {
                "name": "Phase 3: Development - Kiro",
                "description": "Code generation and development using Kiro",
                "phases": ["Development"],
                "estimated_duration": 3600  # 1 hour
            },
            {
                "name": "Phase 4: Testing - Playwright",
                "description": "Automated testing using Playwright",
                "phases": ["Testing"],
                "estimated_duration": 1200  # 20 minutes
            },
            {
                "name": "Phase 5: Deployment - GitLab",
                "description": "Deployment using GitLab CI/CD",
                "phases": ["Deployment"],
                "estimated_duration": 900   # 15 minutes
            }
        ]
        
        return templates
        
    except Exception as e:
        logger.error(f"Error fetching workflow templates: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch workflow templates")

@router.get("/config")
async def get_orchestration_config(
    current_user: User = Depends(current_active_user)
):
    """Get orchestration configuration"""
    try:
        logger.info(f"Fetching orchestration config for user {current_user.id}")
        
        config = {
            "n8n_url": "http://localhost:5678",
            "webhook_url": "http://localhost:5678/webhook",
            "enabled_phases": ["Requirements", "Design", "Development", "Testing", "Deployment"],
            "notification_settings": {
                "email_enabled": True,
                "slack_enabled": False,
                "teams_enabled": False
            }
        }
        
        return config
        
    except Exception as e:
        logger.error(f"Error fetching orchestration config: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to fetch orchestration configuration")

@router.get("/test-connectivity")
async def test_connectivity(
    current_user: User = Depends(current_active_user)
):
    """Test n8n connectivity"""
    try:
        logger.info(f"Testing n8n connectivity for user {current_user.id}")
        
        # In a real implementation, this would:
        # 1. Test connection to n8n API
        # 2. Test webhook endpoints
        # 3. Return actual status
        
        return {
            "n8n_status": "connected",
            "webhook_status": "active",
            "last_check": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error testing connectivity: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to test connectivity")