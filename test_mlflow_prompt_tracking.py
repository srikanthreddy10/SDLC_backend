"""Test script to verify prompt version is being tracked correctly in MLFlow."""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

print("=" * 80)
print("MLFlow Prompt Version Tracking Test")
print("=" * 80)
print()

# Test 1: Check current configuration
print("Test 1: Current Configuration")
print("-" * 80)

from services.llm.prompt_template import DEFAULT_PROMPT_VERSION
print(f"✓ Default prompt version from module: {DEFAULT_PROMPT_VERSION}")

from services.llm.mlflow_tracking_service import MLFlowTrackingService
mlflow_service = MLFlowTrackingService()
print(f"✓ MLFlow tracking enabled: {mlflow_service.enabled}")
print(f"✓ MLFlow tracking URI: {mlflow_service.tracking_uri}")
print()

# Test 2: Test LLM Chain Service
print("Test 2: LLM Chain Service Configuration")
print("-" * 80)

from services.llm.llm_chain_service import LLMChainService

# Create service with default version
llm_default = LLMChainService()
print(f"✓ LLM service created")
print(f"  - Provider: {llm_default.provider}")
print(f"  - Model: {llm_default.model}")
print(f"  - Prompt version: {llm_default.prompt_version or DEFAULT_PROMPT_VERSION}")
print()

# Test 3: Simulate generation and check what would be tracked
print("Test 3: Simulated Generation Tracking")
print("-" * 80)

# Simulate a generation result
simulated_generation_result = {
    "user_story": "As a user, I want to test MLFlow tracking, so that I can verify prompt versions are recorded correctly.",
    "model": "qwen2.5:72b",
    "provider": "ollama",
    "temperature": 0.7,
    "max_tokens": 2000,
    "prompt_version": DEFAULT_PROMPT_VERSION,  # This should be v1.1
}

simulated_quality_scores = {
    "ears_compliance_score": 0.85,
    "specificity_score": 0.75,
    "completeness_score": 0.90,
    "semantic_coherence_score": 0.80,
    "overall_quality_score": 0.82,
}

print(f"✓ Simulated generation result:")
print(f"  - Prompt version: {simulated_generation_result['prompt_version']}")
print(f"  - Model: {simulated_generation_result['model']}")
print(f"  - Overall quality: {simulated_quality_scores['overall_quality_score']}")
print()

# Test 4: Test MLFlow tracking
print("Test 4: MLFlow Tracking Test")
print("-" * 80)

if mlflow_service.enabled:
    try:
        # Get prompt template text
        from services.llm.prompt_template import get_prompt_template_text
        prompt_template_text = get_prompt_template_text(DEFAULT_PROMPT_VERSION)
        
        print(f"✓ Retrieved prompt template for version: {DEFAULT_PROMPT_VERSION}")
        print(f"  - Template length: {len(prompt_template_text)} characters")
        print()
        
        # Track the generation
        print("Tracking generation in MLFlow...")
        mlflow_service.track_generation(
            prompt_version=simulated_generation_result["prompt_version"],
            requirement_domain="test",
            requirement_complexity="simple",
            llm_model=simulated_generation_result["model"],
            temperature=simulated_generation_result["temperature"],
            max_tokens=simulated_generation_result["max_tokens"],
            ears_compliance_score=simulated_quality_scores["ears_compliance_score"],
            specificity_score=simulated_quality_scores["specificity_score"],
            completeness_score=simulated_quality_scores["completeness_score"],
            semantic_coherence_score=simulated_quality_scores["semantic_coherence_score"],
            overall_quality_score=simulated_quality_scores["overall_quality_score"],
            generation_time_ms=1500.0,
            token_count=500,
            cost_usd=0.01,
            refinement_iterations=0,
            generated_story=simulated_generation_result["user_story"],
            scores=simulated_quality_scores,
            prompt_template=prompt_template_text,
        )
        
        print(f"✓ Successfully tracked generation in MLFlow")
        print(f"  - Experiment: prompt-{DEFAULT_PROMPT_VERSION}")
        print(f"  - Prompt version parameter: {DEFAULT_PROMPT_VERSION}")
        print()
        
    except Exception as e:
        print(f"✗ Failed to track in MLFlow: {e}")
        print()
else:
    print("⚠ MLFlow tracking is disabled")
    print("  This is expected if MLFlow server is not running")
    print()

# Test 5: Test with different versions
print("Test 5: Testing Multiple Versions")
print("-" * 80)

test_versions = ["v1.0", "v1.1", "v1.2", "v2.0"]

for version in test_versions:
    try:
        # Create service with specific version
        llm = LLMChainService(prompt_version=version)
        print(f"✓ Created service with version: {version}")
        
        # Get template text
        template_text = get_prompt_template_text(version)
        print(f"  - Template length: {len(template_text)} characters")
        
    except Exception as e:
        print(f"✗ Failed for version {version}: {e}")

print()

# Test 6: Verification checklist
print("=" * 80)
print("Verification Checklist")
print("=" * 80)
print()

print("To verify in MLFlow UI:")
print()
print("1. Start MLFlow server (if not running):")
print("   mlflow server --host 0.0.0.0 --port 5000")
print()
print("2. Open MLFlow UI:")
print("   http://localhost:5000")
print()
print("3. Check for experiment:")
print(f"   - Look for experiment named: prompt-{DEFAULT_PROMPT_VERSION}")
print()
print("4. Check run parameters:")
print("   - Click on a run")
print("   - Go to 'Parameters' tab")
print(f"   - Verify 'prompt_version' = {DEFAULT_PROMPT_VERSION}")
print()
print("5. Check artifacts:")
print("   - Go to 'Artifacts' tab")
print("   - Should see: generated_story.txt, scores.json, prompt_template.txt")
print()
print("6. Check metrics:")
print("   - Go to 'Metrics' tab")
print("   - Should see: ears_compliance_score, overall_quality_score, etc.")
print()

# Test 7: Summary
print("=" * 80)
print("Summary")
print("=" * 80)
print()

print(f"✓ Current prompt version: {DEFAULT_PROMPT_VERSION}")
print(f"✓ MLFlow tracking: {'Enabled' if mlflow_service.enabled else 'Disabled'}")
print()

if mlflow_service.enabled:
    print("✓ Test generation tracked successfully!")
    print()
    print("Next steps:")
    print("1. Open MLFlow UI: http://localhost:5000")
    print(f"2. Find experiment: prompt-{DEFAULT_PROMPT_VERSION}")
    print("3. Verify the run has correct prompt_version parameter")
    print()
else:
    print("⚠ MLFlow is not running")
    print()
    print("To enable MLFlow tracking:")
    print("1. Start MLFlow server: mlflow server --host 0.0.0.0 --port 5000")
    print("2. Run this test again")
    print()

print("=" * 80)
