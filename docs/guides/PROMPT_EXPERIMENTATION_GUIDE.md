# Prompt Template Experimentation Guide

## Overview

This guide explains how to experiment with multiple prompt templates to optimize user story generation quality. The system supports multiple prompt versions that can be easily switched, compared, and A/B tested.

## Available Prompt Versions

### v1.0 - Baseline (Default)
**Description**: Standard EARS guidelines with basic quality requirements

**Characteristics**:
- Standard EARS format instructions
- Basic guidelines (active voice, avoid vague terms)
- ~800 tokens

**Use Case**: Baseline for comparison

### v1.1 - Enhanced Quality
**Description**: Explicit quality instructions with strict EARS requirements

**Characteristics**:
- STRICT EARS format enforcement (WHEN/IF/WHILE + SHALL)
- Requires specific numeric values
- Mandates error handling and edge cases
- ~1000 tokens

**Use Case**: When you need high-quality, production-ready stories

### v1.2 - Compressed
**Description**: Fewer tokens (30-40% reduction) while maintaining quality

**Characteristics**:
- Condensed instructions
- Same requirements as v1.1 but more concise
- ~500 tokens

**Use Case**: Cost optimization, faster generation

### v2.0 - Few-Shot Learning
**Description**: Includes concrete examples for better learning

**Characteristics**:
- 2 complete example user stories
- Shows EARS format in practice
- ~1200 tokens

**Use Case**: Complex requirements, better quality through examples

## How to Use Different Prompt Versions

### Method 1: Environment Variable (Global Default)

Set the default prompt version for all generations:

```bash
# In .env file
PROMPT_VERSION=v1.1
```

All generations will use v1.1 unless explicitly overridden.

### Method 2: Per-Service Instance

Create a service with a specific prompt version:

```python
from services.llm.llm_chain_service import LLMChainService

# Use v1.1 for this service
llm_service = LLMChainService(prompt_version="v1.1")

# Use in generation service
from services.user_stories.user_story_generation_service import UserStoryGenerationService

generation_service = UserStoryGenerationService(llm_service=llm_service)

# All generations through this service will use v1.1
result = await generation_service.generate_user_story(
    requirement_text="Users need to log in",
    domain="auth",
    complexity="simple",
    requirement_type="feature",
    priority="P0",
)
```

### Method 3: Dynamic Switching

Switch between versions dynamically:

```python
# Create services for different versions
llm_v1_0 = LLMChainService(prompt_version="v1.0")
llm_v1_1 = LLMChainService(prompt_version="v1.1")
llm_v2_0 = LLMChainService(prompt_version="v2.0")

# Use different versions for different requirements
service_v1_0 = UserStoryGenerationService(llm_service=llm_v1_0)
service_v1_1 = UserStoryGenerationService(llm_service=llm_v1_1)
service_v2_0 = UserStoryGenerationService(llm_service=llm_v2_0)

# Generate with v1.0
result_v1_0 = await service_v1_0.generate_user_story(...)

# Generate with v1.1
result_v1_1 = await service_v1_1.generate_user_story(...)

# Generate with v2.0
result_v2_0 = await service_v2_0.generate_user_story(...)
```

## Comparing Prompt Versions

### Using MLFlow UI

1. **Start MLFlow server**:
   ```bash
   mlflow server --host 0.0.0.0 --port 5000
   ```

2. **Generate stories with different versions**:
   ```python
   # Generate 10 stories with v1.0
   for i in range(10):
       await service_v1_0.generate_user_story(...)
   
   # Generate 10 stories with v1.1
   for i in range(10):
       await service_v1_1.generate_user_story(...)
   ```

