#!/usr/bin/env python
"""Test the debug endpoint to isolate the issue."""

import requests
import json

def test_debug_endpoint():
    """Test the debug endpoint."""
    print("🔧 Testing Debug Endpoint")
    print("=" * 50)
    
    base_url = "http://localhost:8000"
    
    # Authenticate
    login_data = {
        "email": "adved949@gmail.com",
        "password": "Admin@1234"
    }
    
    login_response = requests.post(
        f"{base_url}/api/auth/jwt/login",
        json=login_data,
        headers={"Content-Type": "application/json"}
    )
    
    if login_response.status_code != 200:
        print(f"Login failed: {login_response.text}")
        return False
    
    access_token = login_response.json().get("access_token")
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    # Test debug endpoint
    story_id = "dd00f888-7cd4-4e12-887c-80443f12ad40"
    
    print(f"🎯 Testing debug endpoint with story ID: {story_id}")
    
    debug_response = requests.get(
        f"{base_url}/api/user-stories/{story_id}/debug",
        headers=headers
    )
    
    print(f"Debug endpoint status: {debug_response.status_code}")
    
    if debug_response.status_code == 200:
        debug_data = debug_response.json()
        print(f"Debug response: {json.dumps(debug_data, indent=2)}")
        print("✅ Debug endpoint working - issue is in the main endpoint logic")
    else:
        print(f"Debug endpoint failed: {debug_response.text}")
        print("❌ Issue might be in route processing or authentication")
    
    # Now test the main endpoint
    print(f"\n🎯 Testing main endpoint with story ID: {story_id}")
    
    main_response = requests.get(
        f"{base_url}/api/user-stories/{story_id}",
        headers=headers
    )
    
    print(f"Main endpoint status: {main_response.status_code}")
    
    if main_response.status_code == 400:
        error_data = main_response.json()
        print(f"Main endpoint error: {json.dumps(error_data, indent=2)}")
        print("❌ Confirmed - main endpoint is failing")
    else:
        print(f"Main endpoint response: {main_response.text}")
    
    return debug_response.status_code == 200

if __name__ == "__main__":
    success = test_debug_endpoint()
    print(f"\nResult: {'✅ SUCCESS' if success else '❌ FAILED'}")