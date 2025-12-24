"""Test script to verify auth module imports are fixed."""

import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))


def test_auth_imports():
    """Test that all auth imports work correctly."""
    print("Testing auth module imports...")
    
    try:
        from auth.auth import (
            create_access_token,
            verify_token,
            extract_token_from_header,
            TokenResponse,
            TokenData,
            hash_password,
            verify_password,
        )
        print("✓ All auth.auth imports successful")
        return True
    except ImportError as e:
        print(f"✗ Auth import failed: {e}")
        return False


def test_token_models():
    """Test that token models are properly defined."""
    print("\nTesting token models...")
    
    try:
        from auth.auth import TokenData, TokenResponse
        
        # Test TokenData
        token_data = TokenData(
            user_id="test-user-id",
            email="test@example.com",
            roles=["user", "admin"],
        )
        print(f"✓ TokenData created: {token_data.user_id}")
        
        # Test TokenResponse
        token_response = TokenResponse(
            access_token="test-token",
            token_type="bearer",
            expires_in=3600,
        )
        print(f"✓ TokenResponse created: {token_response.token_type}")
        
        return True
    except Exception as e:
        print(f"✗ Token model test failed: {e}")
        return False


def test_extract_token():
    """Test token extraction from header."""
    print("\nTesting token extraction...")
    
    try:
        from auth.auth import extract_token_from_header
        
        # Test valid header
        token = extract_token_from_header("Bearer test-token-123")
        if token == "test-token-123":
            print("✓ Valid header extraction works")
        else:
            print(f"✗ Expected 'test-token-123', got '{token}'")
            return False
        
        # Test invalid header
        token = extract_token_from_header("InvalidFormat")
        if token is None:
            print("✓ Invalid header returns None")
        else:
            print(f"✗ Expected None for invalid header, got '{token}'")
            return False
        
        # Test empty header
        token = extract_token_from_header("")
        if token is None:
            print("✓ Empty header returns None")
        else:
            print(f"✗ Expected None for empty header, got '{token}'")
            return False
        
        return True
    except Exception as e:
        print(f"✗ Token extraction test failed: {e}")
        return False


def main():
    """Run all tests."""
    print("=" * 60)
    print("Auth Module Fix Verification")
    print("=" * 60)
    
    results = []
    
    # Run tests
    results.append(("Auth Imports", test_auth_imports()))
    results.append(("Token Models", test_token_models()))
    results.append(("Token Extraction", test_extract_token()))
    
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
        print("\n✓ All tests passed! Auth module is fixed.")
        return 0
    else:
        print("\n✗ Some tests failed. Please review the implementation.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
