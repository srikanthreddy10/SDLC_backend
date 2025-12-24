# n8n Testing Guide

## Overview

This guide provides instructions for testing the n8n orchestration workflow with mock data.

## Prerequisites

1. n8n running: `docker-compose up -d n8n`
2. FastAPI backend running: `docker-compose up -d backend`
3. PostgreSQL running: `docker-compose up -d postgres`
4. Redis running: `docker-compose up -d redis`

## Testing Scenarios

### Scenario 1: Manual Webhook Test

Test the feature creation webhook without going through the UI.

**Steps:**

1. **Get n8n Webhook URL**
   - Go to http://localhost:5678
   - Create a new workflow or open existing
   - Add a Webhook trigger node
   - Copy the webhook URL

2. **Send Test Webhook**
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

3. **Monitor Execution**
   - Go to n8n workflow
   - Watch execution in real-time
   - Check logs for any errors

### Scenario 2: Test with Mock Data

Create a test workflow that simulates the entire feature generation process.

**Steps:**

1. **Create Test Workflow**
   - Go to http://localhost:5678
   - Click "New Workflow"
   - Name: "Test Feature Generation"

2. **Add Manual Trigger**
   - Add node: Manual Trigger
   - This allows manual execution for testing

3. **Add Feature Creation Step**
   - Add node: HTTP Request
   - Method: POST
   - URL: `http://backend:8000/api/features`
   - Body:
     ```json
     {
       "name": "Test Feature",
       "description": "Test feature for n8n workflow",
       "owner_id": "test-user-123"
     }
     ```

4. **Add Wait Step**
   - Add node: Wait
   - Wait 5 seconds (to allow artifact generation)

5. **Add Status Check**
   - Add node: HTTP Request
   - Method: GET
   - URL: `http://backend:8000/api/features/{{ $json.feature_id }}/phases/1/artifact`

6. **Execute Workflow**
   - Click "Execute Workflow"
   - Check results

### Scenario 3: Test Approval Workflow

Test the approval and phase transition workflow.

**Steps:**

1. **Create Feature**
   - Use Scenario 1 or 2 to create a feature
   - Note the feature_id

2. **Trigger Approval Webhook**
   ```bash
   curl -X POST http://localhost:5678/webhook/phase-approved \
     -H "Content-Type: application/json" \
     -d '{
       "feature_id": "550e8400-e29b-41d4-a716-446655440000",
       "phase": 1,
       "approved_by": "user-123",
       "status": "approved",
       "notes": "Looks good"
     }'
   ```

3. **Monitor Workflow**
   - Check n8n execution logs
   - Verify next phase was triggered

### Scenario 4: Test Error Handling

Test error handling in the workflow.

**Steps:**

1. **Create Workflow with Error**
   - Add HTTP Request node
   - Set URL to invalid endpoint: `http://backend:8000/api/invalid`
   - Add Error Handler node

2. **Execute Workflow**
   - Click "Execute Workflow"
   - Verify error was caught
   - Check error handling logic

### Scenario 5: End-to-End Test

Test the complete workflow from feature creation to completion.

**Steps:**

1. **Start Feature Creation**
   - Go to http://localhost:3000
   - Click "Create Feature"
   - Fill in name and description
   - Submit

2. **Monitor n8n**
   - Go to http://localhost:5678
   - Open Feature Orchestration workflow
   - Watch execution

3. **Check Artifact Generation**
   - Go to http://localhost:8000/docs
   - Call `GET /api/features/{feature_id}/phases/1/artifact`
   - Verify artifact was generated

4. **Approve Phase**
   - Go to http://localhost:3000
   - Navigate to feature detail
   - Click "Approve"

5. **Monitor Phase Transition**
   - Check n8n logs
   - Verify next phase was triggered
   - Check artifact for phase 2

## Mock Data

### Sample Feature Data

```json
{
  "feature_id": "550e8400-e29b-41d4-a716-446655440000",
  "feature_name": "User Authentication",
  "feature_description": "Implement GitHub OAuth authentication with JWT tokens",
  "owner_id": "user-123",
  "context": {
    "tech_stack": "FastAPI + React",
    "requirements": "Support GitHub OAuth and local credentials"
  }
}
```

