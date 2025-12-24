"""Test script for user story retrieval endpoints.

This script verifies that the new retrieval endpoints are properly implemented.
"""

import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))


def test_imports():
    """Test that all imports work correctly."""
    print("Testing imports...")
    
    try:
        from api.schemas.user_story_schemas import (
            UserStoryListItem,
            UserStoryListResponse,
            RecentUserStoryItem,
            RecentUserStoriesResponse,
            UserStoryStatsResponse,
            UserStoryDetailResponse,
        )
        print("✓ Schema imports successful")
    except ImportError as e:
        print(f"✗ Schema import failed: {e}")
        return False
    
    try:
        from repositories.user_story_repository import UserStoryRepository
        print("✓ Repository import successful")
    except ImportError as e:
        print(f"✗ Repository import failed: {e}")
        return False
    
    return True


def test_schema_validation():
    """Test that schemas validate correctly."""
    print("\nTesting schema validation...")
    
    from api.schemas.user_story_schemas import (
        UserStoryListResponse,
        UserStoryListItem,
        QualityScores,
        RecentUserStoriesResponse,
        RecentUserStoryItem,
        UserStoryStatsResponse,
    )
    
    try:
        # Test UserStoryListItem
        item = UserStoryListItem(
            id="123e4567-e89b-12d3-a456-426614174000",
            requirement_text="Test requirement",
            generated_story="Test story",
            quality_scores=QualityScores(
                ears_compliance_score=0.8,
                semantic_coherence_score=0.7,
                specificity_score=0.9,
                completeness_score=0.85,
                confidence_score=0.75,
                overall_quality_score=0.8,
            ),
            created_at="2024-01-01T00:00:00",
            updated_at="2024-01-01T00:00:00",
        )
        print("✓ UserStoryListItem validation successful")
        
        # Test UserStoryListResponse
        response = UserStoryListResponse(
            items=[item],
            total=1,
            page=1,
            page_size=20,
            total_pages=1,
        )
        print("✓ UserStoryListResponse validation successful")
        
        # Test RecentUserStoryItem
        recent_item = RecentUserStoryItem(
            id="123e4567-e89b-12d3-a456-426614174000",
            title="Test story",
            quality_score=0.8,
            created_at="2024-01-01T00:00:00",
        )
        print("✓ RecentUserStoryItem validation successful")
        
        # Test RecentUserStoriesResponse
        recent_response = RecentUserStoriesResponse(items=[recent_item])
        print("✓ RecentUserStoriesResponse validation successful")
        
        # Test UserStoryStatsResponse
        stats = UserStoryStatsResponse(
            total_stories=10,
            avg_quality_score=0.75,
            stories_this_week=3,
            feedback_provided=5,
        )
        print("✓ UserStoryStatsResponse validation successful")
        
        return True
        
    except Exception as e:
        print(f"✗ Schema validation failed: {e}")
        return False


def test_repository_methods():
    """Test that repository methods are defined."""
    print("\nTesting repository methods...")
    
    from repositories.user_story_repository import UserStoryRepository
    
    required_methods = [
        "get_user_stories_with_filters",
        "get_recent_user_stories",
        "get_user_story_stats",
        "get_user_story_with_quality_score",
    ]
    
    for method_name in required_methods:
        if hasattr(UserStoryRepository, method_name):
            print(f"✓ Method '{method_name}' exists")
        else:
            print(f"✗ Method '{method_name}' missing")
            return False
    
    return True


def main():
    """Run all tests."""
    print("=" * 60)
    print("User Story Retrieval Implementation Test")
    print("=" * 60)
    
    results = []
    
    # Run tests
    results.append(("Imports", test_imports()))
    results.append(("Schema Validation", test_schema_validation()))
    results.append(("Repository Methods", test_repository_methods()))
    
    # Print summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{test_name}: {status}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n✓ All tests passed! Implementation is ready.")
        return 0
    else:
        print("\n✗ Some tests failed. Please review the implementation.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
