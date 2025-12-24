#!/usr/bin/env python
"""Test to capture the actual exception details from the endpoint."""

import requests
import json
import sys
import traceback

def test_with_detailed_error_capture():
    """Test the endpoint and try to capture more error details."""
    print("🔧 Testing with Detailed Error Capture")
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
        
        if login_response.status_code != 200:
            print(f"   Login failed: {login_response.text}")
            return False
        
        login_result = login_response.json()
        access_token = login_result.get("access_token")
        print("   ✅ Authentication successful")
        
    except Exception as e:
        print(f"   ❌ Authentication failed: {str(e)}")
        return False
    
    # Step 2: Test multiple story IDs to see if it's specific to one story
    print("\n📋 Step 2: Testing multiple story IDs...")
    
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    # Get recent stories
    try:
        stories_response = requests.get(
            f"{base_url}/api/user-stories/recent?limit=10",
            headers=headers
        )
        
        if stories_response.status_code == 200:
            stories_data = stories_response.json()
            story_ids = [story["id"] for story in stories_data.get("items", [])]
            print(f"   Found {len(story_ids)} story IDs to test")
        else:
            print(f"   Failed to get stories: {stories_response.text}")
            story_ids = ["95e13b99-0a26-4a03-9bb0-3f551931221d"]  # fallback
            
    except Exception as e:
        print(f"   Error getting stories: {str(e)}")
        story_ids = ["95e13b99-0a26-4a03-9bb0-3f551931221d"]  # fallback
    
    # Test each story ID
    success_count = 0
    error_count = 0
    
    for i, story_id in enumerate(story_ids[:5]):  # Test first 5
        print(f"\n🎯 Step 3.{i+1}: Testing story ID: {story_id}")
        
        try:
            detail_response = requests.get(
                f"{base_url}/api/user-stories/{story_id}",
                headers=headers
            )
            
            print(f"   Response status: {detail_response.status_code}")
            
            if detail_response.status_code == 200:
                print("   ✅ SUCCESS!")
                success_count += 1
            elif detail_response.status_code == 400:
                try:
                    error_data = detail_response.json()
                    if error_data.get("detail", {}).get("message") == "Invalid story ID format":
                        print("   ❌ 'Invalid story ID format' error")
                        error_count += 1
                    else:
                        print(f"   ❌ Other 400 error: {error_data}")
                except:
                    print(f"   ❌ 400 error (raw): {detail_response.text}")
                    error_count += 1
            elif detail_response.status_code == 404:
                print("   ⚠️  Story not found (404)")
            elif detail_response.status_code == 403:
                print("   ⚠️  Forbidden (403)")
            else:
                print(f"   ⚠️  Unexpected status: {detail_response.status_code}")
                print(f"   Response: {detail_response.text}")
                
        except Exception as e:
            print(f"   ❌ Request failed: {str(e)}")
            error_count += 1
    
    print(f"\n📊 Results: {success_count} success, {error_count} errors")
    
    # Step 4: Try to generate a new story and test it immediately
    if error_count > 0:
        print("\n🚀 Step 4: Testing with freshly generated story...")
        
        generate_data = {
            "requirement_text": "As a user, I want to test the API endpoint",
            "domain": "other",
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
            
            if generate_response.status_code == 200:
                generate_result = generate_response.json()
                new_story_id = generate_result.get("metadata", {}).get("user_story_id")
                
                if new_story_id:
                    print(f"   Generated story ID: {new_story_id}")
                    
                    # Test the new story immediately
                    detail_response = requests.get(
                        f"{base_url}/api/user-stories/{new_story_id}",
                        headers=headers
                    )
                    
                    print(f"   New story test status: {detail_response.status_code}")
                    
                    if detail_response.status_code == 200:
                        print("   ✅ SUCCESS with new story!")
                        return True
                    elif detail_response.status_code == 400:
                        error_data = detail_response.json()
                        print(f"   ❌ Error with new story: {error_data}")
                        return False
                    else:
                        print(f"   ⚠️  Unexpected status with new story: {detail_response.status_code}")
                        return False
                else:
                    print("   ❌ No story ID in generate response")
                    return False
            else:
                print(f"   ❌ Generate failed: {generate_response.text}")
                return False
                
        except Exception as e:
            print(f"   ❌ Generate test failed: {str(e)}")
            return False
    
    return success_count > 0 and error_count == 0

if __name__ == "__main__":
    success = test_with_detailed_error_capture()
    
    print("\n" + "=" * 50)
    if success:
        print("✅ ENDPOINT WORKING - No consistent errors found")
    else:
        print("❌ ENDPOINT FAILING - Consistent 'Invalid story ID format' errors")
        print("\n🔍 NEXT STEPS:")
        print("   1. Check server logs for detailed error traces")
        print("   2. The issue is likely in the response building logic")
        print("   3. Check for data type mismatches in quality scores or metadata")
    
    sys.exit(0 if success else 1)