### Sample Approval Data

```json
{
  "feature_id": "550e8400-e29b-41d4-a716-446655440000",
  "phase": 1,
  "approved_by": "user-456",
  "status": "approved",
  "notes": "Requirements look comprehensive. Ready for architecture phase."
}
```

### Sample Rejection Data

```json
{
  "feature_id": "550e8400-e29b-41d4-a716-446655440000",
  "phase": 1,
  "rejected_by": "user-456",
  "status": "rejected",
  "reason": "Missing security requirements. Please add authentication and authorization details."
}
```

## Testing Checklist

- [ ] n8n service is running
- [ ] FastAPI backend is running
- [ ] PostgreSQL is running
- [ ] Redis is running
- [ ] n8n webhook URL is accessible
- [ ] FastAPI endpoints are accessible
- [ ] Feature creation webhook triggers workflow
- [ ] LLM generation is called
- [ ] Artifact is generated
- [ ] GitHub PR is created
- [ ] Approval webhook triggers next phase
- [ ] Phase transitions work correctly
- [ ] Error handling works
- [ ] Logs are recorded

## Debugging

### View n8n Logs

```bash
docker logs ai-feature-gen-n8n
```

### View FastAPI Logs

```bash
docker logs ai-feature-gen-backend
```

### View Workflow Execution

1. Go to http://localhost:5678
2. Click on workflow
3. View execution history
4. Click on execution to see details

### Common Issues

**Issue: Webhook not triggering**
- Check n8n is running: `docker ps | grep n8n`
- Check webhook URL is correct
- Check firewall rules

**Issue: FastAPI call fails**
- Check backend is running: `docker ps | grep backend`
- Check endpoint URL is correct
- Check request body format

**Issue: Timeout waiting for approval**
- Check approval webhook is being sent
- Check webhook URL in n8n config
- Check logs for errors

## Performance Testing

### Load Test

Test workflow with multiple concurrent executions:

```bash
# Create 10 features concurrently
for i in {1..10}; do
  curl -X POST http://localhost:5678/webhook/feature-created \
    -H "Content-Type: application/json" \
    -d "{
      \"feature_id\": \"550e8400-e29b-41d4-a716-44665544000$i\",
      \"feature_name\": \"Feature $i\",
      \"feature_description\": \"Test feature $i\",
      \"context\": {}
    }" &
done
wait
```

### Monitor Performance

1. Go to n8n UI
2. Check execution times
3. Monitor resource usage
4. Check for bottlenecks

## Integration Testing

### Test with FastAPI

```python
import httpx

async def test_n8n_integration():
    """Test n8n integration with FastAPI"""
    async with httpx.AsyncClient() as client:
        # Create feature
        response = await client.post(
            "http://localhost:8000/api/features",
            json={
                "name": "Test Feature",
                "description": "Test description",
                "owner_id": "user-123"
            }
        )
        feature_id = response.json()["feature_id"]
        
        # Trigger n8n webhook
        response = await client.post(
            "http://localhost:5678/webhook/feature-created",
            json={
                "feature_id": feature_id,
                "feature_name": "Test Feature",
                "feature_description": "Test description",
                "context": {}
            }
        )
        
        assert response.status_code == 200
```

## Continuous Testing

### Set Up Automated Tests

1. **Create Test Workflow in n8n**
   - Trigger: Cron (daily at 2 AM)
   - Steps: Create feature, check artifact, approve, verify completion

2. **Monitor Results**
   - Check execution logs
   - Alert on failures
   - Track metrics

## Next Steps

1. **Test Scenarios**: Run through all testing scenarios
2. **Verify Logs**: Check logs for errors
3. **Monitor Performance**: Track execution times
4. **Deploy**: Move to production when ready

## References

- n8n Documentation: https://docs.n8n.io/
- n8n Workflows: https://n8n.io/workflows/
- FastAPI Testing: https://fastapi.tiangolo.com/advanced/testing-websockets/

