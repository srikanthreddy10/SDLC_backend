# n8n Orchestration Setup Guide

## Overview

n8n is a low-code workflow automation platform that orchestrates the AI Feature Generation System. It manages phase transitions, triggers LLM generation, creates GitHub PRs, and coordinates the entire feature lifecycle.

## Architecture

### n8n Role in the System

```
User Creates Feature
        ↓
FastAPI Feature API
        ↓
n8n Webhook Triggered
        ↓
n8n Workflow Orchestrates:
  1. Call FastAPI to trigger LLM generation
  2. Wait for artifact generation
  3. Create GitHub PR
  4. Wait for approval
  5. Trigger next phase
  6. Repeat until all phases complete
```

### Workflow Design

The main n8n workflow follows this pattern:

```
Feature Created Event
        ↓
[Loop: Phase 1-7]
  ├─ Trigger LLM Generation (FastAPI)
  ├─ Wait for Artifact (Poll or Webhook)
  ├─ Create GitHub PR
  ├─ Wait for Approval (Webhook)
  ├─ Advance to Next Phase
  └─ Repeat
        ↓
Feature Complete
```

## Setup Instructions

### 1. Start n8n Service

n8n is included in docker-compose.yml. Start it with:

```bash
docker-compose up -d n8n
```

Access n8n at: http://localhost:5678

### 2. Initial Configuration

1. **Create Admin User**
   - On first access, n8n will prompt you to create an admin user
   - Set email and password
   - Save credentials securely

2. **Configure Webhook Base URL**
   - Go to Settings → Webhooks
   - Set Webhook URL to: `http://localhost:5678/webhook`
   - This is used for receiving approval notifications

3. **Create API Key** (for FastAPI to call n8n)
   - Go to Settings → API Keys
   - Create a new API key
   - Copy the key and add to `.env`:
     ```
     N8N_API_KEY=your_n8n_api_key_here
     ```

### 3. Create Webhook Credentials

n8n needs credentials to call FastAPI endpoints. Create them in n8n:

1. **Go to Credentials**
2. **Create New → HTTP Request**
3. **Configure:**
   - Name: `FastAPI Orchestrator`
   - URL: `http://backend:8000` (or `http://localhost:8000` for local testing)
   - Authentication: None (or Bearer token if implemented)
   - Headers: `Content-Type: application/json`

4. **Create Another for GitHub** (if needed)
   - Name: `GitHub API`
   - URL: `https://api.github.com`
   - Authentication: Bearer Token
   - Token: Your GitHub token from `.env`

## Workflow Implementation

### Main Workflow: Feature Orchestration

**Workflow Name:** `Feature Generation Orchestrator`

**Trigger:** Webhook from FastAPI when feature is created

**Steps:**

1. **Webhook Trigger**
   - Listen for POST to `/webhook/feature-created`
   - Extract: `feature_id`, `feature_name`, `feature_description`

2. **Initialize Phase Loop**
   - Set `current_phase = 1`
   - Set `max_phases = 7`

3. **Phase Loop** (Repeat for phases 1-7)
   - **3a. Trigger LLM Generation**
     - HTTP Request to: `POST /api/features/{feature_id}/phases/{current_phase}/generate`
     - Body:
       ```json
       {
         "feature_id": "{{ $json.feature_id }}",
         "phase": "{{ $json.current_phase }}",
         "context": "{{ $json.context }}"
       }
       ```
     - Wait for response with artifact

   - **3b. Wait for Approval**
     - Webhook: Listen for `POST /webhook/phase-approved`
     - Timeout: 24 hours (configurable)
     - Extract: `approval_data`

   - **3c. Check Approval Status**
     - If approved: Continue to next phase
     - If rejected: Stop and notify user

   - **3d. Advance Phase**
     - Increment `current_phase`
     - If `current_phase <= max_phases`: Go to 3a
     - Else: Go to 4

4. **Mark Feature Complete**
   - HTTP Request to: `POST /api/features/{feature_id}/complete`
   - Send completion notification

5. **Error Handling**
   - Catch errors at each step
   - Log error details
   - Send error notification to user
   - Rollback if needed

### Webhook Endpoints for n8n

n8n will call these FastAPI endpoints:

#### 1. Trigger LLM Generation
```
POST /api/features/{feature_id}/phases/{phase}/generate
```

Request:
```json
{
  "feature_id": "uuid",
  "phase": 1,
  "context": {
    "previous_artifacts": [],
    "feedback": null
  }
}
```

Response:
```json
{
  "status": "generating",
  "feature_id": "uuid",
  "phase": 1,
  "artifact_id": "uuid"
}
```

#### 2. Get Artifact Status
```
GET /api/features/{feature_id}/phases/{phase}/artifact
```

Response:
```json
{
  "status": "completed",
  "artifact": "...",
  "pr_url": "https://github.com/...",
  "pr_number": 123
}
```

#### 3. Approve Phase
```
POST /api/features/{feature_id}/phases/{phase}/approve
```

Request:
```json
{
  "approved_by": "user_id",
  "notes": "Looks good"
}
```

Response:
```json
{
  "status": "approved",
  "next_phase": 2
}
```

### Approval Webhook from FastAPI

When a user approves a phase in the UI, FastAPI sends a webhook to n8n:

```
POST http://n8n:5678/webhook/phase-approved
```

