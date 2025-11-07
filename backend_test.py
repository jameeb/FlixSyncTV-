#!/usr/bin/env python3
"""
Backend API Testing for CreatorHub Upload and Monetization APIs
Tests authentication, upload endpoints, and monetization endpoints
"""

import requests
import json
import os
from io import BytesIO

# Backend URL from frontend/.env
BACKEND_URL = "https://creativesync-3.preview.emergentagent.com/api"

# Test credentials
TEST_EMAIL = "creator@test.com"
TEST_PASSWORD = "password123"

# Global auth token
auth_token = None

def print_section(title):
    """Print a formatted section header"""
    print("\n" + "="*80)
    print(f"  {title}")
    print("="*80)

def print_result(test_name, success, details=""):
    """Print test result"""
    status = "✅ PASS" if success else "❌ FAIL"
    print(f"{status} - {test_name}")
    if details:
        print(f"    Details: {details}")

def test_authentication():
    """Test authentication and get auth token"""
    global auth_token
    
    print_section("AUTHENTICATION TEST")
    
    # Test login
    try:
        response = requests.post(
            f"{BACKEND_URL}/auth/login",
            json={"email": TEST_EMAIL, "password": TEST_PASSWORD},
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            auth_token = data.get("access_token")
            user = data.get("user", {})
            
            if auth_token and user.get("role") == "creator":
                print_result("Login", True, f"Token obtained, Role: {user.get('role')}")
                return True
            else:
                print_result("Login", False, "Token or creator role not found in response")
                return False
        else:
            print_result("Login", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Login", False, f"Exception: {str(e)}")
        return False

def test_upload_limits():
    """Test GET /api/upload/limits"""
    print_section("UPLOAD LIMITS TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/upload/limits",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check if all tiers are present
            required_tiers = ["free", "basic", "plus", "premium"]
            all_tiers_present = all(tier in data for tier in required_tiers)
            
            if all_tiers_present:
                # Check structure of one tier
                free_tier = data.get("free", {})
                has_required_fields = all(
                    field in free_tier 
                    for field in ["max_file_size_mb", "max_total_storage_gb", "allowed_formats"]
                )
                
                if has_required_fields:
                    print_result("Upload Limits", True, f"All tiers present with correct structure")
                    print(f"    Free tier: {free_tier}")
                    return True
                else:
                    print_result("Upload Limits", False, "Missing required fields in tier data")
                    return False
            else:
                print_result("Upload Limits", False, f"Missing tiers. Found: {list(data.keys())}")
                return False
        else:
            print_result("Upload Limits", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Upload Limits", False, f"Exception: {str(e)}")
        return False

def test_file_upload(endpoint, file_type, file_extension):
    """Test file upload endpoints"""
    
    if not auth_token:
        print_result(f"Upload {file_type}", False, "No auth token available")
        return False
    
    try:
        # Create a small test file
        test_content = b"Test file content for " + file_type.encode()
        test_file = BytesIO(test_content)
        test_filename = f"test_file{file_extension}"
        
        files = {
            'file': (test_filename, test_file, 'application/octet-stream')
        }
        
        headers = {
            'Authorization': f'Bearer {auth_token}'
        }
        
        response = requests.post(
            f"{BACKEND_URL}/upload/{endpoint}",
            files=files,
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["file_id", "filename", "file_type", "size_bytes", "url"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields:
                print_result(f"Upload {file_type}", True, f"File uploaded: {data.get('filename')}, Size: {data.get('size_bytes')} bytes")
                return True
            else:
                print_result(f"Upload {file_type}", False, f"Missing fields in response. Got: {list(data.keys())}")
                return False
        else:
            print_result(f"Upload {file_type}", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result(f"Upload {file_type}", False, f"Exception: {str(e)}")
        return False

def test_upload_endpoints():
    """Test all upload endpoints"""
    print_section("FILE UPLOAD TESTS")
    
    results = []
    
    # Test video upload
    results.append(test_file_upload("video", "Video", ".mp4"))
    
    # Test audio upload
    results.append(test_file_upload("audio", "Audio", ".mp3"))
    
    # Test image upload
    results.append(test_file_upload("image", "Image", ".jpg"))
    
    # Test animation upload
    results.append(test_file_upload("animation", "Animation", ".gif"))
    
    return all(results)

def test_monetization_revenue():
    """Test GET /api/monetization/revenue"""
    print_section("MONETIZATION - REVENUE TEST")
    
    if not auth_token:
        print_result("Revenue Stats", False, "No auth token available")
        return False
    
    try:
        headers = {
            'Authorization': f'Bearer {auth_token}'
        }
        
        response = requests.get(
            f"{BACKEND_URL}/monetization/revenue",
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = [
                "total_revenue", "current_month_revenue", "subscriber_count",
                "total_views", "revenue_share_eligible", "eligibility_reason"
            ]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields:
                print_result("Revenue Stats", True, 
                    f"Eligible: {data.get('revenue_share_eligible')}, "
                    f"Subscribers: {data.get('subscriber_count')}, "
                    f"Reason: {data.get('eligibility_reason')}")
                return True
            else:
                print_result("Revenue Stats", False, f"Missing fields. Got: {list(data.keys())}")
                return False
        else:
            print_result("Revenue Stats", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Revenue Stats", False, f"Exception: {str(e)}")
        return False

def test_monetization_payouts():
    """Test GET /api/monetization/payouts"""
    
    if not auth_token:
        print_result("Payouts", False, "No auth token available")
        return False
    
    try:
        headers = {
            'Authorization': f'Bearer {auth_token}'
        }
        
        response = requests.get(
            f"{BACKEND_URL}/monetization/payouts",
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Should return a list (may be empty)
            if isinstance(data, list):
                print_result("Payouts", True, f"Returned {len(data)} payouts")
                return True
            else:
                print_result("Payouts", False, f"Expected list, got: {type(data)}")
                return False
        else:
            print_result("Payouts", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Payouts", False, f"Exception: {str(e)}")
        return False

def test_monetization_subscribers():
    """Test GET /api/monetization/subscribers"""
    
    if not auth_token:
        print_result("Subscribers", False, "No auth token available")
        return False
    
    try:
        headers = {
            'Authorization': f'Bearer {auth_token}'
        }
        
        response = requests.get(
            f"{BACKEND_URL}/monetization/subscribers",
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Should return a list (may be empty)
            if isinstance(data, list):
                print_result("Subscribers", True, f"Returned {len(data)} subscribers")
                return True
            else:
                print_result("Subscribers", False, f"Expected list, got: {type(data)}")
                return False
        else:
            print_result("Subscribers", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Subscribers", False, f"Exception: {str(e)}")
        return False

def test_monetization_analytics():
    """Test GET /api/monetization/analytics"""
    
    if not auth_token:
        print_result("Analytics", False, "No auth token available")
        return False
    
    try:
        headers = {
            'Authorization': f'Bearer {auth_token}'
        }
        
        response = requests.get(
            f"{BACKEND_URL}/monetization/analytics",
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check for expected analytics fields
            expected_fields = [
                "views_by_episode", "revenue_by_month", "subscriber_growth",
                "watch_time_hours", "average_view_duration", "engagement_rate"
            ]
            has_all_fields = all(field in data for field in expected_fields)
            
            if has_all_fields:
                print_result("Analytics", True, f"All analytics fields present")
                return True
            else:
                print_result("Analytics", False, f"Missing fields. Got: {list(data.keys())}")
                return False
        else:
            print_result("Analytics", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Analytics", False, f"Exception: {str(e)}")
        return False

def test_monetization_endpoints():
    """Test all monetization endpoints"""
    print_section("MONETIZATION TESTS")
    
    results = []
    
    # Test revenue stats
    results.append(test_monetization_revenue())
    
    # Test payouts
    results.append(test_monetization_payouts())
    
    # Test subscribers
    results.append(test_monetization_subscribers())
    
    # Test analytics
    results.append(test_monetization_analytics())
    
    return all(results)

def main():
    """Run all tests"""
    print("\n" + "="*80)
    print("  CREATORHUB BACKEND API TESTS")
    print("  Testing Upload and Monetization APIs")
    print("="*80)
    print(f"Backend URL: {BACKEND_URL}")
    print(f"Test User: {TEST_EMAIL}")
    
    results = {
        "Authentication": False,
        "Upload Limits": False,
        "File Uploads": False,
        "Monetization": False
    }
    
    # Test authentication first
    results["Authentication"] = test_authentication()
    
    if not results["Authentication"]:
        print("\n❌ Authentication failed. Cannot proceed with other tests.")
        return
    
    # Test upload limits (no auth required)
    results["Upload Limits"] = test_upload_limits()
    
    # Test file uploads (requires auth)
    results["File Uploads"] = test_upload_endpoints()
    
    # Test monetization endpoints (requires auth)
    results["Monetization"] = test_monetization_endpoints()
    
    # Print summary
    print_section("TEST SUMMARY")
    for test_name, passed in results.items():
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{status} - {test_name}")
    
    all_passed = all(results.values())
    print("\n" + "="*80)
    if all_passed:
        print("  ✅ ALL TESTS PASSED")
    else:
        print("  ❌ SOME TESTS FAILED")
    print("="*80 + "\n")

if __name__ == "__main__":
    main()
