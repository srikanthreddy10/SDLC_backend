"""Test that environment variables are loaded when uvicorn starts."""

import os
import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent
sys.path.insert(0, str(backend_path))

print("=" * 80)
print("UVICORN ENVIRONMENT LOADING TEST")
print("=" * 80)

# Simulate what happens when uvicorn starts
print("\n" + "-" * 80)
print("STEP 1: Check environment BEFORE importing main.py")
print("-" * 80)

prompt_version_before = os.getenv("PROMPT_VERSION")
print(f"os.getenv('PROMPT_VERSION'): {prompt_version_before}")

# Import main.py (this should load .env)
print("\n" + "-" * 80)
print("STEP 2: Import main.py (simulating uvicorn startup)")
print("-" * 80)

import main  # This should trigger load_dotenv()

# Check environment after import
print("\n" + "-" * 80)
print("STEP 3: Check environment AFTER importing main.py")
print("-" * 80)

prompt_version_after = os.getenv("PROMPT_VERSION")
print(f"os.getenv('PROMPT_VERSION'): {prompt_version_after}")

# Check what the service sees
print("\n" + "-" * 80)
print("STEP 4: Check what LLMChainService sees")
print("-" * 80)

from services.llm.llm_chain_service import LLMChainService

service = LLMChainService()
version = service._get_prompt_version()
print(f"service._get_prompt_version(): {version}")

# Check what the function returns
print("\n" + "-" * 80)
print("STEP 5: Check get_default_prompt_version()")
print("-" * 80)

from services.llm.prompt_template import get_default_prompt_version

default_version = get_default_prompt_version()
print(f"get_default_prompt_version(): {default_version}")

# Verify
print("\n" + "=" * 80)
print("VERIFICATION")
print("=" * 80)

env_file = backend_path.parent.parent / ".env"
expected_version = None
if env_file.exists():
    with open(env_file, 'r') as f:
        for line in f:
            if 'PROMPT_VERSION' in line and not line.strip().startswith('#'):
                expected_version = line.split('=')[1].strip()
                print(f"Expected from .env file: {expected_version}")
                break

if expected_version and version == expected_version:
    print(f"✓ SUCCESS: Service sees correct version ({version})")
else:
    print(f"✗ FAILED: Expected {expected_version}, got {version}")
    sys.exit(1)

print("\n" + "=" * 80)
print("TEST PASSED!")
print("=" * 80)
print("\nConclusion:")
print("  ✓ .env file is loaded when main.py is imported")
print("  ✓ os.getenv() sees the environment variables")
print("  ✓ LLMChainService gets the correct version")
print("  ✓ Uvicorn will load the correct prompt version")
