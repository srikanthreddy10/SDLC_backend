# n8n Quick Start Guide

## 5-Minute Setup

### 1. Start n8n Service

```bash
docker-compose up -d n8n
```

Wait for n8n to start (check logs):
```bash
docker logs -f ai-feature-gen-n8n
```

### 2. Access n8n UI

Open browser: http://localhost:5678

### 3. Create Admin User

- Email: admin@example.com
- Password: (choose secure password)
- Click "Create Account"

### 4. Configure Webhook Base URL

- Go to Settings (gear icon)
- Click "Webhooks"
- Set Base URL: `http://localhost:5678`
- Save

### 5. Create API Key

- Go to Settings
- Click "API Keys"
- Create new API key
- Copy key and add to `.env`:
  ```
  N8N_API_KEY=your_copied_key_here
  ```

### 6. Import Workflow

- Go to Workflows
- Click "Import"
- Select `n8n_workflow_feature_orchestration.json`
- Click "Import"

### 7. Configure Credentials

- Go to Credentials
- Create new: HTTP Request
- Name: `FastAPI Orchestrator`
- URL: `http://backend:8000`
- Save

### 8. Activate Workflow

- Open imported workflow
- Click "Activate" (toggle switch)
- Workflow is now active

### 9. Test Webhook

```bash
curl -X POST http://localhost:5678/webhook/feature-created \
  -H "Content-Type: application/json" \
  -d '{
    "feature_id": "550e8400-e29b-41d4-a716-446655440000",
    "feature_name": "Test Feature",
    "feature_description": "Test description",
    "context": {}
  }'
```

### 10. Monitor Execution

- Go to workflow
- Watch execution in real-time
- Check logs for any errors

## Environment Variables

Add to `.env`:

```bash
# n8n Configuration
N8N_WEBHOOK_URL=http://localhost:5678/webhook
N8N_API_KEY=your_api_key_here
```

## Verify Setup

Check that all services are running:

```bash
docker ps | grep ai-feature-gen
```

You should see:
- ai-feature-gen-n8n
- ai-feature-gen-backend
- ai-feature-gen-postgres
- ai-feature-gen-redis
- ai-feature-gen-chromadb

## Troubleshooting

### n8n won't start

```bash
# Check logs
docker logs ai-feature-gen-n8n

# Restart service
docker-compose restart n8n
```

### Webhook not triggering

1. Check n8n is running: `docker ps | grep n8n`
2. Check webhook URL: http://localhost:5678/webhook
3. Check firewall rules
4. Check n8n logs: `docker logs ai-feature-gen-n8n`

### FastAPI call fails

1. Check backend is running: `docker ps | grep backend`
2. Check endpoint URL: http://localhost:8000/health
3. Check request body format
4. Check backend logs: `docker logs ai-feature-gen-backend`

## Next Steps

1. Read [N8N_SETUP_GUIDE.md](N8N_SETUP_GUIDE.md) for detailed setup
2. Read [N8N_TESTING_GUIDE.md](N8N_TESTING_GUIDE.md) for testing
3. Create custom workflows for your use case
4. Deploy to production

## Useful Links

- n8n UI: http://localhost:5678
- FastAPI Docs: http://localhost:8000/docs
- FastAPI Health: http://localhost:8000/health

## Support

For issues or questions:
1. Check logs: `docker logs ai-feature-gen-n8n`
2. Check n8n documentation: https://docs.n8n.io/
3. Check FastAPI documentation: https://fastapi.tiangolo.com/

