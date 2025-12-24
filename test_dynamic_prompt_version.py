"""Test script to verify dynamic prompt version loading.

This script tests that changing the PROMPT_VERSION environment variable
takes effect immediately without requiring service restart.
"""

import os
import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent
sys.path.insert(0, str(backend_path))

from dotenv import load_dotenv

# Load .env file
env_file = backend_path.parent.parent / ".env"
load_dotenv(env_file, override=True)

from services.llm.llm_chain_service import LLMChainService
from services.llm.prompt_template import get_available_prompt_versions, get_default_prompt_version


def test_dynamic_prompt_version():
    """Test that prompt version changes dynamically."""
    
    print("=" * 80)
    print("DYNAMIC PROMPT VERSION TEST")
    print("=" * 80)
    
    # Show available versions
    print("\nAvailable prompt versions:")
    for version, description in get_available_prompt_versions().items():
        print(f"  {version}: {description}")
    
    # Show current env var
    current_env = os.getenv("PROMPT_VERSION", "not set")
    print(f"\nCurrent PROMPT_VERSION in .env: {current_env}")
    print(f"get_default_prompt_version(): {get_default_prompt_version()}")
    
    # Create service once (simulating long-running service)
    print("\n" + "-" * 80)
    print("Creating LLMChainService (simulating long-running service)...")
    service = LLMChainService()
    
    # Test 1: Use current env var
    print("\n" + "-" * 80)
    print("TEST 1: Using current environment variable")
    print("-" * 80)
    
    # Simulate what happens during generation
    from services.llm.prompt_template import create_user_story_prompt_template
    
    # Get version dynamically (same logic as in generate_user_story)
    test_version_1 = service._get_prompt_version()
    print(f"Resolved prompt version: {test_version_1}")
    
    try:
        template_1 = create_user_story_prompt_template(version=test_version_1)
        print(f"✓ Successfully created template for version: {test_version_1}")
    except Exception as e:
        print(f"✗ Failed to create template: {e}")
        return False
    
    # Test 2: Change env var and test again (without recreating service)
    print("\n" + "-" * 80)
    print("TEST 2: Changing PROMPT_VERSION environment variable")
    print("-" * 80)
    
    new_version = "v2.0" if test_version_1 != "v2.0" else "v1.0"
    print(f"Setting PROMPT_VERSION to: {new_version}")
    os.environ["PROMPT_VERSION"] = new_version
    
    # Get version dynamically again (same service instance)
    test_version_2 = service._get_prompt_version()
    print(f"Resolved prompt version: {test_version_2}")
    
    try:
        template_2 = create_user_story_prompt_template(version=test_version_2)
        print(f"✓ Successfully created template for version: {test_version_2}")
    except Exception as e:
        print(f"✗ Failed to create template: {e}")
        return False
    
    # Verify the version changed
    if test_version_1 == test_version_2:
        print(f"\n✗ FAILED: Version did not change (still {test_version_1})")
        return False
    else:
        print(f"\n✓ SUCCESS: Version changed from {test_version_1} to {test_version_2}")
        print("  The service correctly picks up environment variable changes!")
    
    # Test 3: Test with explicit override
    print("\n" + "-" * 80)
    print("TEST 3: Testing explicit version override")
    print("-" * 80)
    
    override_version = "v1.2"
    print(f"Creating service with explicit override: {override_version}")
    service_with_override = LLMChainService(prompt_version=override_version)
    
    # Even if we change env var, override should take precedence
    os.environ["PROMPT_VERSION"] = "v1.0"
    
    test_version_3 = service_with_override._get_prompt_version()
    print(f"Resolved prompt version: {test_version_3}")
    
    if test_version_3 == override_version:
        print(f"✓ SUCCESS: Override takes precedence (got {test_version_3})")
    else:
        print(f"✗ FAILED: Expected {override_version}, got {test_version_3}")
        return False
    
    print("\n" + "=" * 80)
    print("ALL TESTS PASSED!")
    print("=" * 80)
    print("\nConclusion:")
    print("  • Prompt version is now loaded dynamically from environment")
    print("  • Changes to PROMPT_VERSION take effect immediately")
    print("  • No service restart required")
    print("  • Explicit overrides still work as expected")
    
    return True


if __name__ == "__main__":
    success = test_dynamic_prompt_version()
    sys.exit(0 if success else 1)
