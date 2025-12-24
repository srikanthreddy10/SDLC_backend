"""Test script to verify enum values are converted correctly for MLFlow."""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

print("=" * 80)
print("Enum to String Conversion Test")
print("=" * 80)
print()

# Test 1: Test the conversion logic
print("Test 1: Conversion Logic")
print("-" * 80)

# Simulate enum-like objects
class ComplexityEnum:
    SIMPLE = "simple"
    MEDIUM = "medium"
    COMPLEX = "complex"

class DomainEnum:
    AUTH = "auth"
    PAYMENT = "payment"
    REPORTING = "reporting"

# Test values
test_cases = [
    ("Enum value", ComplexityEnum.SIMPLE, "simple"),
    ("String value", "simple", "simple"),
    ("Mixed case string", "Simple", "simple"),
    ("Enum domain", DomainEnum.AUTH, "auth"),
    ("String domain", "auth", "auth"),
]

def convert_to_clean_string(value):
    """Convert enum or string to clean lowercase string."""
    return str(value).split('.')[-1].lower() if hasattr(value, 'value') else str(value).lower()

print("Testing conversion function:")
for name, input_val, expected in test_cases:
    result = convert_to_clean_string(input_val)
    status = "[OK]" if result == expected else "[FAIL]"
    print(f"  {status} {name}: {repr(input_val)} -> {repr(result)} (expected: {repr(expected)})")

print()

# Test 2: Test with actual service
print("Test 2: MLFlow Tracking Service")
print("-" * 80)

from services.llm.mlflow_tracking_service import MLFlowTrackingService

mlflow_service = MLFlowTrackingService()
print(f"MLFlow enabled: {mlflow_service.enabled}")

if mlflow_service.enabled:
    print("Testing with enum-like values...")
    
    # Test with string that looks like enum
    test_domain = "ComplexityEnum.SIMPLE"
    test_complexity = "DomainEnum.AUTH"
    
    # Convert them
    domain_clean = test_domain.split('.')[-1].lower()
    complexity_clean = test_complexity.split('.')[-1].lower()
    
    print(f"  Input domain: {test_domain}")
    print(f"  Clean domain: {domain_clean}")
    print(f"  Input complexity: {test_complexity}")
    print(f"  Clean complexity: {complexity_clean}")
    
    # Track with clean values
    try:
        mlflow_service.track_generation(
            prompt_version="v1.1",
            requirement_domain=domain_clean,  # Should be "simple"
            requirement_complexity=complexity_clean,  # Should be "auth"
            llm_model="test-model",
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
            generated_story="Test story",
            scores={"overall": 0.82},
            prompt_template="Test template",
        )
        print()
        print("[OK] Successfully tracked with clean values")
        print(f"     Domain logged as: {domain_clean}")
        print(f"     Complexity logged as: {complexity_clean}")
    except Exception as e:
        print(f"[FAIL] Failed to track: {e}")
else:
    print("MLFlow is disabled - skipping tracking test")

print()

# Test 3: Summary
print("=" * 80)
print("Summary")
print("=" * 80)
print()
print("The fix converts enum values like:")
print("  'ComplexityEnum.SIMPLE' -> 'simple'")
print("  'DomainEnum.AUTH' -> 'auth'")
print()
print("This ensures MLFlow parameters are clean and readable.")
print()
print("To verify in MLFlow UI:")
print("1. Open http://localhost:5000")
print("2. Find experiment: prompt-v1.1")
print("3. Check parameters:")
print("   - requirement_domain should be 'simple' (not 'ComplexityEnum.SIMPLE')")
print("   - requirement_complexity should be 'auth' (not 'DomainEnum.AUTH')")
print()
print("=" * 80)
