# Dynamic Prompt Version Loading - Fix Summary

## Problem

The prompt version (`user-story-prompt-v1`) was not changing in MLFlow tracking despite updating the `PROMPT_VERSION` environment variable in `.env`.

### Root Cause

The `LLMChainService` was caching the prompt version during initialization:

```python
# OLD CODE - Cached at initialization
def __init__(self, prompt_version: Optional[str] = None):
    self.prompt_version = prompt_version  # Set once, never updated
```

When the service was instantiated (typically at FastAPI startup), it would read the environment variable once and cache it. Subsequent changes to `.env` would not be picked up without restarting the entire application.

**Flow of the problem:**
1. FastAPI starts → `UserStoryGenerationService` created
2. `UserStoryGenerationService` creates `LLMChainService` 
3. `LLMChainService.__init__` reads `PROMPT_VERSION` env var → caches as `self.prompt_version`
4. User changes `.env` file: `PROMPT_VERSION=v2.0`
5. Next generation request → still uses cached `v1.1` ❌

## Solution

Changed the prompt version loading to be **dynamic** - reading from the environment variable at generation time rather than initialization time.

### Code Changes

#### 1. LLMChainService Initialization

```python
# NEW CODE - Store override but allow dynamic loading
def __init__(self, prompt_version: Optional[str] = None):
    # Store as override, but allow None for dynamic loading
    self._prompt_version_override = prompt_version
```

#### 2. Dynamic Version Resolution at Generation Time

```python
# NEW CODE - Read env var at generation time
async def generate_user_story(self, ...):
    # Get prompt version dynamically
    from services.llm.prompt_template import DEFAULT_PROMPT_VERSION
    import os
    
    # Priority: 1) explicit override, 2) current env var, 3) default
    current_prompt_version = (
        self._prompt_version_override 
        or os.getenv("PROMPT_VERSION")  # ← Read fresh from environment
        or DEFAULT_PROMPT_VERSION
    )
    
    # Create template with current version
    prompt_template = create_user_story_prompt_template(
        version=current_prompt_version
    )
```

#### 3. Enhanced dotenv Loading

```python
# NEW CODE - Force reload of environment variables
load_dotenv(env_file, override=True)  # override=True ensures fresh reads
```

## Benefits

### ✅ Immediate Effect
Changes to `PROMPT_VERSION` in `.env` take effect on the next generation request - no restart required.

### ✅ Backward Compatible
Explicit version overrides still work:
```python
service = LLMChainService(prompt_version="v1.2")  # Always uses v1.2
```

### ✅ MLFlow Tracking
Each generation is tracked with the correct prompt version:
```python
mlflow.log_param("prompt_version", "v2.0")  # Correct version logged
```

## Testing

### Test 1: Dynamic Loading
```bash
# Run the dynamic version test
python apps/backend/test_dynamic_prompt_version.py
```

**Expected output:**
```
✓ SUCCESS: Version changed from v1.1 to v2.0
  The service correctly picks up environment variable changes!
```

### Test 2: Generation Flow
```bash
# Run the generation flow test
python apps/backend/test_prompt_version_in_generation.py
```

**Expected output:**
```
✓ Prompt version changes are picked up dynamically
✓ No service restart required
✓ Each generation uses the current PROMPT_VERSION from environment
```

## Usage

### For Experimentation

1. **Edit `.env` file:**
   ```bash
   PROMPT_VERSION=v2.0
   ```

2. **Make API request:**
   ```bash
   curl -X POST http://localhost:8000/api/user-stories/generate \
     -H "Content-Type: application/json" \
     -d '{
       "requirement_text": "Users need GitHub OAuth",
       "domain": "authentication",
       "complexity": "medium",
       "requirement_type": "feature",
       "priority": "P1"
     }'
   ```

3. **Check MLFlow:**
   - Open http://localhost:5000
   - View the latest run
   - Verify `prompt_version` parameter shows `v2.0`

### For A/B Testing

Run multiple experiments with different versions:

```bash
# Experiment 1: Baseline
PROMPT_VERSION=v1.0
# Generate 10 user stories
# Check quality scores in MLFlow

# Experiment 2: Enhanced
PROMPT_VERSION=v1.1
# Generate 10 user stories
# Compare quality scores

# Experiment 3: Few-shot
PROMPT_VERSION=v2.0
# Generate 10 user stories
# Compare quality scores
```

## Version Priority

The system uses this priority order:

1. **Explicit override** (highest priority)
   ```python
   LLMChainService(prompt_version="v1.2")
   ```

2. **Environment variable** (dynamic)
   ```bash
   PROMPT_VERSION=v2.0  # in .env
   ```

3. **Default constant** (fallback)
   ```python
   DEFAULT_PROMPT_VERSION = "v1.0"
   ```

## Migration Notes

### Before (Cached)
```python
# Service created at startup
service = LLMChainService()  # Reads PROMPT_VERSION=v1.1

# User changes .env to v2.0

# Next generation
result = await service.generate_user_story(...)
# Still uses v1.1 ❌ (cached)
```

### After (Dynamic)
```python
# Service created at startup
service = LLMChainService()  # No caching

# User changes .env to v2.0

# Next generation
result = await service.generate_user_story(...)
# Uses v2.0 ✅ (reads fresh from env)
```

## Troubleshooting

### Issue: Version still not changing

**Check 1: Verify .env file location**
```bash
# Should be in project root
ls -la .env
```

**Check 2: Verify environment variable is set**
```python
import os
print(os.getenv("PROMPT_VERSION"))
```

**Check 3: Check for explicit overrides**
```python
# If service was created with explicit version, it takes precedence
service = LLMChainService(prompt_version="v1.0")  # Always v1.0
```

### Issue: MLFlow shows wrong version

**Check the generation result:**
```python
result = await service.generate_user_story(...)
print(result["metadata"]["model_version"])  # Should show current version
```

**Check MLFlow tracking:**
```python
# In user_story_generation_service.py
prompt_version = generation_result.get("prompt_version", "v1.0")
# This should now be dynamic
```

## Related Files

- `apps/backend/services/llm/llm_chain_service.py` - Dynamic version loading
- `apps/backend/services/llm/prompt_template.py` - Template registry
- `apps/backend/services/user_stories/user_story_generation_service.py` - MLFlow tracking
- `apps/backend/test_dynamic_prompt_version.py` - Unit tests
- `apps/backend/test_prompt_version_in_generation.py` - Integration tests

## Summary

The fix enables **hot-swapping** of prompt versions by reading the `PROMPT_VERSION` environment variable at generation time rather than caching it at initialization. This allows for rapid experimentation and A/B testing without service restarts.

**Key takeaway:** Change `.env`, make request, see new version in MLFlow immediately! 🚀
