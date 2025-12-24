"""Test that API response metadata contains the correct dynamic prompt version.

This test verifies that the /api/user-stories/generate endpoint returns
the correct prompt_version in the metadata field of the response.
"""

import asyncio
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

from services.user_stories.user_story_generation_service import UserStoryGenerationService


async def test_api_response_prompt_version():
    """Test that API response metadata contains correct prompt version."""
    
    print("=" * 80)
    print("API RESPONSE PROMPT VERSION TEST")
    print("=" * 80)
    
    # Test data
    test_requirement = "Users need to authenticate with GitHub OAuth"
    test_domain = "auth"  # Valid: auth, payment, reporting, user-management, analytics, other
    test_complexity = "simple"  # Valid: simple, medium, complex
    test_type = "feature"
    test_priority = "P1"
    
    # Create service (simulating FastAPI app)
    service = UserStoryGenerationService()
    
    # Test 1: Generate with v1.1
    print("\n" + "-" * 80)
    print("TEST 1: Generate with PROMPT_VERSION=v1.1")
    print("-" * 80)
    
    os.environ["PROMPT_VERSION"] = "v1.1"
    
    try:
        result_1 = await service.generate_user_story(
            requirement_text=test_requirement,
            domain=test_domain,
            complexity=test_complexity,
            requirement_type=test_type,
            priority=test_priority,
        )
        
        metadata_1 = result_1.get("metadata", {})
        prompt_version_1 = metadata_1.get("prompt_version", "NOT FOUND")
        
        print(f"✓ Generation successful")
        print(f"  Metadata prompt_version: {prompt_version_1}")
        
        if prompt_version_1 == "v1.1":
            print(f"  ✓ Correct! Expected v1.1, got {prompt_version_1}")
        else:
            print(f"  ✗ WRONG! Expected v1.1, got {prompt_version_1}")
            return False
            
    except Exception as e:
        print(f"✗ Generation failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 2: Change to v2.0 and verify response changes
    print("\n" + "-" * 80)
    print("TEST 2: Change to PROMPT_VERSION=v2.0 and verify response")
    print("-" * 80)
    
    os.environ["PROMPT_VERSION"] = "v2.0"
    
    try:
        result_2 = await service.generate_user_story(
            requirement_text=test_requirement,
            domain=test_domain,
            complexity=test_complexity,
            requirement_type=test_type,
            priority=test_priority,
        )
        
        metadata_2 = result_2.get("metadata", {})
        prompt_version_2 = metadata_2.get("prompt_version", "NOT FOUND")
        
        print(f"✓ Generation successful")
        print(f"  Metadata prompt_version: {prompt_version_2}")
        
        if prompt_version_2 == "v2.0":
            print(f"  ✓ Correct! Expected v2.0, got {prompt_version_2}")
        else:
            print(f"  ✗ WRONG! Expected v2.0, got {prompt_version_2}")
            return False
            
    except Exception as e:
        print(f"✗ Generation failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 3: Change to v1.2 and verify
    print("\n" + "-" * 80)
    print("TEST 3: Change to PROMPT_VERSION=v1.2 and verify response")
    print("-" * 80)
    
    os.environ["PROMPT_VERSION"] = "v1.2"
    
    try:
        result_3 = await service.generate_user_story(
            requirement_text=test_requirement,
            domain=test_domain,
            complexity=test_complexity,
            requirement_type=test_type,
            priority=test_priority,
        )
        
        metadata_3 = result_3.get("metadata", {})
        prompt_version_3 = metadata_3.get("prompt_version", "NOT FOUND")
        
        print(f"✓ Generation successful")
        print(f"  Metadata prompt_version: {prompt_version_3}")
        
        if prompt_version_3 == "v1.2":
            print(f"  ✓ Correct! Expected v1.2, got {prompt_version_3}")
        else:
            print(f"  ✗ WRONG! Expected v1.2, got {prompt_version_3}")
            return False
            
    except Exception as e:
        print(f"✗ Generation failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Verify all three are different
    print("\n" + "-" * 80)
    print("VERIFICATION: All three responses have different prompt versions")
    print("-" * 80)
    
    versions = [prompt_version_1, prompt_version_2, prompt_version_3]
    print(f"Versions: {versions}")
    
    if len(set(versions)) == 3:
        print("✓ SUCCESS: All three versions are different!")
    else:
        print("✗ FAILED: Versions are not all different")
        return False
    
    print("\n" + "=" * 80)
    print("ALL TESTS PASSED!")
    print("=" * 80)
    print("\nConclusion:")
    print("  ✓ API response metadata.prompt_version is dynamic")
    print("  ✓ Changes to PROMPT_VERSION env var are reflected in response")
    print("  ✓ No more hardcoded 'user-story-prompt-v1'")
    print("\nExample API Response:")
    print(f"""
{{
  "user_story": "...",
  "quality_scores": {{ ... }},
  "metadata": {{
    "model_version": "{metadata_3.get('model_version')}",
    "prompt_version": "{prompt_version_3}",  ← DYNAMIC!
    "generation_timestamp": {metadata_3.get('generation_timestamp')},
    "generation_time_ms": {metadata_3.get('generation_time_ms')},
    "domain": "{metadata_3.get('domain')}",
    "complexity": "{metadata_3.get('complexity')}",
    "requirement_type": "{metadata_3.get('requirement_type')}",
    "priority": "{metadata_3.get('priority')}"
  }}
}}
    """)
    
    return True


if __name__ == "__main__":
    success = asyncio.run(test_api_response_prompt_version())
    sys.exit(0 if success else 1)
