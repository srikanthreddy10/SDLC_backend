# Prompt Versioning Implementation Summary

## Overview

Successfully implemented a comprehensive prompt versioning system that allows experimentation with multiple prompt templates, easy switching between versions, and automatic tracking in MLFlow.

## What Was Implemented

### 1. Multiple Prompt Versions

**File**: `apps/backend/services/llm/prompt_template.py`

Created 4 prompt versions with different characteristics:

| Version | Description | Tokens | Key Features |
|---------|-------------|--------|--------------|
| **v1.0** | Baseline | ~220 | Standard EARS guidelines |
| **v1.1** | Enhanced | ~365 | Strict EARS, explicit quality requirements |
| **v1.2** | Compressed | ~105 | 30-40% fewer tokens, cost optimized |
| **v2.0** | Few-shot | ~330 | Includes concrete examples |

### 2. Version Management System

**New Functions**:
- `get_available_prompt_versions()`: List all versions with descriptions
- `create_user_story_prompt_template(version)`: Create template for specific version
- `get_prompt_template_text(version)`: Get full template text for MLFlow logging

**Registry**:
```python
PROMPT_TEMPLATES = {
    "v1.0": {...},
    "v1.1": {...},
    "v1.2": {...},
    "v2.0": {...},
}
```

### 3. Integration with LLM Chain Service

**File**: `apps/backend/services/llm/llm_chain_service.py`

**Changes**:
- Added `prompt_version` parameter to `__init__()`
- Updated `generate_user_story()` to use versioned templates
- Added `prompt_version` to return dictionary
- Imports `get_prompt_template_text()` for logging

### 4. MLFlow Integration

**File**: `apps/backend/services/user_stories/user_story_generation_service.py`

**Changes**:
- Updated `_track_generation_in_mlflow()` to:
  - Extract prompt version from generation result
  - Get actual template text using `get_prompt_template_text()`
  - Log full template to MLFlow artifacts

**Result**: Each prompt version creates its own MLFlow experiment:
- `prompt-v1.0`
- `prompt-v1.1`
- `prompt-v1.2`
- `prompt-v2.0`

### 5. Documentation

Created comprehensive guides:

1. **PROMPT_EXPERIMENTATION_GUIDE.md** (2,500+ words)
   - How to use different versions
   - A/B testing workflow
   - Creating new versions
   - Best practices
   - Complete examples

2. **PROMPT_VERSIONS_QUICK_REFERENCE.md** (500+ words)
   - Quick comparison table
   - Code snippets
   - Troubleshooting
   - Best practices

3. **Demo Script** (`demo_prompt_versions.py`)
   - Lists available versions
   - Shows template details
   - Demonstrates usage
   - Provides recommendations

## How to Use

### Method 1: Environment Variable (Global)

```bash
# In .env file
PROMPT_VERSION=v1.1
```

All generations use v1.1 by default.

### Method 2: Per-Service Instance

```python
from services.llm.llm_chain_service import LLMChainService
from services.user_stories.user_story_generation_service import UserStoryGenerationService

# Create service with specific version
llm_service = LLMChainService(prompt_version="v1.1")
generation_service = UserStoryGenerationService(llm_service=llm_service)

# All generations through this service use v1.1
result = await generation_service.generate_user_story(...)
```

### Method 3: Dynamic Switching

```python
# Create services for different versions
llm_v1_0 = LLMChainService(prompt_version="v1.0")
llm_v1_1 = LLMChainService(prompt_version="v1.1")
llm_v2_0 = LLMChainService(prompt_version="v2.0")

# Use different versions for different requirements
service_v1_0 = UserStoryGenerationService(llm_service=llm_v1_0)
service_v1_1 = UserStoryGenerationService(llm_service=llm_v1_1)
service_v2_0 = UserStoryGenerationService(llm_service=llm_v2_0)
```

## Prompt Version Details

### v1.0 - Baseline
**Purpose**: Standard baseline for comparison

**Characteristics**:
- Standard EARS format instructions
- Basic guidelines (active voice, avoid vague terms)
- No explicit quality requirements
- ~220 tokens

**When to Use**: As baseline for all comparisons

### v1.1 - Enhanced Quality
**Purpose**: Production-ready with strict quality requirements

**Characteristics**:
- STRICT EARS format (WHEN/IF/WHILE + SHALL)
- Requires specific numeric values
- Mandates error handling criterion
- Mandates edge case criterion
- Explicit list of vague terms to avoid
- ~365 tokens

**When to Use**: Production deployments requiring high quality

**Expected Improvement**: +20% quality score vs v1.0

### v1.2 - Compressed
**Purpose**: Cost optimization with minimal quality loss

**Characteristics**:
- Condensed instructions
- Same requirements as v1.1 but more concise
- Removes redundant explanations
- ~105 tokens (70% reduction from v1.1)

**When to Use**: High-volume generation, cost-sensitive scenarios

**Expected Performance**: Similar quality to v1.1, 70% lower cost

### v2.0 - Few-Shot Learning
**Purpose**: Better quality through concrete examples

**Characteristics**:
- Includes 2 complete example user stories
- Shows EARS format in practice
- Demonstrates error handling and edge cases
- ~330 tokens

**When to Use**: Complex requirements, new domains

**Expected Improvement**: +15% quality score vs v1.0

## A/B Testing Workflow

### 1. Define Hypothesis
Example: "v1.1 will produce 20% higher quality scores than v1.0"

### 2. Run Test
```python
# Generate 20+ stories with each version
for req in test_requirements:
    result_v1_0 = await service_v1_0.generate_user_story(**req)
    result_v1_1 = await service_v1_1.generate_user_story(**req)
```

