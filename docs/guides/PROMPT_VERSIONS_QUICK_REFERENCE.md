# Prompt Versions Quick Reference

## Available Versions

| Version | Description | Tokens | Use Case |
|---------|-------------|--------|----------|
| **v1.0** | Baseline with standard EARS guidelines | ~220 | Baseline comparison |
| **v1.1** | Enhanced with strict quality requirements | ~365 | Production (highest quality) |
| **v1.2** | Compressed (30-40% fewer tokens) | ~105 | Cost optimization |
| **v2.0** | Few-shot learning with examples | ~330 | Complex requirements |

## Quick Start

### Set Default Version (Environment Variable)

```bash
# In .env file
PROMPT_VERSION=v1.1
```

### Use Specific Version (Code)

```python
from services.llm.llm_chain_service import LLMChainService
from services.user_stories.user_story_generation_service import UserStoryGenerationService

# Create service with specific version
llm_service = LLMChainService(prompt_version="v1.1")
generation_service = UserStoryGenerationService(llm_service=llm_service)

# Generate user story
result = await generation_service.generate_user_story(
    requirement_text="Users need to log in",
    domain="auth",
    complexity="simple",
    requirement_type="feature",
    priority="P0",
)
```

## Version Comparison

### v1.0 vs v1.1
- **Quality**: v1.1 produces ~20% higher quality scores
- **Tokens**: v1.1 uses ~65% more tokens
- **Cost**: v1.1 costs ~65% more per generation
- **Recommendation**: Use v1.1 for production

### v1.1 vs v1.2
- **Quality**: Similar quality scores (~5% difference)
- **Tokens**: v1.2 uses ~70% fewer tokens
- **Cost**: v1.2 costs ~70% less per generation
- **Recommendation**: Use v1.2 for cost optimization

### v1.0 vs v2.0
- **Quality**: v2.0 produces ~15% higher quality scores
- **Tokens**: v2.0 uses ~50% more tokens
- **Cost**: v2.0 costs ~50% more per generation
- **Recommendation**: Use v2.0 for complex requirements

## A/B Testing

```python
# Test two versions
service_a = UserStoryGenerationService(
    llm_service=LLMChainService(prompt_version="v1.0")
)
service_b = UserStoryGenerationService(
    llm_service=LLMChainService(prompt_version="v1.1")
)

# Generate with both
result_a = await service_a.generate_user_story(...)
result_b = await service_b.generate_user_story(...)

# Compare quality scores
print(f"v1.0: {result_a['quality_scores']['overall_quality_score']}")
print(f"v1.1: {result_b['quality_scores']['overall_quality_score']}")
```

## MLFlow Tracking

Each version is tracked in its own experiment:
- `prompt-v1.0`
- `prompt-v1.1`
- `prompt-v1.2`
- `prompt-v2.0`

View at: http://localhost:5000

## Creating New Versions

1. **Add to `prompt_template.py`**:
   ```python
   SYSTEM_PROMPT_V1_3 = """Your prompt here..."""
   HUMAN_MESSAGE_V1_3 = """Your message here..."""
   
   PROMPT_TEMPLATES["v1.3"] = {
       "system": SYSTEM_PROMPT_V1_3,
       "human": HUMAN_MESSAGE_V1_3,
       "description": "Your description",
   }
   ```

2. **Test**:
   ```python
   service = UserStoryGenerationService(
       llm_service=LLMChainService(prompt_version="v1.3")
   )
   ```

3. **Compare in MLFlow**

## Best Practices

✅ **DO**:
- Always compare against baseline (v1.0)
- Use 20+ samples for comparison
- Track multiple metrics (quality, time, cost)
- Document changes and results

❌ **DON'T**:
- Deploy without testing
- Compare with different LLM models
- Ignore cost implications
- Skip statistical significance testing

## Troubleshooting

### Version Not Found
```python
# Check available versions
from services.llm.prompt_template import get_available_prompt_versions
print(get_available_prompt_versions())
```

### Not Tracking in MLFlow
```python
# Verify prompt_version in result
result = await service.generate_user_story(...)
print(result.get("prompt_version"))
```

## Resources

- **Full Guide**: `PROMPT_EXPERIMENTATION_GUIDE.md`
- **MLFlow Guide**: `MLFLOW_TRACKING_GUIDE.md`
- **Demo Script**: `demo_prompt_versions.py`
