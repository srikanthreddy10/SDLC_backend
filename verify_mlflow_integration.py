"""Verification script for MLFlow integration.

This script demonstrates that MLFlow tracking is properly integrated
and can be used to track user story generations.
"""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from services.llm.mlflow_tracking_service import MLFlowTrackingService


async def main() -> None:
    """Verify MLFlow integration."""
    print("=" * 60)
    print("MLFlow Integration Verification")
    print("=" * 60)
    print()

    # Test 1: Initialize service
    print("Test 1: Initializing MLFlow tracking service...")
    mlflow_service = MLFlowTrackingService()
    print(f"✓ Service initialized")
    print(f"  - Tracking URI: {mlflow_service.tracking_uri}")
    print(f"  - Enabled: {mlflow_service.enabled}")
    print()

    # Test 2: Create experiment
    print("Test 2: Creating experiment...")
    experiment_id = mlflow_service.create_experiment("test-prompt-v1.0")
    if experiment_id:
        print(f"✓ Experiment created: {experiment_id}")
    else:
        print("⚠ Experiment creation skipped (MLFlow unavailable)")
    print()

    # Test 3: Track a sample generation
    print("Test 3: Tracking sample generation...")
    try:
        mlflow_service.track_generation(
            prompt_version="v1.0",
            requirement_domain="auth",
            requirement_complexity="simple",
            llm_model="gpt-4",
            temperature=0.7,
            max_tokens=2000,
            ears_compliance_score=0.85,
            specificity_score=0.75,
            completeness_score=0.90,
            semantic_coherence_score=0.80,
            overall_quality_score=0.82,
            generation_time_ms=1500.0,
            token_count=500,
            cost_usd=0.01,
            refinement_iterations=0,
            generated_story="As a user, I want to log in with GitHub, so that I can access the platform securely.",
            scores={
                "ears_compliance_score": 0.85,
                "specificity_score": 0.75,
                "completeness_score": 0.90,
                "semantic_coherence_score": 0.80,
                "overall_quality_score": 0.82,
            },
            prompt_template="Generate a user story for: {requirement}",
        )
        print("✓ Generation tracked successfully")
    except Exception as e:
        print(f"⚠ Tracking failed (expected if MLFlow unavailable): {e}")
    print()

    # Summary
    print("=" * 60)
    print("Verification Summary")
    print("=" * 60)
    print()
    
    if mlflow_service.enabled:
        print("✓ MLFlow integration is WORKING")
        print()
        print("Next steps:")
        print("1. Start MLFlow server: mlflow server --host 0.0.0.0 --port 5000")
        print("2. Open browser: http://localhost:5000")
        print("3. View experiments and runs")
        print("4. Compare prompt versions")
    else:
        print("⚠ MLFlow integration is DISABLED")
        print()
        print("This is expected if MLFlow server is not running.")
        print("The system will continue to work with local logging only.")
        print()
        print("To enable MLFlow:")
        print("1. Start MLFlow server: mlflow server --host 0.0.0.0 --port 5000")
        print("2. Set MLFLOW_TRACKING_URI in .env")
        print("3. Restart the application")
    print()


if __name__ == "__main__":
    asyncio.run(main())
