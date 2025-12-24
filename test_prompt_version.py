"""Test script to verify prompt version is being picked up correctly."""

import os
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

print("=" * 80)
print("Prompt Version Configuration Test")
print("=" * 80)
print()

# Test 1: Check environment variable (before loading .env)
print("Test 1: Environment Variable (before module import)")
print("-" * 80)
prompt_version_env = os.getenv("PROMPT_VERSION")
print(f"PROMPT_VERSION from os.getenv(): {prompt_version_env}")
print("(This is expected to be None if .env not loaded yet)")
print()

# Test 2: Check prompt_template module
print("Test 2: Prompt Template Module")
print("-" * 80)
from services.llm.prompt_template import DEFAULT_PROMPT_VERSION
print(f"DEFAULT_PROMPT_VERSION from module: {DEFAULT_PROMPT_VERSION}")
print()

# Test 3: Check what version will be used
print("Test 3: Verification")
print("-" * 80)
print(f"✓ Module loaded version: {DEFAULT_PROMPT_VERSION}")
print(f"  This is the version that will be used by default")
print()

# Test 4: Test creating a template
print("Test 4: Create Template with Default Version")
print("-" * 80)
from services.llm.prompt_template import create_user_story_prompt_template
try:
    template = create_user_story_prompt_template()
    print(f"✓ Template created successfully with version: {DEFAULT_PROMPT_VERSION}")
except Exception as e:
    print(f"✗ Failed to create template: {e}")
print()

# Test 5: Test creating template with explicit version
print("Test 5: Create Template with Explicit Version")
print("-" * 80)
test_version = "v1.1"
try:
    template = create_user_story_prompt_template(version=test_version)
    print(f"✓ Template created successfully with version: {test_version}")
except Exception as e:
    print(f"✗ Failed to create template: {e}")
print()

# Test 6: Test LLM chain service
print("Test 6: LLM Chain Service")
print("-" * 80)
from services.llm.llm_chain_service import LLMChainService
try:
    # Create with default (should use env var)
    llm_default = LLMChainService()
    print(f"✓ LLM service created with prompt_version: {llm_default.prompt_version}")
    
    # Create with explicit version
    llm_explicit = LLMChainService(prompt_version="v1.1")
    print(f"✓ LLM service created with explicit version: {llm_explicit.prompt_version}")
except Exception as e:
    print(f"✗ Failed to create LLM service: {e}")
print()

# Test 7: Summary
print("=" * 80)
print("Summary")
print("=" * 80)
print()
print(f"✓ Current prompt version: {DEFAULT_PROMPT_VERSION}")
print()
print("This version will be used for all generations unless explicitly overridden.")
print()
print("To change the default version:")
print("1. Update PROMPT_VERSION in .env")
print("2. Restart the application")
print()
print("To use a specific version without changing .env:")
print("   llm_service = LLMChainService(prompt_version='v1.2')")
print()
print("Available versions: v1.0, v1.1, v1.2, v2.0")
print()

print("=" * 80)
