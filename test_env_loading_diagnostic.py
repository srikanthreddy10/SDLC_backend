"""Diagnostic test to understand environment variable loading."""

import os
import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent
sys.path.insert(0, str(backend_path))

print("=" * 80)
print("ENVIRONMENT VARIABLE LOADING DIAGNOSTIC")
print("=" * 80)

# Test 1: Check .env file content
print("\n" + "-" * 80)
print("TEST 1: Check .env file content")
print("-" * 80)

env_file = backend_path.parent.parent / ".env"
print(f"Looking for .env at: {env_file}")
print(f"File exists: {env_file.exists()}")

if env_file.exists():
    with open(env_file, 'r') as f:
        for line in f:
            if 'PROMPT_VERSION' in line and not line.strip().startswith('#'):
                print(f"Found in .env: {line.strip()}")

# Test 2: Check os.getenv BEFORE loading dotenv
print("\n" + "-" * 80)
print("TEST 2: Check os.getenv() BEFORE loading dotenv")
print("-" * 80)

prompt_version_before = os.getenv("PROMPT_VERSION")
print(f"os.getenv('PROMPT_VERSION'): {prompt_version_before}")

# Test 3: Load dotenv and check again
print("\n" + "-" * 80)
print("TEST 3: Load dotenv and check os.getenv() AFTER")
print("-" * 80)

from dotenv import load_dotenv
load_dotenv(env_file, override=True)

prompt_version_after = os.getenv("PROMPT_VERSION")
print(f"os.getenv('PROMPT_VERSION'): {prompt_version_after}")

# Test 4: Check what prompt_template.py sees
print("\n" + "-" * 80)
print("TEST 4: Check what prompt_template.py DEFAULT_PROMPT_VERSION is")
print("-" * 80)

from services.llm.prompt_template import DEFAULT_PROMPT_VERSION
print(f"DEFAULT_PROMPT_VERSION constant: {DEFAULT_PROMPT_VERSION}")

# Test 5: Check what LLMChainService._get_prompt_version() returns
print("\n" + "-" * 80)
print("TEST 5: Check what LLMChainService._get_prompt_version() returns")
print("-" * 80)

from services.llm.llm_chain_service import LLMChainService

service = LLMChainService()
version = service._get_prompt_version()
print(f"service._get_prompt_version(): {version}")

# Test 6: Change env var and check again
print("\n" + "-" * 80)
print("TEST 6: Change PROMPT_VERSION and check again")
print("-" * 80)

os.environ["PROMPT_VERSION"] = "v2.0"
version_after_change = service._get_prompt_version()
print(f"After setting to v2.0: {version_after_change}")

# Test 7: Check if there's a cached value somewhere
print("\n" + "-" * 80)
print("TEST 7: Check for any caching issues")
print("-" * 80)

print(f"service._prompt_version_override: {service._prompt_version_override}")
print(f"os.getenv('PROMPT_VERSION'): {os.getenv('PROMPT_VERSION')}")
print(f"DEFAULT_PROMPT_VERSION: {DEFAULT_PROMPT_VERSION}")

print("\n" + "=" * 80)
print("DIAGNOSTIC COMPLETE")
print("=" * 80)