3. **View in MLFlow UI** (http://localhost:5000):
   - Navigate to "Experiments"
   - See separate experiments: `prompt-v1.0`, `prompt-v1.1`
   - Compare metrics side-by-side

4. **Compare Metrics**:
   - Overall quality score
   - EARS compliance score
   - Specificity score
   - Completeness score
   - Generation time
   - Token count
   - Cost

### Programmatic Comparison

```python
from services.llm.prompt_template import get_available_prompt_versions

# List all available versions
versions = get_available_prompt_versions()
for version, description in versions.items():
    print(f"{version}: {description}")

# Output:
# v1.0: Baseline prompt with standard EARS guidelines
# v1.1: Enhanced with explicit quality instructions and strict EARS requirements
# v1.2: Compressed version with fewer tokens (30-40% reduction)
# v2.0: Few-shot learning with concrete examples
```

## A/B Testing Workflow

### Step 1: Define Test Hypothesis

Example: "v1.1 will produce 20% higher quality scores than v1.0"

### Step 2: Run Parallel Tests

```python
import asyncio
from typing import List

async def run_ab_test(
    requirements: List[dict],
    version_a: str = "v1.0",
    version_b: str = "v1.1",
) -> dict:
    """Run A/B test comparing two prompt versions."""
    
    # Create services
    service_a = UserStoryGenerationService(
        llm_service=LLMChainService(prompt_version=version_a)
    )
    service_b = UserStoryGenerationService(
        llm_service=LLMChainService(prompt_version=version_b)
    )
    
    results_a = []
    results_b = []
    
    # Generate with both versions
    for req in requirements:
        result_a = await service_a.generate_user_story(**req)
        result_b = await service_b.generate_user_story(**req)
        
        results_a.append(result_a)
        results_b.append(result_b)
    
    # Calculate averages
    avg_quality_a = sum(r["quality_scores"]["overall_quality_score"] for r in results_a) / len(results_a)
    avg_quality_b = sum(r["quality_scores"]["overall_quality_score"] for r in results_b) / len(results_b)
    
    return {
        "version_a": version_a,
        "version_b": version_b,
        "avg_quality_a": avg_quality_a,
        "avg_quality_b": avg_quality_b,
        "improvement": ((avg_quality_b - avg_quality_a) / avg_quality_a) * 100,
    }

# Run test
requirements = [
    {"requirement_text": "Users need to log in", "domain": "auth", ...},
    {"requirement_text": "Process payments", "domain": "payment", ...},
    # ... more requirements
]

results = await run_ab_test(requirements)
print(f"Version A ({results['version_a']}): {results['avg_quality_a']:.2f}")
print(f"Version B ({results['version_b']}): {results['avg_quality_b']:.2f}")
print(f"Improvement: {results['improvement']:.1f}%")
```

### Step 3: Analyze Results in MLFlow

1. Open MLFlow UI
2. Select experiments for both versions
3. Compare:
   - Mean quality scores
   - Standard deviation
   - Min/max scores
   - Cost per generation
   - Generation time

### Step 4: Statistical Significance

```python
from scipy import stats

def calculate_significance(scores_a: List[float], scores_b: List[float]) -> dict:
    """Calculate statistical significance using t-test."""
    t_stat, p_value = stats.ttest_ind(scores_a, scores_b)
    
    return {
        "t_statistic": t_stat,
        "p_value": p_value,
        "significant": p_value < 0.05,  # 95% confidence
        "interpretation": "Significant difference" if p_value < 0.05 else "No significant difference"
    }

# Example usage
scores_v1_0 = [0.75, 0.78, 0.72, 0.80, 0.76]
scores_v1_1 = [0.85, 0.88, 0.82, 0.90, 0.86]

result = calculate_significance(scores_v1_0, scores_v1_1)
print(f"P-value: {result['p_value']:.4f}")
print(f"Result: {result['interpretation']}")
```

## Creating New Prompt Versions

### Step 1: Add to prompt_template.py

```python
# In apps/backend/services/llm/prompt_template.py

# Add new system prompt
SYSTEM_PROMPT_V1_3 = """Your new prompt here..."""

# Add new human message
HUMAN_MESSAGE_V1_3 = """Your new message here..."""

# Register in PROMPT_TEMPLATES
PROMPT_TEMPLATES["v1.3"] = {
    "system": SYSTEM_PROMPT_V1_3,
    "human": HUMAN_MESSAGE_V1_3,
    "description": "Your description here",
}
```

### Step 2: Test the New Version

```python
# Test new version
llm_service = LLMChainService(prompt_version="v1.3")
service = UserStoryGenerationService(llm_service=llm_service)

result = await service.generate_user_story(
    requirement_text="Test requirement",
    domain="test",
    complexity="simple",
    requirement_type="feature",
    priority="P0",
)

print(f"Quality Score: {result['quality_scores']['overall_quality_score']}")
```

### Step 3: Compare with Baseline

Run A/B test against v1.0 or current best version.

## Best Practices

### 1. Always Compare Against Baseline
- Keep v1.0 as your baseline
- Compare all new versions against it
- Track improvement percentage

### 2. Use Sufficient Sample Size
- Minimum 20-30 generations per version
- More samples = more reliable results
- Use diverse requirements (different domains, complexities)

### 3. Track Multiple Metrics
Don't just look at overall quality:
- EARS compliance
- Specificity
- Completeness
- Generation time
- Cost
- User satisfaction (if available)

### 4. Document Changes
For each new version, document:
- What changed from previous version
- Why the change was made
- Expected improvement
- Actual results

### 5. Gradual Rollout
When deploying a new version:
1. Test with 10% of traffic
2. Monitor for 24 hours
3. Increase to 50% if successful
4. Full rollout after 48 hours

## Troubleshooting

### Version Not Found Error

```python
# Error: ValueError: Unknown prompt version: v1.5

# Solution: Check available versions
from services.llm.prompt_template import get_available_prompt_versions
print(get_available_prompt_versions())
```

### MLFlow Not Tracking Version

```python
# Check if prompt_version is in generation result
result = await service.generate_user_story(...)
print(result.get("prompt_version"))  # Should print version number
```

### Inconsistent Results

- Ensure same temperature and max_tokens
- Use same LLM model
- Test with same requirements
- Check for randomness in generation

## Example: Complete Experimentation Workflow

```python
import asyncio
from typing import List, Dict

async def complete_experiment() -> None:
    """Complete experimentation workflow."""
    
    # 1. Define test requirements
    test_requirements = [
        {"requirement_text": "Users need to log in", "domain": "auth", "complexity": "simple", "requirement_type": "feature", "priority": "P0"},
        {"requirement_text": "Process credit card payments", "domain": "payment", "complexity": "complex", "requirement_type": "feature", "priority": "P0"},
        # Add 20-30 more...
    ]
    
    # 2. Test all versions
    versions = ["v1.0", "v1.1", "v1.2", "v2.0"]
    results = {}
    
    for version in versions:
        print(f"\nTesting {version}...")
        service = UserStoryGenerationService(
            llm_service=LLMChainService(prompt_version=version)
        )
        
        version_results = []
        for req in test_requirements:
            result = await service.generate_user_story(**req)
            version_results.append(result)
        
        # Calculate metrics
        avg_quality = sum(r["quality_scores"]["overall_quality_score"] for r in version_results) / len(version_results)
        avg_time = sum(r["metadata"]["generation_time_ms"] for r in version_results) / len(version_results)
        
        results[version] = {
            "avg_quality": avg_quality,
            "avg_time": avg_time,
            "results": version_results,
        }
        
        print(f"  Avg Quality: {avg_quality:.2f}")
        print(f"  Avg Time: {avg_time:.0f}ms")
    
    # 3. Find best version
    best_version = max(results.items(), key=lambda x: x[1]["avg_quality"])
    print(f"\n🏆 Best Version: {best_version[0]}")
    print(f"   Quality Score: {best_version[1]['avg_quality']:.2f}")
    
    # 4. View in MLFlow
    print("\n📊 View detailed results in MLFlow:")
    print("   http://localhost:5000")

# Run experiment
asyncio.run(complete_experiment())
```

## Next Steps

1. **Implement Automatic A/B Testing** (Task 45)
   - Traffic routing
   - Statistical significance testing
   - Automatic winner promotion

2. **Add More Prompt Versions**
   - Domain-specific prompts
   - Complexity-specific prompts
   - Few-shot with more examples

3. **Optimize Costs**
   - Test compressed versions
   - Measure token usage
   - Calculate ROI

4. **Continuous Improvement**
   - Weekly experiments
   - Track trends over time
   - Iterate based on feedback
