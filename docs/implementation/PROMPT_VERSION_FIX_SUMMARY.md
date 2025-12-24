# Prompt Version Dynamic Loading - Fix Complete ✅

## Issue

The prompt version displayed in MLFlow (`user-story-prompt-v1`) was not changing despite updating the `PROMPT_VERSION` environment variable in `.env`.

## Root Cause

The `LLMChainService` was **caching** the prompt version during initialization:

```python
# BEFORE (Cached)
def __init__(self, prompt_version=None):
    self.prompt_version = prompt_version  # ❌ Cached once at startup
```

This meant:
- Service reads `PROMPT_VERSION` at FastAPI startup
- Value is cached in `self.prompt_version`
- Changing `.env` has no effect until server restart
- MLFlow always shows the cached version

## Solution

Changed to **dynamic loading** - read the environment variable at generation time:

```python
# AFTER (Dynamic)
def __init__(self, prompt_version=None):
    self._prompt_version_override = prompt_version  # ✅ Store override only

async def generate_user_story(self, ...):
    # ✅ Read fresh from environment at generation time
    current_prompt_version = (
        self._prompt_version_override 
        or os.getenv("PROMPT_VERSION")  # Fresh read!
        or DEFAULT_PROMPT_VERSION
    )
```

## Changes Made

### 1. `apps/backend/services/llm/llm_chain_service.py`

**Changed initialization:**
```python
# Store as override, not cache
self._prompt_version_override = prompt_version
```

**Added dynamic loading in `generate_user_story()`:**
```python
# Read environment variable at generation time
current_prompt_version = (
    self._prompt_version_override 
    or os.getenv("PROMPT_VERSION") 
    or DEFAULT_PROMPT_VERSION
)
```

### 2. `apps/backend/services/llm/prompt_template.py`

**Enhanced dotenv loading:**
```python
# Force reload of environment variables
load_dotenv(env_file, override=True)
```

### 3. Test Files Created

- `test_dynamic_prompt_version.py` - Unit tests for dynamic loading
- `test_prompt_version_in_generation.py` - Integration tests

### 4. Documentation Created

- `DYNAMIC_PROMPT_VERSION_FIX.md` - Detailed technical explanation
- `PROMPT_VERSION_QUICK_SWITCH.md` - User guide for switching versions

## Verification

### Test Results

```bash
$ python apps/backend/test_dynamic_prompt_version.py

✓ SUCCESS: Version changed from v1.1 to v2.0
  The service correctly picks up environment variable changes!

ALL TESTS PASSED!
```

### How to Verify

1. **Edit `.env`:**
   ```bash
   PROMPT_VERSION=v2.0
   ```

2. **Generate user story:**
   ```bash
   curl -X POST http://localhost:8000/api/user-stories/generate \
     -H "Content-Type: application/json" \
     -d '{"requirement_text": "Test", ...}'
   ```

3. **Check MLFlow:**
   - Open http://localhost:5000
   - View latest run
   - Verify `prompt_version` parameter shows `v2.0` ✅

## Benefits

### ✅ Immediate Effect
Changes to `.env` take effect on next request - no restart needed

### ✅ A/B Testing
Easy to compare prompt versions:
```bash
PROMPT_VERSION=v1.0  # Generate 10 stories
PROMPT_VERSION=v2.0  # Generate 10 stories
# Compare in MLFlow
```

### ✅ Backward Compatible
Explicit overrides still work:
```python
service = LLMChainService(prompt_version="v1.2")  # Always v1.2
```

### ✅ MLFlow Tracking
Each generation tracked with correct version

## Usage

### Quick Switch

```bash
# Edit .env
PROMPT_VERSION=v2.0

# Make request
# New version used immediately!
```

### Available Versions

- `v1.0` - Baseline (standard EARS)
- `v1.1` - Enhanced (strict quality requirements)
- `v1.2` - Compressed (30-40% fewer tokens)
- `v2.0` - Few-shot (with examples)

## Testing

### Run Tests

```bash
# Unit tests
python apps/backend/test_dynamic_prompt_version.py

# Integration tests
python apps/backend/test_prompt_version_in_generation.py
```

### Expected Output

```
✓ SUCCESS: Version changed from v1.1 to v2.0
✓ Prompt version changes are picked up dynamically
✓ No service restart required
```

## Files Modified

1. `apps/backend/services/llm/llm_chain_service.py` - Dynamic loading logic
2. `apps/backend/services/llm/prompt_template.py` - Enhanced dotenv loading

## Files Created

1. `apps/backend/test_dynamic_prompt_version.py` - Unit tests
2. `apps/backend/test_prompt_version_in_generation.py` - Integration tests
3. `apps/backend/docs/implementation/DYNAMIC_PROMPT_VERSION_FIX.md` - Technical docs
4. `apps/backend/docs/guides/PROMPT_VERSION_QUICK_SWITCH.md` - User guide
5. `apps/backend/docs/implementation/PROMPT_VERSION_FIX_SUMMARY.md` - This file

## Troubleshooting

### Issue: Version still not changing

**Check environment variable:**
```bash
cat .env | grep PROMPT_VERSION
```

**Check in Python:**
```python
import os
print(os.getenv("PROMPT_VERSION"))
```

**Check for explicit override:**
```python
# If service has explicit version, it takes precedence
service = LLMChainService(prompt_version="v1.0")
```

## Summary

The fix enables **hot-swapping** of prompt versions without server restart:

- ✅ Edit `.env` → immediate effect
- ✅ No caching → always fresh
- ✅ MLFlow tracking → correct version
- ✅ A/B testing → easy comparison

**Before:** Change `.env` → restart server → test  
**After:** Change `.env` → test immediately! 🚀

## Next Steps

1. ✅ Fix implemented and tested
2. ✅ Documentation created
3. ✅ Tests passing
4. 🎯 Ready for experimentation!

Try different versions and compare results in MLFlow!
