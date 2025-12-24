#!/usr/bin/env python
"""Test the authenticated API endpoint to reproduce the exact error."""

import requests
import json
import sys

def test_authenticated_endpoint():
    """Test the API endpoint with authentication to reproduce the error."""
    print("🔧 Testing Authenticated API Endpoint")
    print("=" * 50)
    
    base_url = "http://localhost:8000"
    
    # Step 1: Authenticate
    print("🔐 Step 1: Authenticating...")
    
    login_data = {
        "email": "adved949@gmail.com",
        "password": "Admin@1234"
    }
    
    try:
        login_response = requests.post(
            f"{base_url}/api/auth/jwt/login",
            json=login_data,
            headers={"Content-Type": "application/json"}
        )
        
        print(f"   Login status: {login_response.status_code}")
        
        if login_response.status_code != 200:
            print(f"   Login failed: {login_response.text}")
            return False
        
        login_result = login_response.json()
        access_token = login_result.get("access_token")
        
        if not access_token:
            print(f"   No access token in response: {login_result}")
            return False
        
        print("   ✅ Authentication successful")
        
    except Exception as e:
        print(f"   ❌ Authentication failed: {str(e)}")
        return False
    
    # Step 2: Get user stories to find a valid story ID
    print("\n📋 Step 2: Getting user stories...")
    
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    try:
        stories_response = requests.get(
            f"{base_url}/api/user-stories/recent?limit=5",
            headers=headers
        )
        
        print(f"   Recent stories status: {stories_response.status_code}")
        
        if stories_response.status_code == 200:
            stories_data = stories_response.json()
            stories = stories_data.get("items", [])
            
            if stories:
                story_id = stories[0]["id"]
                print(f"   ✅ Found story ID: {story_id}")
            else:
                print("   ⚠️  No stories found, using the provided story ID")
                story_id = "86de1a7c-3429-4548-8d14-3e6e18c77b42"
        else:
            print(f"   ⚠️  Recent stories failed: {stories_response.text}")
            print("   Using the provided story ID")
            story_id = "86de1a7c-3429-4548-8d14-3e6e18c77b42"
            
    except Exception as e:
        print(f"   ⚠️  Error getting stories: {str(e)}")
        print("   Using the provided story ID")
        story_id = "86de1a7c-3429-4548-8d14-3e6e18c77b42"
    
    # Step 3: Test the problematic endpoint
    print(f"\n🎯 Step 3: Testing GET /api/user-stories/{story_id}")
    
    try:
        detail_response = requests.get(
            f"{base_url}/api/user-stories/{story_id}",
            headers=headers
        )
        
        print(f"   Response status: {detail_response.status_code}")
        print(f"   Response headers: {dict(detail_response.headers)}")
        
        try:
            response_data = detail_response.json()
            print(f"   Response body: {json.dumps(response_data, indent=2)}")
            
            # Check for the specific error
            if (detail_response.status_code == 400 and 
                response_data.get("detail", {}).get("message") == "Invalid story ID format"):
                print("\n🎯 ERROR REPRODUCED!")
                print("   The 'Invalid story ID format' error is occurring")
                return False
            elif detail_response.status_code == 404:
                print("\n📝 Story not found - this is expected if the story doesn't exist")
                print("   Let's try generating a new story first...")
                return test_with_generated_story(headers, base_url)
            elif detail_response.status_code == 200:
                print("\n✅ SUCCESS! The endpoint is working correctly")
                print("   The fix appears to be working")
                return True
            else:
                print(f"\n⚠️  Unexpected response: {detail_response.status_code}")
                return False
                
        except json.JSONDecodeError:
            print(f"   Response body (raw): {detail_response.text}")
            return False
            
    except Exception as e:
        print(f"   ❌ Request failed: {str(e)}")
        return False

def test_with_generated_story(headers, base_url):
    """Generate a new story and test the endpoint with it."""
    print("\n🚀 Step 4: Generating a new story to test with...")
    
    generate_data = {
        "requirement_text": "As a user, I want to view my profile so that I can see my information",
        "domain": "user-management",
        "complexity": "simple",
        "type": "feature",
        "priority": "P1"
    }
    
    try:
        generate_response = requests.post(
            f"{base_url}/api/user-stories/generate",
            headers=headers,
            json=generate_data
        )
        
        print(f"   Generate status: {generate_response.status_code}")
        
        if generate_response.status_code != 200:
            print(f"   Generate failed: {generate_response.text}")
            return False
        
        generate_result = generate_response.json()
        story_id = generate_result.get("metadata", {}).get("user_story_id")
        
        if not story_id:
            print(f"   No story ID in generate response: {generate_result}")
            return False
        
        print(f"   ✅ Generated story ID: {story_id}")
        
        # Now test the detail endpoint with the new story
        print(f"\n🎯 Step 5: Testing GET /api/user-stories/{story_id} (generated story)")
        
        detail_response = requests.get(
            f"{base_url}/api/user-stories/{story_id}",
            headers=headers
        )
        
        print(f"   Response status: {detail_response.status_code}")
        
        try:
            response_data = detail_response.json()
            print(f"   Response body: {json.dumps(response_data, indent=2)}")
            
            # Check for the specific error
            if (detail_response.status_code == 400 and 
                response_data.get("detail", {}).get("message") == "Invalid story ID format"):
                print("\n🎯 ERROR REPRODUCED WITH GENERATED STORY!")
                print("   The 'Invalid story ID format' error is occurring even with a freshly generated story")
                print("   This confirms the issue is in the response building logic")
                return False
            elif detail_response.status_code == 200:
                print("\n✅ SUCCESS! The endpoint is working correctly with generated story")
                print("   The fix appears to be working")
                return True
            else:
                print(f"\n⚠️  Unexpected response: {detail_response.status_code}")
                return False
                
        except json.JSONDecodeError:
            print(f"   Response body (raw): {detail_response.text}")
            return False
            
    except Exception as e:
        print(f"   ❌ Generate request failed: {str(e)}")
        return False

if __name__ == "__main__":
    success = test_authenticated_endpoint()
    
    print("\n" + "=" * 50)
    if success:
        print("✅ ENDPOINT TEST PASSED - No issues found")
        print("   The 'Invalid story ID format' error is not occurring")
        print("   The fix appears to be working correctly")
    else:
        print("❌ ENDPOINT TEST FAILED - Issue reproduced")
        print("   The 'Invalid story ID format' error is still occurring")
        print("   Further investigation needed")
    
    sys.exit(0 if success else 1)