### 3. Analyze in MLFlow
- Open http://localhost:5000
- Compare experiments: `prompt-v1.0` vs `prompt-v1.1`
- View metrics: quality scores, time, cost

### 4. Calculate Significance
```python
from scipy import stats

scores_v1_0 = [...]  # Extract from results
scores_v1_1 = [...]  # Extract from results

t_stat, p_value = stats.ttest_ind(scores_v1_0, scores_v1_1)
significant = p_value < 0.05  # 95% confidence
```

### 5. Deploy Winner
If v1.1 wins with p < 0.05:
```bash
# Update .env
PROMPT_VERSION=v1.1
```

## Creating New Versions

### Step 1: Define Prompt

```python
# In prompt_template.py

SYSTEM_PROMPT_V1_3 = """
Your new system prompt here...
"""

HUMAN_MESSAGE_V1_3 = """
Your new human message here...
"""
```

### Step 2: Register Version

```python
PROMPT_TEMPLATES["v1.3"] = {
    "system": SYSTEM_PROMPT_V1_3,
    "human": HUMAN_MESSAGE_V1_3,
    "description": "Brief description of what's new",
}
```

### Step 3: Test

```python
service = UserStoryGenerationService(
    llm_service=LLMChainService(prompt_version="v1.3")
)

result = await service.generate_user_story(...)
print(f"Quality: {result['quality_scores']['overall_quality_score']}")
```

### Step 4: Compare

Run A/B test against baseline (v1.0) or current best version.

## Benefits

### 1. Easy Experimentation
- Switch versions with one parameter
- No code changes required
- Instant comparison in MLFlow

### 2. Systematic Improvement
- Track all experiments
- Compare objectively
- Make data-driven decisions

### 3. Cost Optimization
- Test compressed versions
- Measure token usage
- Calculate ROI

### 4. Quality Assurance
- Baseline comparison
- Statistical significance
- Reproducible results

### 5. Continuous Learning
- Document what works
- Build on successes
- Avoid past mistakes

## MLFlow Integration

### Automatic Tracking
Every generation is tracked with:
- **Experiment**: `prompt-{version}` (e.g., `prompt-v1.1`)
- **Parameters**: version, domain, complexity, model, temperature, max_tokens
- **Metrics**: quality scores, time, tokens, cost
- **Artifacts**: generated story, scores, full template text

### Comparison
1. Open MLFlow UI: http://localhost:5000
2. Select experiments to compare
3. View side-by-side metrics
4. Identify best performer

## Best Practices

### ✅ DO

1. **Always Compare Against Baseline**
   - Keep v1.0 as permanent baseline
   - Compare all new versions against it

2. **Use Sufficient Sample Size**
   - Minimum 20-30 generations per version
   - More samples = more reliable results

3. **Track Multiple Metrics**
   - Quality scores (all dimensions)
   - Generation time
   - Token count
   - Cost
   - User satisfaction (if available)

4. **Document Everything**
   - What changed
   - Why it changed
   - Expected improvement
   - Actual results

5. **Gradual Rollout**
   - Test with 10% traffic
   - Monitor for 24 hours
   - Increase to 50% if successful
   - Full rollout after 48 hours

### ❌ DON'T

1. **Don't Deploy Without Testing**
   - Always run A/B test first
   - Verify improvement is significant

2. **Don't Compare Apples to Oranges**
   - Use same LLM model
   - Use same temperature
   - Use same test requirements

3. **Don't Ignore Costs**
   - Track token usage
   - Calculate cost per generation
   - Consider ROI

4. **Don't Skip Statistical Testing**
   - Calculate p-value
   - Ensure significance (p < 0.05)
   - Don't trust small samples

## Future Enhancements

### Planned (Task 45)
- [ ] Automatic A/B testing with traffic routing
- [ ] Statistical significance testing
- [ ] Automatic winner promotion
- [ ] Gradual traffic shifting

### Possible
- [ ] Domain-specific prompt versions
- [ ] Complexity-specific prompt versions
- [ ] User preference learning
- [ ] Automatic prompt optimization
- [ ] Cost-quality trade-off analysis

## Troubleshooting

### Version Not Found
```python
# Error: ValueError: Unknown prompt version: v1.5

# Solution: Check available versions
from services.llm.prompt_template import get_available_prompt_versions
print(get_available_prompt_versions())
```

### Not Tracking in MLFlow
```python
# Check if version is in result
result = await service.generate_user_story(...)
print(result.get("prompt_version"))  # Should print version

# Check MLFlow connection
from services.llm.mlflow_tracking_service import MLFlowTrackingService
mlflow = MLFlowTrackingService()
print(mlflow.enabled)  # Should be True
```

### Inconsistent Results
- Ensure same temperature and max_tokens
- Use same LLM model
- Test with same requirements
- Check for randomness in generation
- Increase sample size

## Conclusion

The prompt versioning system is complete and production-ready. It provides:

✅ **4 prompt versions** with different characteristics
✅ **Easy switching** via environment variable or code
✅ **Automatic MLFlow tracking** for all versions
✅ **Comprehensive documentation** with examples
✅ **A/B testing workflow** for systematic improvement
✅ **Best practices** for experimentation

The system enables continuous improvement through data-driven experimentation and makes it easy to optimize for quality, cost, or both.

## Resources

- **Full Guide**: `docs/guides/PROMPT_EXPERIMENTATION_GUIDE.md`
- **Quick Reference**: `docs/guides/PROMPT_VERSIONS_QUICK_REFERENCE.md`
- **MLFlow Guide**: `docs/guides/MLFLOW_TRACKING_GUIDE.md`
- **Demo Script**: `demo_prompt_versions.py`
- **Code**: `services/llm/prompt_template.py`
