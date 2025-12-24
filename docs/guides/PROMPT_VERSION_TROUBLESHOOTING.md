# Prompt Version Troubleshooting Guide

## Issue: Changed PROMPT_VERSION in .env but MLFlow still shows v1.0

### Problem

You updated `PROMPT_VERSION=v1.1` in the `.env` file, but MLFlow is still tracking generations with `v1.0`.

### Root Cause

The `prompt_template.py` module loads the environment variable at import time. If your application was already running, it won't pick up the new value until restarted.

### Solution

**Option 1: Restart the Application (Recommended)**

```bash
# Stop your application
# Then start it again

# For development server:
uvicorn main:app --reload

# For production:
systemctl restart your-service
```

**Option 2: Explicitly Pass Version (No Restart Needed)**

```python
from services.llm.llm_chain_service import LLMChainService
from services.user_stories.user_story_generation_service import UserStoryGenerationService

# Create service with explicit version
llm_service = LLMChainService(prompt_version="v1.1")
generation_service = UserStoryGenerationService(llm_service=llm_service)

# All generations will use v1.1
result = await generation_service.generate_user_story(...)
```

## Verification

### Test Current Version

Run the test script to verify which version is being used:

```bash
cd apps/backend
source .venv/Scripts/activate  # Linux/macOS/Git Bash
# or
.venv\Scripts\activate  # Windows CMD

python test_prompt_version.py
```

Expected output:
```
✓ Module loaded version: v1.1
  This is the version that will be used by default
```

### Check MLFlow

1. Generate a user story
2. Open MLFlow UI: http://localhost:5000
3. Check the experiment name:
   - Should be `prompt-v1.1` (not `prompt-v1.0`)
4. Check the parameters:
   - `prompt_version` should be `v1.1`

## How It Works

### Environment Variable Loading

The `prompt_template.py` module now loads the `.env` file automatically:

```python
# In prompt_template.py
from dotenv import load_dotenv
from pathlib import Path

# Load .env file from project root
env_file = Path(__file__).parent.parent.parent.parent.parent / ".env"
if env_file.exists():
    load_dotenv(env_file)

# Get version from environment
DEFAULT_PROMPT_VERSION = os.getenv("PROMPT_VERSION", "v1.0")
```

### Version Priority

The version is determined in this order:

1. **Explicit parameter** (highest priority)
   ```python
   LLMChainService(prompt_version="v1.2")
   ```

2. **Environment variable** (from .env)
   ```bash
   PROMPT_VERSION=v1.1
   ```

3. **Default fallback** (lowest priority)
   ```python
   DEFAULT_PROMPT_VERSION = "v1.0"
   ```

## Common Issues

### Issue 1: Version Not Changing After Restart

**Symptom**: Restarted application but still using old version

**Cause**: Multiple `.env` files or wrong file being loaded

**Solution**:
```bash
# Check which .env file is being used
python -c "from pathlib import Path; print(Path(__file__).parent.parent / '.env')"

# Verify PROMPT_VERSION is in the file
grep PROMPT_VERSION .env
```

### Issue 2: Different Versions in Different Services

**Symptom**: Some services use v1.0, others use v1.1

**Cause**: Services created before/after restart or with different parameters

**Solution**: Ensure all services are created after restart or use explicit version:
```python
# Create all services with same version
llm_service = LLMChainService(prompt_version="v1.1")
service1 = UserStoryGenerationService(llm_service=llm_service)
service2 = AnotherService(llm_service=llm_service)
```

### Issue 3: MLFlow Shows Wrong Experiment

**Symptom**: Generations appear in `prompt-v1.0` instead of `prompt-v1.1`

**Cause**: Version not being passed to MLFlow tracking

**Solution**: Verify the generation result includes prompt_version:
```python
result = await service.generate_user_story(...)
print(f"Prompt version used: {result.get('prompt_version')}")
```

## Best Practices

### 1. Always Restart After .env Changes

```bash
# Update .env
echo "PROMPT_VERSION=v1.1" >> .env

# Restart application
# ... restart command ...

# Verify
python test_prompt_version.py
```

### 2. Use Explicit Versions for Testing

```python
# Test different versions without changing .env
for version in ["v1.0", "v1.1", "v1.2", "v2.0"]:
    llm = LLMChainService(prompt_version=version)
    service = UserStoryGenerationService(llm_service=llm)
    result = await service.generate_user_story(...)
    print(f"{version}: {result['quality_scores']['overall_quality_score']}")
```

### 3. Document Version in Code

```python
# Good: Clear which version is being used
llm_service = LLMChainService(prompt_version="v1.1")  # Using enhanced quality prompt

# Bad: Unclear which version
llm_service = LLMChainService()  # Which version?
```

### 4. Check Version in Logs

```python
from services.llm.prompt_template import DEFAULT_PROMPT_VERSION
logger.info(f"Using prompt version: {DEFAULT_PROMPT_VERSION}")
```

## Quick Reference

### Check Current Version
```bash
python test_prompt_version.py
```

### Change Version
```bash
# Edit .env
PROMPT_VERSION=v1.1

# Restart application
```

### Use Specific Version (No Restart)
```python
llm_service = LLMChainService(prompt_version="v1.1")
```

### Verify in MLFlow
```
http://localhost:5000
→ Check experiment name: prompt-v1.1
→ Check parameters: prompt_version = v1.1
```

## Summary

✅ **Fixed**: Added `python-dotenv` to load `.env` file in `prompt_template.py`
✅ **Test**: Run `python test_prompt_version.py` to verify
✅ **Restart**: Always restart application after changing `.env`
✅ **Override**: Can pass explicit version without restart

The system now correctly picks up the `PROMPT_VERSION` from `.env` and tracks it in MLFlow!
