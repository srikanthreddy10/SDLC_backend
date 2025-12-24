"""Demo script showing how to use different prompt versions.

This script demonstrates:
1. Listing available prompt versions
2. Using different versions
3. Comparing results
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from services.llm.prompt_template import (
    get_available_prompt_versions,
    get_prompt_template_text,
    create_user_story_prompt_template,
)


def main() -> None:
    """Demonstrate prompt version usage."""
    print("=" * 80)
    print("Prompt Template Versions Demo")
    print("=" * 80)
    print()

    # 1. List available versions
    print("Available Prompt Versions:")
    print("-" * 80)
    versions = get_available_prompt_versions()
    for version, description in versions.items():
        print(f"  {version}: {description}")
    print()

    # 2. Show details for each version
    print("Prompt Version Details:")
    print("-" * 80)
    
    for version in versions.keys():
        print(f"\n{version.upper()}")
        print("=" * 40)
        
        # Get template text
        template_text = get_prompt_template_text(version)
        
        # Show first 300 characters
        preview = template_text[:300] + "..." if len(template_text) > 300 else template_text
        print(preview)
        print()
        
        # Show token estimate
        token_estimate = len(template_text.split()) * 1.3
        print(f"Estimated tokens: ~{int(token_estimate)}")
        print()

    # 3. Show how to create templates
    print("Creating Prompt Templates:")
    print("-" * 80)
    
    for version in ["v1.0", "v1.1", "v2.0"]:
        try:
            template = create_user_story_prompt_template(version)
            print(f"[OK] Created template for {version}")
        except Exception as e:
            print(f"[FAIL] Failed to create template for {version}: {e}")
    print()

    # 4. Usage examples
    print("Usage Examples:")
    print("-" * 80)
    print()
    
    print("Example 1: Using environment variable (global default)")
    print("```bash")
    print("# In .env file")
    print("PROMPT_VERSION=v1.1")
    print("```")
    print()
    
    print("Example 2: Per-service instance")
    print("```python")
    print("from services.llm.llm_chain_service import LLMChainService")
    print()
    print("# Use v1.1 for this service")
    print("llm_service = LLMChainService(prompt_version='v1.1')")
    print("```")
    print()
    
    print("Example 3: Dynamic switching")
    print("```python")
    print("# Create services for different versions")
    print("llm_v1_0 = LLMChainService(prompt_version='v1.0')")
    print("llm_v1_1 = LLMChainService(prompt_version='v1.1')")
    print("llm_v2_0 = LLMChainService(prompt_version='v2.0')")
    print("```")
    print()

    # 5. Comparison guide
    print("Comparing Versions:")
    print("-" * 80)
    print()
    print("1. Generate stories with different versions")
    print("2. View results in MLFlow UI (http://localhost:5000)")
    print("3. Compare metrics:")
    print("   - Overall quality score")
    print("   - EARS compliance score")
    print("   - Generation time")
    print("   - Token count")
    print("   - Cost")
    print()
    
    print("See PROMPT_EXPERIMENTATION_GUIDE.md for detailed instructions")
    print()

    # 6. Recommendations
    print("Recommendations:")
    print("-" * 80)
    print()
    print("v1.0 - Use for: Baseline comparison")
    print("v1.1 - Use for: Production (highest quality)")
    print("v1.2 - Use for: Cost optimization (fewer tokens)")
    print("v2.0 - Use for: Complex requirements (few-shot learning)")
    print()

    print("=" * 80)
    print("Demo Complete!")
    print("=" * 80)


if __name__ == "__main__":
    main()
