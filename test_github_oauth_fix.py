"""Test script to verify GitHub OAuth module is fixed."""

import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))


def test_github_oauth_imports():
    """Test that GitHub OAuth imports work correctly."""
    print("Testing GitHub OAuth imports...")
    
    try:
        from auth.github_oauth import get_github_oauth_client, GitHubOAuthClient
        print("✓ GitHub OAuth imports successful")
        return True
    except ImportError as e:
        print(f"✗ GitHub OAuth import failed: {e}")
        return False


def test_github_oauth_client_class():
    """Test that GitHubOAuthClient class has required methods."""
    print("\nTesting GitHubOAuthClient class...")
    
    try:
        from auth.github_oauth import GitHubOAuthClient
        
        required_methods = [
            "get_authorization_url",
            "exchange_code_for_token",
            "get_user_info",
            "get_user_email",
            "get_primary_email",
        ]
        
        for method_name in required_methods:
            if hasattr(GitHubOAuthClient, method_name):
                print(f"✓ Method '{method_name}' exists")
            else:
                print(f"✗ Method '{method_name}' missing")
                return False
        
        return True
    except Exception as e:
        print(f"✗ GitHubOAuthClient test failed: {e}")
        return False


def test_get_github_oauth_client_function():
    """Test that get_github_oauth_client function works."""
    print("\nTesting get_github_oauth_client function...")
    
    try:
        from auth.github_oauth import get_github_oauth_client
        
        # Call the function (may return None if not configured, which is OK)
        client = get_github_oauth_client()
        
        if client is None:
            print("✓ Function returns None (GitHub OAuth not configured)")
        else:
            print(f"✓ Function returns GitHubOAuthClient instance")
        
        return True
    except Exception as e:
        print(f"✗ get_github_oauth_client test failed: {e}")
        return False


def test_authorization_url_with_state():
    """Test that get_authorization_url accepts state parameter."""
    print("\nTesting authorization URL with state...")
    
    try:
        from auth.github_oauth import GitHubOAuthClient
        
        # Create a mock client (won't actually connect)
        client = GitHubOAuthClient()
        
        # Test that get_authorization_url accepts state parameter
        state = "test-state-123"
        url = client.get_authorization_url(state)
        
        if state in url:
            print(f"✓ Authorization URL includes state parameter")
        else:
            print(f"✗ Authorization URL missing state parameter")
            return False
        
        if "client_id" in url and "scope=user:email" in url:
            print(f"✓ Authorization URL has required parameters")
        else:
            print(f"✗ Authorization URL missing required parameters")
            return False
        
        return True
    except Exception as e:
        print(f"✗ Authorization URL test failed: {e}")
        return False


def main():
    """Run all tests."""
    print("=" * 60)
    print("GitHub OAuth Module Fix Verification")
    print("=" * 60)
    
    results = []
    
    # Run tests
    results.append(("GitHub OAuth Imports", test_github_oauth_imports()))
    results.append(("GitHubOAuthClient Class", test_github_oauth_client_class()))
    results.append(("get_github_oauth_client Function", test_get_github_oauth_client_function()))
    results.append(("Authorization URL with State", test_authorization_url_with_state()))
    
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
        print("\n✓ All tests passed! GitHub OAuth module is fixed.")
        return 0
    else:
        print("\n✗ Some tests failed. Please review the implementation.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
