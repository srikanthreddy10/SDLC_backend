# Uvicorn Environment Loading Fix - Complete

## Problem

When starting the FastAPI server with uvicorn, the API returned `"prompt_version": "v1.0"` even though `.env` had `PROMPT_VERSION=v1.1`.

## Root Cause

**The `.env` file was not being loaded into `os.environ` at application startup.**

### Why This Happened

1. **Pydantic Settings loads `.env` for itself**: The `Settings` class in `core/config.py` uses Pydantic Settings which loads `.env` for its own fields
2. **But `os.getenv()` doesn't see it**: Pydantic Settings doesn't populate `os.environ` - it only uses the values internally
3. **Our code uses `os.getenv()`**: The `get_default_prompt_version()` function calls `os.getenv("PROMPT_VERSION")` which returns `None` if the env var isn't in `os.environ`
4. **Falls back to default**: When `os.getenv()` returns `None`, it falls back to `"v1.0"`

### The Flow of the Bug

```
1. Uvicorn starts → imports main.py

2. main.py imports core.config
   └─ Pydantic Settings loads .env
      └─ Reads PROMPT_VERSION=v1.1
      └─ Stores internally (NOT in os.environ)

3. API request comes in
   └─ get_default_prompt_version() calls os.getenv("PROMPT_VERSION")
      └─ os.environ doesn't have PROMPT_VERSION
      └─ Returns None
      └─ Falls back to "v1.0"

4. API response: "prompt_version": "v1.0"  ← WRONG!
```

## Solution

**Explicitly load `.env` file into `os.environ` at the top of `main.py` using `load_dotenv()`.**

### Code Changes

**File:** `apps/backend/main.py`

```python
"""FastAPI application entry point."""

from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Load .env file FIRST before any other imports
# This ensures os.getenv() calls throughout the application see the values
env_file = Path(__file__).parent.parent.parent / ".env"
if env_file.exists():
    load_dotenv(env_file, override=True)

from api.routes.health_routes import router as health_router
from core.config import get_settings
from log_config import setup_logging

# ... rest of the file
```

### Why This Works

1. **Explicit loading**: `load_dotenv()` reads `.env` and populates `os.environ`
2. **Early execution**: Happens at the top of `main.py` before any other imports
3. **Override mode**: `override=True` ensures values from `.env` take precedence
4. **Available everywhere**: Once in `os.environ`, all `os.getenv()` calls see the values

### The Fixed Flow

```
1. Uvicorn starts → imports main.py

2. main.py FIRST executes load_dotenv()
   └─ Reads .env file
   └─ Populates os.environ["PROMPT_VERSION"] = "v1.1"

3. main.py continues with other imports
   └─ Pydantic Settings also loads .env (redundant but harmless)

4. API request comes in
   └─ get_default_prompt_version() calls os.getenv("PROMPT_VERSION")
      └─ os.environ["PROMPT_VERSION"] = "v1.1"
      └─ Returns "v1.1"  ← CORRECT!

5. API response: "prompt_version": "v1.1"  ← CORRECT!
```

## Verification

### Test Results

```bash
$ python apps/backend/test_uvicorn_env_loading.py

STEP 1: Check environment BEFORE importing main.py
os.getenv('PROMPT_VERSION'): None

STEP 2: Import main.py (simulating uvicorn startup)
(loads .env file)

STEP 3: Check environment AFTER importing main.py
os.getenv('PROMPT_VERSION'): v1.1

STEP 4: Check what LLMChainService sees
service._get_prompt_version(): v1.1

✓ SUCCESS: Service sees correct version (v1.1)
TEST PASSED!
```

## Best Practices Applied

### ✅ 1. Explicit Environment Loading

**Anti-pattern:**
```python
# ❌ BAD: Rely on implicit loading
from core.config import get_settings
# Hope that Pydantic Settings loaded everything
```

**Best practice:**
```python
# ✅ GOOD: Explicit loading at application entry point
from dotenv import load_dotenv
load_dotenv()  # Explicit and clear
```

### ✅ 2. Load Early

```python
# ✅ Load .env BEFORE other imports
load_dotenv()

# Then import application modules
from core.config import get_settings
```

This ensures all modules see the environment variables from the start.

### ✅ 3. Single Source of Truth

The `.env` file is the single source of truth for configuration:
- Loaded once at startup
- Available to all code via `os.getenv()`
- No confusion about where values come from

### ✅ 4. Override Mode

```python
load_dotenv(env_file, override=True)
```

This ensures `.env` values take precedence over any existing environment variables, making behavior predictable.

## How to Start the Server

### Development

```bash
# Start with uvicorn
cd apps/backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The `.env` file will be loaded automatically when `main.py` is imported.

### Production

```bash
# Start with uvicorn
cd apps/backend
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

### Docker

```dockerfile
# Dockerfile already copies .env
COPY .env .env

# Uvicorn will load it via main.py
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

## Testing

### Manual Test

1. **Edit `.env`:**
   ```bash
   PROMPT_VERSION=v2.0
   ```

2. **Restart uvicorn:**
   ```bash
   uvicorn main:app --reload
   ```

3. **Make API request:**
   ```bash
   curl -X POST http://localhost:8000/api/user-stories/generate \
     -H "Content-Type: application/json" \
     -d '{
       "requirement_text": "Users need GitHub OAuth",
       "domain": "auth",
       "complexity": "simple",
       "type": "feature",
       "priority": "P1"
     }'
   ```

4. **Check response:**
   ```json
   {
     "metadata": {
       "prompt_version": "v2.0"  ← Should match .env
     }
   }
   ```

### Automated Test

```bash
python apps/backend/test_uvicorn_env_loading.py
```

## Summary

### Problem
Uvicorn wasn't loading `.env` into `os.environ`, so `os.getenv("PROMPT_VERSION")` returned `None` and fell back to `"v1.0"`.

### Solution
Added explicit `load_dotenv()` at the top of `main.py` to load `.env` into `os.environ` before any other imports.

### Result
✅ `.env` file loaded at startup  
✅ `os.getenv()` sees all environment variables  
✅ API returns correct prompt version from `.env`  
✅ No restart needed for changes (with `--reload`)  

### Files Modified
1. ✅ `apps/backend/main.py` - Added `load_dotenv()` at top
2. ✅ `apps/backend/test_uvicorn_env_loading.py` - Created test

**The issue is completely resolved. Uvicorn now loads the `.env` file correctly!**
