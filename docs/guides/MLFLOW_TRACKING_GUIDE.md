# MLFlow Tracking Integration Guide

## Overview

The MLFlow tracking integration allows you to monitor and compare prompt performance across different versions. All user story generations are automatically tracked in MLFlow with parameters, metrics, and artifacts.

## Configuration

### Environment Variables

Add the following to your `.env` file:

```bash
MLFLOW_TRACKING_URI=http://localhost:5000
```

### Starting MLFlow Server

To start the MLFlow tracking server locally:

```bash
# Install MLFlow (already in requirements.txt)
uv pip install mlflow==2.9.2

# Start MLFlow server
mlflow server --host 0.0.0.0 --port 5000
```

Access the MLFlow UI at: http://localhost:5000

## What Gets Tracked

### Parameters
- `prompt_version`: Version of the prompt used (e.g., "v1.0")
- `requirement_domain`: Domain of the requirement (auth, payment, etc.)
- `requirement_complexity`: Complexity level (simple, medium, complex)
- `llm_model`: LLM model used (gpt-4, claude-opus, etc.)
- `temperature`: Temperature parameter
- `max_tokens`: Max tokens parameter

### Metrics
- `ears_compliance_score`: EARS compliance score (0-1)
- `specificity_score`: Specificity score (0-1)
- `completeness_score`: Completeness score (0-1)
- `semantic_coherence_score`: Semantic coherence score (0-1)
- `overall_quality_score`: Overall quality score (0-1)
- `generation_time_ms`: Generation time in milliseconds
- `token_count`: Total tokens used
- `cost_usd`: Cost in USD
- `refinement_iterations`: Number of refinement iterations

### Artifacts
- `generated_story.txt`: The generated user story text
- `scores.json`: Complete quality scores breakdown
- `prompt_template.txt`: The prompt template used

## Experiments

Each prompt version gets its own experiment in MLFlow:
- `prompt-v1.0`: Experiment for prompt version 1.0
- `prompt-v1.1`: Experiment for prompt version 1.1
- etc.

This allows easy comparison between prompt versions.

## Usage

### Automatic Tracking

MLFlow tracking is automatically integrated into the `UserStoryGenerationService`. Every generation is tracked without any additional code:

```python
from services.user_stories.user_story_generation_service import UserStoryGenerationService

service = UserStoryGenerationService()

# This will automatically track in MLFlow
result = await service.generate_user_story(
    requirement_text="Users need to log in",
    domain="auth",
    complexity="simple",
    requirement_type="feature",
    priority="P0",
)
```

### Manual Tracking

You can also use the MLFlowTrackingService directly:

```python
from services.llm.mlflow_tracking_service import MLFlowTrackingService

mlflow_service = MLFlowTrackingService()

# Track a complete generation
mlflow_service.track_generation(
    prompt_version="v1.0",
    requirement_domain="auth",
    requirement_complexity="simple",
    llm_model="gpt-4",
    temperature=0.7,
    max_tokens=2000,
    ears_compliance_score=0.85,
    specificity_score=0.75,
    completeness_score=0.90,
    semantic_coherence_score=0.80,
    overall_quality_score=0.82,
    generation_time_ms=1500.0,
    token_count=500,
    cost_usd=0.01,
    refinement_iterations=0,
    generated_story="As a user...",
    scores={"overall": 0.82},
    prompt_template="Generate a user story...",
)
```

## Graceful Degradation

If MLFlow is unavailable (server not running, network issues, etc.), the tracking service will:
1. Log a warning message
2. Continue with local logging only
3. Not interrupt the generation process

This ensures that MLFlow failures don't break user story generation.

## Viewing Results

### MLFlow UI

1. Start MLFlow server: `mlflow server --host 0.0.0.0 --port 5000`
2. Open browser: http://localhost:5000
3. Navigate to experiments to see all tracked runs
4. Compare runs by selecting multiple and clicking "Compare"

### Comparing Prompt Versions

1. In MLFlow UI, select experiment (e.g., "prompt-v1.0")
2. View all runs for that prompt version
3. See aggregate statistics:
   - Mean quality scores
   - Standard deviation
   - Min/max scores
   - Total runs
   - Total cost

### Analyzing Trends

1. Use the MLFlow UI to create charts
2. Plot quality scores over time
3. Compare different prompt versions
4. Identify which parameters lead to better scores

## Best Practices

1. **Version Your Prompts**: Always use semantic versioning (v1.0, v1.1, v2.0)
2. **Run A/B Tests**: Use different prompt versions simultaneously to compare
3. **Monitor Costs**: Track token usage and costs to optimize
4. **Review Artifacts**: Check generated stories and scores to understand failures
5. **Set Baselines**: Establish baseline metrics for each prompt version

## Troubleshooting

### MLFlow Server Not Starting

```bash
# Check if port 5000 is already in use
netstat -ano | findstr :5000

# Use a different port
mlflow server --host 0.0.0.0 --port 5001

# Update .env
MLFLOW_TRACKING_URI=http://localhost:5001
```

### Tracking Not Working

1. Check MLFlow server is running: `curl http://localhost:5000`
2. Check environment variable: `echo $MLFLOW_TRACKING_URI`
3. Check logs for MLFlow errors
4. Verify MLFlow is installed: `pip show mlflow`

### Connection Errors

If you see connection errors in logs:
- MLFlow tracking will be disabled automatically
- Generation will continue with local logging only
- Fix the connection and restart the service

## Future Enhancements

- [ ] Automatic A/B testing with traffic routing
- [ ] Statistical significance testing
- [ ] Automatic winner promotion
- [ ] Cost optimization recommendations
- [ ] Quality score alerts
- [ ] Integration with prompt versioning system
