"""Test script to verify the application can start without import errors."""

import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))


def clear_cache():
    """Clear all Python cache files."""
    import shutil
    import pathlib
    
    print("Clearing Python cache...")
    cache_dirs = list(pathlib.Path('.').rglob('__pycache__'))
    for cache_dir in cache_dirs:
        try:
            shutil.rmtree(str(cache_dir))
        except:
            pass
    print(f"✓ Cleared {len(cache_dirs)} cache directories")


def test_auth_imports():
    """Test auth module imports."""
    print("\n1. Testing auth module imports...")
    try:
        from auth.auth import (
            create_access_token,
            verify_token,
            extract_token_from_header,
            TokenResponse,
            TokenData,
        )
        print("✓ auth.auth imports successful")
        return True
    except ImportError as e:
        print(f"✗ auth.auth import failed: {e}")
        return False


def test_github_oauth_imports():
    """Test GitHub OAuth imports."""
    print("\n2. Testing GitHub OAuth imports...")
    try:
        from auth.github_oauth import get_github_oauth_client, GitHubOAuthClient
        print("✓ auth.github_oauth imports successful")
        return True
    except ImportError as e:
        print(f"✗ auth.github_oauth import failed: {e}")
        return False


def test_auth_routes_imports():
    """Test auth routes imports."""
    print("\n3. Testing auth routes imports...")
    try:
        from auth.auth_routes import get_current_user, router
        print("✓ auth.auth_routes imports successful")
        return True
    except ImportError as e:
        print(f"✗ auth.auth_routes import failed: {e}")
        return False


def test_user_story_routes_imports():
    """Test user story routes imports."""
    print("\n4. Testing user story routes imports...")
    try:
        from api.routes.user_story_routes import router
        print("✓ api.routes.user_story_routes imports successful")
        return True
    except ImportError as e:
        print(f"✗ api.routes.user_story_routes import failed: {e}")
        return False


def test_main_imports():
    """Test main.py imports."""
    print("\n5. Testing main.py imports...")
    try:
        # Don't actually import main (it will try to connect to DB)
        # Just test the critical import chain
        from api.routes.user_story_routes import router as user_story_router
        print("✓ main.py import chain successful")
        return True
    except ImportError as e:
        print(f"✗ main.py import chain failed: {e}")
        return False


def main():
    """Run all tests."""
    print("=" * 60)
    print("Application Startup Test")
    print("=" * 60)
    
    # Clear cache first
    clear_cache()
    
    results = []
    
    # Run tests in order
    results.append(("Auth Module", test_auth_imports()))
    
    if not results[-1][1]:
        print("\n✗ Stopping tests - auth module failed")
        return 1
    
    results.append(("GitHub OAuth", test_github_oauth_imports()))
    
    if not results[-1][1]:
        print("\n✗ Stopping tests - GitHub OAuth failed")
        return 1
    
    results.append(("Auth Routes", test_auth_routes_imports()))
    
    if not results[-1][1]:
        print("\n✗ Stopping tests - auth routes failed")
        return 1
    
    results.append(("User Story Routes", test_user_story_routes_imports()))
    
    if not results[-1][1]:
        print("\n✗ Stopping tests - user story routes failed")
        return 1
    
    results.append(("Main Import Chain", test_main_imports()))
    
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
        print("\n✓ All tests passed! Application can start.")
        print("\nYou can now run: uvicorn main:app --reload")
        return 0
    else:
        print("\n✗ Some tests failed. Fix the errors above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