Payload:
```json
{
  "feature_id": "uuid",
  "phase": 1,
  "approved_by": "user_id",
  "timestamp": "2024-01-01T00:00:00Z"
}
```

## Testing the Workflow

### 1. Manual Webhook Test

Use curl to simulate a feature creation:

```bash
curl -X POST http://localhost:5678/webhook/feature-created \
  -H "Content-Type: application/json" \
  -d '{
    "feature_id": "550e8400-e29b-41d4-a716-446655440000",
    "feature_name": "User Authentication",
    "feature_description": "Implement GitHub OAuth authentication",
    "context": {}
  }'
```

### 2. Test with Mock Data

Create a test workflow in n8n:

1. **Create Test Workflow**
   - Name: `Test Feature Generation`
   - Trigger: Manual (for testing)

2. **Add Steps**
   - HTTP Request to FastAPI feature creation
   - Wait 5 seconds
   - HTTP Request to check artifact status
   - Log results

3. **Execute**
   - Click "Execute Workflow"
   - Check logs for success/failure

### 3. End-to-End Test

1. **Create Feature via UI**
   - Go to http://localhost:3000
   - Click "Create Feature"
   - Fill in name and description
   - Submit

2. **Monitor n8n**
   - Go to http://localhost:5678
   - Open the Feature Orchestration workflow
   - Watch execution in real-time

3. **Check Results**
   - Verify artifact was generated
   - Verify GitHub PR was created
   - Verify email notification was sent

## Configuration

### Environment Variables

Add to `.env`:

```bash
# n8n Configuration
N8N_WEBHOOK_URL=http://localhost:5678/webhook
N8N_API_KEY=your_n8n_api_key_here
N8N_HOST=localhost
N8N_PORT=5678

# n8n Database (PostgreSQL)
# Uses same PostgreSQL as FastAPI
```

### n8n Settings

In n8n UI (Settings):

1. **Webhooks**
   - Base URL: `http://localhost:5678`
   - Timeout: 300 seconds

2. **Execution**
   - Max concurrent executions: 5
   - Execution timeout: 3600 seconds (1 hour)

3. **Security**
   - Enable webhook authentication (optional)
   - Set webhook secret in FastAPI config

## Monitoring & Debugging

### View Workflow Executions

1. Go to http://localhost:5678
2. Click on workflow name
3. View execution history
4. Click on execution to see details

### Enable Debug Logging

In n8n Settings:
- Set Log Level to DEBUG
- View logs in n8n UI or Docker logs

### Common Issues

**Issue: Webhook not triggering**
- Check webhook URL is correct
- Verify n8n is running: `docker ps | grep n8n`
- Check n8n logs: `docker logs ai-feature-gen-n8n`

**Issue: FastAPI call fails**
- Verify FastAPI is running: `docker ps | grep backend`
- Check FastAPI logs: `docker logs ai-feature-gen-backend`
- Verify credentials in n8n are correct

**Issue: Timeout waiting for approval**
- Check if approval webhook is being sent
- Verify webhook URL in FastAPI config
- Check n8n webhook logs

## Production Deployment

### 1. Use Managed n8n (Recommended)

- Sign up at https://n8n.cloud
- Create account and workspace
- Import workflows from JSON export
- Configure credentials in cloud UI

### 2. Self-Hosted n8n

- Use Docker with persistent volume
- Configure PostgreSQL for data storage
- Set up SSL/TLS for webhooks
- Configure firewall rules
- Set up monitoring and alerting

### 3. Security Considerations

- Use strong API keys
- Enable webhook authentication
- Use HTTPS for all webhooks
- Rotate credentials regularly
- Monitor execution logs for errors
- Set up alerts for failed executions

## Workflow Export/Import

### Export Workflow

1. Go to workflow
2. Click menu (three dots)
3. Select "Download"
4. Save JSON file

### Import Workflow

1. Go to Workflows
2. Click "Import"
3. Select JSON file
4. Configure credentials
5. Activate workflow

## Integration with FastAPI

### FastAPI Webhook Endpoint

FastAPI has a webhook endpoint to receive approval notifications:

```python
@router.post("/api/webhooks/n8n")
async def handle_n8n_webhook(
    request: N8nPhaseCompletionRequest,
    db: Session = Depends(get_db),
):
    """Handle n8n phase completion webhook"""
    # Process phase completion
    # Trigger next phase if approved
    # Send notifications
```

### Calling n8n from FastAPI

When a feature is created, FastAPI calls n8n:

```python
import httpx

async def trigger_n8n_workflow(feature_id: str, feature_name: str):
    """Trigger n8n workflow for feature generation"""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{settings.n8n.webhook_url}/feature-created",
            json={
                "feature_id": feature_id,
                "feature_name": feature_name,
                "context": {}
            }
        )
        return response.json()
```

## Next Steps

1. **Start n8n**: `docker-compose up -d n8n`
2. **Access UI**: http://localhost:5678
3. **Create Admin User**: Follow on-screen prompts
4. **Create Credentials**: Add FastAPI and GitHub credentials
5. **Import Workflow**: Import feature orchestration workflow
6. **Test**: Create a feature and monitor execution
7. **Deploy**: Move to production when ready

## References

- n8n Documentation: https://docs.n8n.io/
- n8n Workflows: https://n8n.io/workflows/
- n8n Community: https://community.n8n.io/
- FastAPI Webhooks: https://fastapi.tiangolo.com/advanced/websockets/

