# Quick Guide: Switching Prompt Versions

## TL;DR

Change prompt version instantly without restarting the server:

```bash
# 1. Edit .env
PROMPT_VERSION=v2.0

# 2. Make API request
# The new version is used immediately!

# 3. Check MLFlow
# http://localhost:5000
```

## Available Versions

| Version | Description | Use Case |
|---------|-------------|----------|
| `v1.0` | Baseline with standard EARS guidelines | Default, well-tested |
| `v1.1` | Enhanced with strict quality requirements | Higher quality, more specific |
| `v1.2` | Compressed (30-40% fewer tokens) | Cost optimization |
| `v2.0` | Few-shot learning with examples | Best quality, higher cost |

## How to Switch

### Method 1: Edit .env (Recommended)

```bash
# Open .env file
nano .env

# Change this line:
PROMPT_VERSION=v2.0

# Save and exit
# Next API request uses v2.0 immediately!
```

### Method 2: Environment Variable

```bash
# Linux/macOS
export PROMPT_VERSION=v2.0

# Windows PowerShell
$env:PROMPT_VERSION="v2.0"

# Windows CMD
set PROMPT_VERSION=v2.0
```

### Method 3: Programmatic Override

```python
from services.llm.llm_chain_service import LLMChainService

# Always use v1.2 regardless of env var
service = LLMChainService(prompt_version="v1.2")
```

## Verification

### Check Current Version

```python
import os
print(f"Current version: {os.getenv('PROMPT_VERSION', 'v1.0')}")
```

### Check in MLFlow

1. Open http://localhost:5000
2. Click on latest run
3. Check `prompt_version` parameter
4. Should show your selected version

### Check in API Response

```python
result = await service.generate_user_story(...)
print(result["metadata"]["model_version"])
```

## A/B Testing Workflow

```bash
# Baseline experiment
echo "PROMPT_VERSION=v1.0" >> .env
# Generate 20 user stories
# Note average quality score

# Enhanced experiment  
echo "PROMPT_VERSION=v1.1" >> .env
# Generate 20 user stories
# Compare quality scores

# Few-shot experiment
echo "PROMPT_VERSION=v2.0" >> .env
# Generate 20 user stories
# Compare quality scores

# Analyze in MLFlow
# Compare metrics across versions
```

## Troubleshooting

### Version not changing?

**Check 1:** Verify .env file
```bash
cat .env | grep PROMPT_VERSION
```

**Check 2:** Verify environment variable
```python
import os
print(os.getenv("PROMPT_VERSION"))
```

**Check 3:** Check for explicit overrides
```python
# If service has explicit version, it takes precedence
service = LLMChainService(prompt_version="v1.0")  # Always v1.0
```

### MLFlow shows wrong version?

**Solution:** Check the generation result metadata
```python
result = await service.generate_user_story(...)
print(f"Version used: {result['metadata']['model_version']}")
```

## Best Practices

### 1. Start with Baseline
```bash
PROMPT_VERSION=v1.0  # Test first
```

### 2. Experiment Incrementally
```bash
v1.0 → v1.1 → v2.0  # One step at a time
```

### 3. Track in MLFlow
- Compare quality scores
- Compare generation times
- Compare costs

### 4. Document Findings
```markdown
## Experiment Results

- v1.0: 75% quality, 2s generation, $0.01
- v1.1: 82% quality, 2.5s generation, $0.012
- v2.0: 88% quality, 3s generation, $0.015

Winner: v1.1 (best quality/cost ratio)
```

## Version Comparison

### v1.0 (Baseline)
- ✅ Fast
- ✅ Low cost
- ⚠️ Basic quality
- Use for: High-volume, cost-sensitive

### v1.1 (Enhanced)
- ✅ Better quality
- ✅ More specific criteria
- ✅ Better error handling
- ⚠️ Slightly higher cost
- Use for: Production, balanced quality/cost

### v1.2 (Compressed)
- ✅ Lowest cost (30-40% reduction)
- ✅ Fast
- ⚠️ Slightly lower quality
- Use for: Cost optimization, high volume

### v2.0 (Few-shot)
- ✅ Best quality
- ✅ Most specific
- ✅ Best examples
- ⚠️ Highest cost
- ⚠️ Slower
- Use for: Critical features, quality-first

## Quick Commands

```bash
# Switch to baseline
sed -i 's/PROMPT_VERSION=.*/PROMPT_VERSION=v1.0/' .env

# Switch to enhanced
sed -i 's/PROMPT_VERSION=.*/PROMPT_VERSION=v1.1/' .env

# Switch to compressed
sed -i 's/PROMPT_VERSION=.*/PROMPT_VERSION=v1.2/' .env

# Switch to few-shot
sed -i 's/PROMPT_VERSION=.*/PROMPT_VERSION=v2.0/' .env
```

## Summary

✅ **No restart required** - Changes take effect immediately  
✅ **MLFlow tracking** - All versions tracked automatically  
✅ **Easy switching** - Just edit .env  
✅ **A/B testing** - Compare versions easily  

**Remember:** The version you set in `.env` is used for the next generation request!
