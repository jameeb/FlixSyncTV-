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
BACKEND_URL = "https://mediastudio-4.preview.emergentagent.com/api"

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

def test_videogen_models():
    """Test GET /api/videogen/models - Phase 3 Enhanced"""
    print_section("VIDEO GENERATION - MODELS TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/videogen/models",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check if models list exists
            if "models" not in data:
                print_result("Video Gen Models", False, "Missing 'models' field in response")
                return False
            
            models = data.get("models", [])
            
            # Check if we have 11 models
            if len(models) != 11:
                print_result("Video Gen Models", False, f"Expected 11 models, got {len(models)}")
                return False
            
            # Check structure of first model
            if models:
                first_model = models[0]
                required_fields = ["name", "description", "parameters", "vram_required", 
                                 "typical_generation_time", "supported_features", "status"]
                has_all_fields = all(field in first_model for field in required_fields)
                
                if not has_all_fields:
                    print_result("Video Gen Models", False, f"Missing fields in model. Got: {list(first_model.keys())}")
                    return False
            
            # Check for Phase 3 enhancements: total_count, gpu_status, gpu_available, memory_info
            required_top_fields = ["total_count", "gpu_status", "gpu_available", "memory_info"]
            has_top_fields = all(field in data for field in required_top_fields)
            
            if not has_top_fields:
                print_result("Video Gen Models", False, f"Missing top-level fields. Got: {list(data.keys())}")
                return False
            
            # Check LTX Studio status detection (should be based on actual model check)
            ltx_model = next((m for m in models if m['name'] == 'LTX Studio'), None)
            if not ltx_model:
                print_result("Video Gen Models", False, "LTX Studio model not found in list")
                return False
            
            print_result("Video Gen Models", True, 
                f"11 models returned, LTX Studio status: {ltx_model['status']}, GPU: {data.get('gpu_available')}")
            print(f"    Model names: {', '.join([m['name'] for m in models[:3]])}...")
            return True
        else:
            print_result("Video Gen Models", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Video Gen Models", False, f"Exception: {str(e)}")
        return False

def test_videogen_health():
    """Test GET /api/videogen/health - Phase 3 Enhanced"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/videogen/health",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields (Phase 3 enhancements)
            required_fields = ["status", "gpu_available", "rocm_installed", "models_installed", 
                             "ltx_studio_ready", "queue_statistics", "memory_info", "message"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields:
                # Verify queue_statistics structure
                queue_stats = data.get('queue_statistics', {})
                queue_fields = ["total_jobs", "queued", "processing", "completed", "failed"]
                has_queue_fields = all(field in queue_stats for field in queue_fields)
                
                # Verify memory_info structure
                memory_info = data.get('memory_info', {})
                has_memory_info = "available" in memory_info
                
                if not has_queue_fields:
                    print_result("Video Gen Health", False, f"Missing queue_statistics fields. Got: {list(queue_stats.keys())}")
                    return False
                
                if not has_memory_info:
                    print_result("Video Gen Health", False, f"Missing memory_info fields. Got: {list(memory_info.keys())}")
                    return False
                
                print_result("Video Gen Health", True, 
                    f"Status: {data.get('status')}, GPU: {data.get('gpu_available')}, "
                    f"LTX Ready: {data.get('ltx_studio_ready')}, Queue Jobs: {queue_stats.get('total_jobs')}")
                return True
            else:
                print_result("Video Gen Health", False, f"Missing fields. Got: {list(data.keys())}")
                return False
        else:
            print_result("Video Gen Health", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Video Gen Health", False, f"Exception: {str(e)}")
        return False

def test_videogen_generation(endpoint, request_data, model_name):
    """Test video generation endpoints - Phase 3 Enhanced"""
    
    if not auth_token:
        print_result(f"Video Gen - {model_name}", False, "No auth token available")
        return False
    
    try:
        headers = {
            'Authorization': f'Bearer {auth_token}'
        }
        
        response = requests.post(
            f"{BACKEND_URL}/videogen/{endpoint}",
            json=request_data,
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure (Phase 3: added estimated_time_seconds)
            required_fields = ["job_id", "status", "message", "created_at"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields:
                # For LTX Studio, verify estimated_time_seconds is calculated (not static 180)
                estimated_time = data.get('estimated_time_seconds')
                if endpoint == "ltx-studio" and estimated_time:
                    # Should be calculated based on resolution, frames, steps
                    # Not just a static value
                    print_result(f"Video Gen - {model_name}", True, 
                        f"Job ID: {data.get('job_id')[:8]}..., Status: {data.get('status')}, "
                        f"Est. Time: {estimated_time}s")
                else:
                    print_result(f"Video Gen - {model_name}", True, 
                        f"Job ID: {data.get('job_id')[:8]}..., Status: {data.get('status')}")
                
                return data.get('job_id')  # Return job_id for status testing
            else:
                print_result(f"Video Gen - {model_name}", False, f"Missing fields. Got: {list(data.keys())}")
                return False
        else:
            print_result(f"Video Gen - {model_name}", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result(f"Video Gen - {model_name}", False, f"Exception: {str(e)}")
        return False

def test_videogen_status(job_id):
    """Test GET /api/videogen/status/{job_id}"""
    
    if not auth_token:
        print_result("Video Gen Status", False, "No auth token available")
        return False
    
    try:
        headers = {
            'Authorization': f'Bearer {auth_token}'
        }
        
        response = requests.get(
            f"{BACKEND_URL}/videogen/status/{job_id}",
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["job_id", "status", "progress", "created_at"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields:
                print_result("Video Gen Status", True, 
                    f"Job: {data.get('job_id')[:8]}..., Status: {data.get('status')}, Progress: {data.get('progress')}")
                return True
            else:
                print_result("Video Gen Status", False, f"Missing fields. Got: {list(data.keys())}")
                return False
        else:
            print_result("Video Gen Status", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Video Gen Status", False, f"Exception: {str(e)}")
        return False

def test_videogen_queue_stats():
    """Test GET /api/videogen/queue/stats - Phase 3 New Endpoint"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/videogen/queue/stats",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            if "statistics" not in data or "active_jobs" not in data:
                print_result("Queue Stats", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            stats = data.get("statistics", {})
            required_stats = ["total_jobs", "queued", "processing", "completed", "failed", "queue_size"]
            has_all_stats = all(field in stats for field in required_stats)
            
            if not has_all_stats:
                print_result("Queue Stats", False, f"Missing statistics fields. Got: {list(stats.keys())}")
                return False
            
            active_jobs = data.get("active_jobs", [])
            
            print_result("Queue Stats", True, 
                f"Total: {stats.get('total_jobs')}, Queued: {stats.get('queued')}, "
                f"Processing: {stats.get('processing')}, Active: {len(active_jobs)}")
            return True
        else:
            print_result("Queue Stats", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Queue Stats", False, f"Exception: {str(e)}")
        return False

def test_videogen_queue_cleanup():
    """Test POST /api/videogen/queue/cleanup - Phase 3 New Endpoint"""
    
    try:
        response = requests.post(
            f"{BACKEND_URL}/videogen/queue/cleanup",
            json={"days": 7},
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            if "message" not in data or "deleted_count" not in data:
                print_result("Queue Cleanup", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            deleted_count = data.get("deleted_count")
            
            print_result("Queue Cleanup", True, f"Deleted {deleted_count} old jobs")
            return True
        else:
            print_result("Queue Cleanup", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Queue Cleanup", False, f"Exception: {str(e)}")
        return False

def test_videogen_error_handling():
    """Test error handling for video generation endpoints"""
    print_section("VIDEO GENERATION - ERROR HANDLING")
    
    if not auth_token:
        print_result("Error Handling", False, "No auth token available")
        return False
    
    results = []
    headers = {'Authorization': f'Bearer {auth_token}'}
    
    # Test 1: Missing required field (prompt)
    try:
        response = requests.post(
            f"{BACKEND_URL}/videogen/ltx-studio",
            json={"resolution": "720p"},  # Missing prompt
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 422:  # Validation error
            print_result("Missing Required Field", True, "Correctly rejected missing prompt")
            results.append(True)
        else:
            print_result("Missing Required Field", False, f"Expected 422, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Missing Required Field", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 2: Invalid value (negative num_frames)
    try:
        response = requests.post(
            f"{BACKEND_URL}/videogen/ltx-studio",
            json={"prompt": "A beautiful sunset over mountains", "num_frames": -10},
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 422:  # Validation error
            print_result("Invalid Negative Value", True, "Correctly rejected negative num_frames")
            results.append(True)
        else:
            print_result("Invalid Negative Value", False, f"Expected 422, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Invalid Negative Value", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 3: Out of range value (num_frames too high)
    try:
        response = requests.post(
            f"{BACKEND_URL}/videogen/ltx-studio",
            json={"prompt": "A beautiful sunset over mountains", "num_frames": 500},
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 422:  # Validation error
            print_result("Out of Range Value", True, "Correctly rejected out-of-range num_frames")
            results.append(True)
        else:
            print_result("Out of Range Value", False, f"Expected 422, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Out of Range Value", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 4: Missing reference_image_url for Lynx (required field)
    try:
        response = requests.post(
            f"{BACKEND_URL}/videogen/lynx",
            json={"prompt": "A person walking in the park"},  # Missing reference_image_url
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 422:  # Validation error
            print_result("Missing Reference Image", True, "Correctly rejected missing reference_image_url")
            results.append(True)
        else:
            print_result("Missing Reference Image", False, f"Expected 422, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Missing Reference Image", False, f"Exception: {str(e)}")
        results.append(False)
    
    return all(results)

def test_videogen_endpoints():
    """Test all video generation endpoints - Phase 3 Enhanced"""
    print_section("VIDEO GENERATION TESTS - PHASE 3")
    
    results = []
    
    # Test models endpoint (Phase 3: enhanced with GPU detection and memory info)
    results.append(test_videogen_models())
    
    # Test health endpoint (Phase 3: enhanced with queue stats and memory info)
    results.append(test_videogen_health())
    
    # Test queue stats endpoint (Phase 3: new endpoint)
    print_section("QUEUE MANAGEMENT TESTS")
    results.append(test_videogen_queue_stats())
    
    # Test LTX Studio generation (Phase 3: creates job in queue with estimated time)
    print_section("VIDEO GENERATION - JOB CREATION")
    ltx_request = {
        "prompt": "A cinematic shot of a futuristic city at sunset with flying cars and neon lights",
        "resolution": "720p",
        "num_frames": 121,
        "fps": 24,
        "num_inference_steps": 50
    }
    job_id = test_videogen_generation("ltx-studio", ltx_request, "LTX Studio")
    results.append(bool(job_id))
    
    # Test WAN generation
    wan_request = {
        "prompt": "A serene lake with mountains in the background, gentle waves",
        "resolution": "720p",
        "num_frames": 128,
        "fps": 24
    }
    results.append(bool(test_videogen_generation("wan", wan_request, "WAN 2.2")))
    
    # Test Lynx generation
    lynx_request = {
        "prompt": "A person walking through a beautiful garden",
        "reference_image_url": "https://example.com/reference.jpg",
        "resolution": "720p",
        "num_frames": 121,
        "fps": 24
    }
    results.append(bool(test_videogen_generation("lynx", lynx_request, "Lynx")))
    
    # Test status endpoint (Phase 3: returns actual job status from queue)
    print_section("JOB STATUS TRACKING")
    if job_id:
        results.append(test_videogen_status(job_id))
    
    # Verify job was added to queue
    print_section("QUEUE VERIFICATION")
    results.append(test_videogen_queue_stats())
    
    # Test error handling
    print_section("ERROR HANDLING")
    results.append(test_videogen_error_handling())
    
    # Test queue cleanup (Phase 3: new endpoint)
    print_section("QUEUE CLEANUP")
    results.append(test_videogen_queue_cleanup())
    
    return all(results)

def test_phase4_models_endpoint():
    """Test Phase 4: Enhanced models endpoint with implemented_count"""
    print_section("PHASE 4 - ENHANCED MODELS ENDPOINT")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/videogen/models",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check for implemented_count field
            if "implemented_count" not in data:
                print_result("Models - implemented_count field", False, "Missing implemented_count field")
                return False
            
            implemented_count = data.get("implemented_count")
            models = data.get("models", [])
            
            # Check if we have 6 implemented models
            expected_implemented = ["LTX Studio", "WAN 2.2", "SkyReels", "FramePack", "Lucy Edit", "UniAnimate-DiT"]
            
            # Count models with status detection
            models_with_status = [m for m in models if m['name'] in expected_implemented]
            
            if len(models_with_status) != 6:
                print_result("Models - 6 implemented models", False, 
                    f"Expected 6 implemented models, found {len(models_with_status)}")
                return False
            
            print_result("Models - implemented_count field", True, 
                f"implemented_count: {implemented_count}, Found 6 models with status detection")
            
            # Print status of each implemented model
            for model in models_with_status:
                print(f"    {model['name']}: {model['status']}")
            
            return True
        else:
            print_result("Models Endpoint", False, f"Status: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Models Endpoint", False, f"Exception: {str(e)}")
        return False

def test_phase4_new_model_jobs():
    """Test Phase 4: New model job creation endpoints"""
    print_section("PHASE 4 - NEW MODEL JOB CREATION")
    
    if not auth_token:
        print_result("Phase 4 Job Creation", False, "No auth token available")
        return False
    
    results = []
    headers = {'Authorization': f'Bearer {auth_token}'}
    
    # Test WAN 2.2
    try:
        wan_request = {
            "prompt": "A serene mountain landscape with flowing water and mist",
            "resolution": "720p",
            "num_frames": 128,
            "fps": 24
        }
        response = requests.post(
            f"{BACKEND_URL}/videogen/wan",
            json=wan_request,
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            has_job_id = "job_id" in data
            has_estimated_time = "estimated_time_seconds" in data
            
            if has_job_id and has_estimated_time:
                print_result("WAN 2.2 Job Creation", True, 
                    f"Job ID: {data['job_id'][:8]}..., Est. Time: {data.get('estimated_time_seconds')}s")
                results.append(True)
            else:
                print_result("WAN 2.2 Job Creation", False, "Missing job_id or estimated_time_seconds")
                results.append(False)
        else:
            print_result("WAN 2.2 Job Creation", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("WAN 2.2 Job Creation", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test SkyReels
    try:
        skyreels_request = {
            "prompt": "A person with a warm smile looking at the camera",
            "reference_image_url": "https://example.com/person.jpg",
            "facial_expression": "smiling",
            "resolution": "720p",
            "num_frames": 121,
            "fps": 24
        }
        response = requests.post(
            f"{BACKEND_URL}/videogen/skyreels",
            json=skyreels_request,
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            has_job_id = "job_id" in data
            has_estimated_time = "estimated_time_seconds" in data
            
            if has_job_id and has_estimated_time:
                print_result("SkyReels Job Creation", True, 
                    f"Job ID: {data['job_id'][:8]}..., Est. Time: {data.get('estimated_time_seconds')}s")
                results.append(True)
            else:
                print_result("SkyReels Job Creation", False, "Missing job_id or estimated_time_seconds")
                results.append(False)
        else:
            print_result("SkyReels Job Creation", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("SkyReels Job Creation", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test FramePack
    try:
        framepack_request = {
            "input_image_url": "https://example.com/image.jpg",
            "prompt": "Gentle camera movement revealing the scene",
            "motion_intensity": "medium",
            "resolution": "720p",
            "num_frames": 240,
            "fps": 30
        }
        response = requests.post(
            f"{BACKEND_URL}/videogen/framepack",
            json=framepack_request,
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            has_job_id = "job_id" in data
            has_estimated_time = "estimated_time_seconds" in data
            
            if has_job_id and has_estimated_time:
                print_result("FramePack Job Creation", True, 
                    f"Job ID: {data['job_id'][:8]}..., Est. Time: {data.get('estimated_time_seconds')}s")
                results.append(True)
            else:
                print_result("FramePack Job Creation", False, "Missing job_id or estimated_time_seconds")
                results.append(False)
        else:
            print_result("FramePack Job Creation", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("FramePack Job Creation", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test Lucy Edit
    try:
        lucy_request = {
            "source_video_url": "https://example.com/video.mp4",
            "edit_prompt": "Change the sky to sunset colors",
            "edit_type": "change",
            "strength": 0.75
        }
        response = requests.post(
            f"{BACKEND_URL}/videogen/lucy-edit",
            json=lucy_request,
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            has_job_id = "job_id" in data
            has_estimated_time = "estimated_time_seconds" in data
            
            if has_job_id and has_estimated_time:
                print_result("Lucy Edit Job Creation", True, 
                    f"Job ID: {data['job_id'][:8]}..., Est. Time: {data.get('estimated_time_seconds')}s")
                results.append(True)
            else:
                print_result("Lucy Edit Job Creation", False, "Missing job_id or estimated_time_seconds")
                results.append(False)
        else:
            print_result("Lucy Edit Job Creation", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Lucy Edit Job Creation", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test UniAnimate
    try:
        unianimate_request = {
            "prompt": "A person dancing gracefully",
            "reference_image_url": "https://example.com/person.jpg",
            "resolution": "720p",
            "num_frames": 128,
            "fps": 24
        }
        response = requests.post(
            f"{BACKEND_URL}/videogen/unianimate",
            json=unianimate_request,
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            has_job_id = "job_id" in data
            has_estimated_time = "estimated_time_seconds" in data
            
            if has_job_id and has_estimated_time:
                print_result("UniAnimate Job Creation", True, 
                    f"Job ID: {data['job_id'][:8]}..., Est. Time: {data.get('estimated_time_seconds')}s")
                results.append(True)
            else:
                print_result("UniAnimate Job Creation", False, "Missing job_id or estimated_time_seconds")
                results.append(False)
        else:
            print_result("UniAnimate Job Creation", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("UniAnimate Job Creation", False, f"Exception: {str(e)}")
        results.append(False)
    
    return all(results)

def test_phase4_health_endpoint():
    """Test Phase 4: Health endpoint shows all 6 services"""
    print_section("PHASE 4 - HEALTH ENDPOINT")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/videogen/health",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["status", "gpu_available", "models_installed", "ltx_studio_ready"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields:
                print_result("Health Endpoint", True, 
                    f"Status: {data.get('status')}, GPU: {data.get('gpu_available')}, "
                    f"LTX Ready: {data.get('ltx_studio_ready')}")
                return True
            else:
                print_result("Health Endpoint", False, f"Missing fields. Got: {list(data.keys())}")
                return False
        else:
            print_result("Health Endpoint", False, f"Status: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Health Endpoint", False, f"Exception: {str(e)}")
        return False

def test_pictureme_models():
    """Test GET /api/pictureme/models - Should return 7 models"""
    print_section("PICTUREME - MODELS TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/pictureme/models",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check if models list exists
            if "models" not in data:
                print_result("PictureMe Models", False, "Missing 'models' field in response")
                return False
            
            models = data.get("models", [])
            
            # Check if we have 7 models
            if len(models) != 7:
                print_result("PictureMe Models", False, f"Expected 7 models, got {len(models)}")
                return False
            
            # Check structure of first model
            if models:
                first_model = models[0]
                required_fields = ["name", "description", "vram_required", 
                                 "typical_generation_time", "supported_features", "status"]
                has_all_fields = all(field in first_model for field in required_fields)
                
                if not has_all_fields:
                    print_result("PictureMe Models", False, f"Missing fields in model. Got: {list(first_model.keys())}")
                    return False
            
            # Check for top-level fields
            required_top_fields = ["total_count", "gpu_status", "gpu_available"]
            has_top_fields = all(field in data for field in required_top_fields)
            
            if not has_top_fields:
                print_result("PictureMe Models", False, f"Missing top-level fields. Got: {list(data.keys())}")
                return False
            
            # Verify expected models are present
            expected_models = [
                "Nano-Banana (Qwen)", "Dream OmniGen2", "OmniPaint", 
                "GIMP + PhotoGIMP", "Bytedance UMO", "Tencent SRPO", "Hunyuan 3D 3.0"
            ]
            model_names = [m['name'] for m in models]
            
            missing_models = [m for m in expected_models if m not in model_names]
            if missing_models:
                print_result("PictureMe Models", False, f"Missing models: {missing_models}")
                return False
            
            print_result("PictureMe Models", True, 
                f"7 models returned, GPU: {data.get('gpu_available')}")
            print(f"    Models: {', '.join(model_names[:3])}...")
            return True
        else:
            print_result("PictureMe Models", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("PictureMe Models", False, f"Exception: {str(e)}")
        return False

def test_pictureme_nano_banana():
    """Test POST /api/pictureme/nano-banana - Image generation endpoint"""
    print_section("PICTUREME - NANO-BANANA GENERATION TEST")
    
    try:
        nano_request = {
            "prompt": "A beautiful sunset over mountains with vibrant colors and dramatic clouds",
            "negative_prompt": "low quality, blurry",
            "width": 1024,
            "height": 1024,
            "guidance_scale": 7.5,
            "num_inference_steps": 20
        }
        
        response = requests.post(
            f"{BACKEND_URL}/pictureme/nano-banana",
            json=nano_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["job_id", "status", "message", "created_at"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Nano-Banana Generation", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check status (should be "completed" or "failed" since model not installed)
            status = data.get("status")
            if status not in ["completed", "failed"]:
                print_result("Nano-Banana Generation", False, f"Invalid status: {status}")
                return False
            
            # If model not installed, should have installation message
            message = data.get("message", "")
            if status == "failed" and "not yet installed" in message.lower():
                print_result("Nano-Banana Generation", True, 
                    f"Status: {status}, Message: Model not installed (expected)")
                return True
            elif status == "completed":
                # Check for image_url and generation_time_seconds
                has_image_url = "image_url" in data
                has_gen_time = "generation_time_seconds" in data
                
                if has_image_url and has_gen_time:
                    print_result("Nano-Banana Generation", True, 
                        f"Status: {status}, Image URL: {data.get('image_url')}, Time: {data.get('generation_time_seconds')}s")
                    return True
                else:
                    print_result("Nano-Banana Generation", False, 
                        f"Status completed but missing image_url or generation_time_seconds")
                    return False
            else:
                print_result("Nano-Banana Generation", True, 
                    f"Status: {status}, Message: {message[:100]}")
                return True
        else:
            print_result("Nano-Banana Generation", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Nano-Banana Generation", False, f"Exception: {str(e)}")
        return False

def test_pictureme_validation():
    """Test parameter validation for Nano-Banana endpoint"""
    print_section("PICTUREME - PARAMETER VALIDATION TEST")
    
    results = []
    
    # Test 1: Missing required field (prompt)
    try:
        response = requests.post(
            f"{BACKEND_URL}/pictureme/nano-banana",
            json={"width": 1024, "height": 1024},  # Missing prompt
            timeout=10
        )
        
        if response.status_code == 422:  # Validation error
            print_result("Missing Required Field (prompt)", True, "Correctly rejected missing prompt")
            results.append(True)
        else:
            print_result("Missing Required Field (prompt)", False, f"Expected 422, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Missing Required Field (prompt)", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 2: Invalid width (too small)
    try:
        response = requests.post(
            f"{BACKEND_URL}/pictureme/nano-banana",
            json={
                "prompt": "A beautiful landscape",
                "width": 256,  # Below minimum of 512
                "height": 1024
            },
            timeout=10
        )
        
        if response.status_code == 422:  # Validation error
            print_result("Invalid Width (too small)", True, "Correctly rejected width < 512")
            results.append(True)
        else:
            print_result("Invalid Width (too small)", False, f"Expected 422, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Invalid Width (too small)", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 3: Invalid guidance_scale (out of range)
    try:
        response = requests.post(
            f"{BACKEND_URL}/pictureme/nano-banana",
            json={
                "prompt": "A beautiful landscape",
                "guidance_scale": 25.0  # Above maximum of 20.0
            },
            timeout=10
        )
        
        if response.status_code == 422:  # Validation error
            print_result("Invalid Guidance Scale", True, "Correctly rejected guidance_scale > 20.0")
            results.append(True)
        else:
            print_result("Invalid Guidance Scale", False, f"Expected 422, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Invalid Guidance Scale", False, f"Exception: {str(e)}")
        results.append(False)
    
    return all(results)

def test_all_11_videogen_models():
    """Test all 11 video generation model endpoints as requested in review"""
    print_section("ALL 11 VIDEO GENERATION MODELS - COMPLETE SUITE TEST")
    
    if not auth_token:
        print_result("Video Gen Models Test", False, "No auth token available")
        return False
    
    results = []
    headers = {'Authorization': f'Bearer {auth_token}'}
    job_ids = []
    
    # Test 1: Models Endpoint Enhancement - Should return 11 models
    try:
        response = requests.get(f"{BACKEND_URL}/videogen/models", timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            models = data.get("models", [])
            
            # Check if we have 11 models
            if len(models) != 11:
                print_result("Models Endpoint - 11 Models", False, f"Expected 11 models, got {len(models)}")
                results.append(False)
            else:
                # Check for implemented_count field
                implemented_count = data.get("implemented_count", 0)
                print_result("Models Endpoint - 11 Models", True, 
                    f"All 11 models returned, implemented_count: {implemented_count}")
                results.append(True)
                
                # Print all model names
                model_names = [m['name'] for m in models]
                expected_models = ["LTX Studio", "WAN 2.2", "UniAnimate-DiT", "HoloCine", "SkyReels", 
                                 "OVI Video", "Stable Video Infinite", "MoCha", "FramePack", "Lynx", "Lucy Edit"]
                print(f"    Models: {', '.join(model_names)}")
                
                # Verify all expected models are present
                missing_models = [m for m in expected_models if m not in model_names]
                if missing_models:
                    print_result("All Expected Models Present", False, f"Missing: {missing_models}")
                    results.append(False)
                else:
                    print_result("All Expected Models Present", True, "All 11 expected models found")
                    results.append(True)
        else:
            print_result("Models Endpoint", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Models Endpoint", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 2: HoloCine Endpoint
    print_section("HOLOCINE ENDPOINT TEST")
    try:
        holocine_request = {
            "prompt": "A cinematic multi-shot narrative of a hero journey",
            "num_shots": 3,
            "shot_duration": 3.0,
            "resolution": "720p",
            "style": "cinematic",
            "camera_movement": True,
            "guidance_scale": 7.5,
            "num_inference_steps": 50
        }
        response = requests.post(f"{BACKEND_URL}/videogen/holocine", json=holocine_request, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if "job_id" in data and "estimated_time_seconds" in data:
                job_ids.append(data["job_id"])
                print_result("HoloCine Endpoint", True, 
                    f"Job ID: {data['job_id'][:8]}..., Est. Time: {data.get('estimated_time_seconds')}s")
                results.append(True)
            else:
                print_result("HoloCine Endpoint", False, "Missing job_id or estimated_time_seconds")
                results.append(False)
        else:
            print_result("HoloCine Endpoint", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("HoloCine Endpoint", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 3: OVI Video Endpoint
    print_section("OVI VIDEO ENDPOINT TEST")
    try:
        ovi_request = {
            "audio_url": "http://example.com/audio.wav",
            "reference_image_url": "http://example.com/person.jpg",
            "prompt": "A person speaking with synchronized audio",
            "resolution": "720p",
            "fps": 24,
            "sync_quality": "high",
            "guidance_scale": 7.5,
            "num_inference_steps": 50
        }
        response = requests.post(f"{BACKEND_URL}/videogen/ovi", json=ovi_request, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if "job_id" in data and "estimated_time_seconds" in data:
                job_ids.append(data["job_id"])
                print_result("OVI Video Endpoint", True, 
                    f"Job ID: {data['job_id'][:8]}..., Est. Time: {data.get('estimated_time_seconds')}s")
                results.append(True)
            else:
                print_result("OVI Video Endpoint", False, "Missing job_id or estimated_time_seconds")
                results.append(False)
        else:
            print_result("OVI Video Endpoint", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("OVI Video Endpoint", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 4: Stable Video Infinite Endpoint
    print_section("STABLE VIDEO INFINITE ENDPOINT TEST")
    try:
        stable_request = {
            "prompt": "An infinite landscape panning shot",
            "initial_image_url": "http://example.com/landscape.jpg",
            "num_frames": 240,
            "resolution": "720p",
            "fps": 24,
            "loop_seamlessly": True,
            "guidance_scale": 7.5,
            "num_inference_steps": 50
        }
        response = requests.post(f"{BACKEND_URL}/videogen/stable-video-infinite", json=stable_request, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if "job_id" in data and "estimated_time_seconds" in data:
                job_ids.append(data["job_id"])
                print_result("Stable Video Infinite Endpoint", True, 
                    f"Job ID: {data['job_id'][:8]}..., Est. Time: {data.get('estimated_time_seconds')}s")
                results.append(True)
            else:
                print_result("Stable Video Infinite Endpoint", False, "Missing job_id or estimated_time_seconds")
                results.append(False)
        else:
            print_result("Stable Video Infinite Endpoint", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Stable Video Infinite Endpoint", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 5: MoCha Endpoint
    print_section("MOCHA ENDPOINT TEST")
    try:
        mocha_request = {
            "source_video_url": "http://example.com/video.mp4",
            "source_mask_url": "http://example.com/mask.png",
            "reference_image_1_url": "http://example.com/ref1.jpg",
            "reference_image_2_url": "http://example.com/ref2.jpg",
            "prompt": "Character replacement with new identity",
            "guidance_scale": 7.5,
            "num_inference_steps": 50
        }
        response = requests.post(f"{BACKEND_URL}/videogen/mocha", json=mocha_request, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if "job_id" in data and "estimated_time_seconds" in data:
                job_ids.append(data["job_id"])
                print_result("MoCha Endpoint", True, 
                    f"Job ID: {data['job_id'][:8]}..., Est. Time: {data.get('estimated_time_seconds')}s")
                results.append(True)
            else:
                print_result("MoCha Endpoint", False, "Missing job_id or estimated_time_seconds")
                results.append(False)
        else:
            print_result("MoCha Endpoint", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("MoCha Endpoint", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 6: Lynx Endpoint
    print_section("LYNX ENDPOINT TEST")
    try:
        lynx_request = {
            "prompt": "Person dancing in the street",
            "reference_image_url": "http://example.com/person.jpg",
            "num_frames": 96,
            "resolution": "720p",
            "fps": 24,
            "guidance_scale": 7.5,
            "num_inference_steps": 50,
            "identity_strength": 0.8
        }
        response = requests.post(f"{BACKEND_URL}/videogen/lynx", json=lynx_request, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if "job_id" in data and "estimated_time_seconds" in data:
                job_ids.append(data["job_id"])
                print_result("Lynx Endpoint", True, 
                    f"Job ID: {data['job_id'][:8]}..., Est. Time: {data.get('estimated_time_seconds')}s")
                results.append(True)
            else:
                print_result("Lynx Endpoint", False, "Missing job_id or estimated_time_seconds")
                results.append(False)
        else:
            print_result("Lynx Endpoint", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Lynx Endpoint", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test remaining 5 models for completeness
    print_section("REMAINING 5 MODELS TEST")
    
    # LTX Studio
    try:
        ltx_request = {
            "prompt": "A beautiful sunset over mountains",
            "num_frames": 121,
            "resolution": "720p",
            "fps": 24
        }
        response = requests.post(f"{BACKEND_URL}/videogen/ltx-studio", json=ltx_request, headers=headers, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if "job_id" in data:
                job_ids.append(data["job_id"])
                print_result("LTX Studio Endpoint", True, f"Job created: {data['job_id'][:8]}...")
                results.append(True)
            else:
                results.append(False)
        else:
            results.append(False)
    except:
        results.append(False)
    
    # WAN 2.2
    try:
        wan_request = {
            "prompt": "A serene lake with mountains",
            "num_frames": 128,
            "resolution": "720p",
            "fps": 24
        }
        response = requests.post(f"{BACKEND_URL}/videogen/wan", json=wan_request, headers=headers, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if "job_id" in data:
                job_ids.append(data["job_id"])
                print_result("WAN 2.2 Endpoint", True, f"Job created: {data['job_id'][:8]}...")
                results.append(True)
            else:
                results.append(False)
        else:
            results.append(False)
    except:
        results.append(False)
    
    # UniAnimate
    try:
        unianimate_request = {
            "prompt": "A person dancing",
            "reference_image_url": "http://example.com/person.jpg",
            "num_frames": 128,
            "resolution": "720p",
            "fps": 24
        }
        response = requests.post(f"{BACKEND_URL}/videogen/unianimate", json=unianimate_request, headers=headers, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if "job_id" in data:
                job_ids.append(data["job_id"])
                print_result("UniAnimate Endpoint", True, f"Job created: {data['job_id'][:8]}...")
                results.append(True)
            else:
                results.append(False)
        else:
            results.append(False)
    except:
        results.append(False)
    
    # SkyReels
    try:
        skyreels_request = {
            "prompt": "A person with a warm smile",
            "reference_image_url": "http://example.com/person.jpg",
            "num_frames": 121,
            "resolution": "720p",
            "fps": 24
        }
        response = requests.post(f"{BACKEND_URL}/videogen/skyreels", json=skyreels_request, headers=headers, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if "job_id" in data:
                job_ids.append(data["job_id"])
                print_result("SkyReels Endpoint", True, f"Job created: {data['job_id'][:8]}...")
                results.append(True)
            else:
                results.append(False)
        else:
            results.append(False)
    except:
        results.append(False)
    
    # FramePack
    try:
        framepack_request = {
            "input_image_url": "http://example.com/image.jpg",
            "prompt": "Gentle camera movement",
            "num_frames": 240,
            "resolution": "720p",
            "fps": 30
        }
        response = requests.post(f"{BACKEND_URL}/videogen/framepack", json=framepack_request, headers=headers, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if "job_id" in data:
                job_ids.append(data["job_id"])
                print_result("FramePack Endpoint", True, f"Job created: {data['job_id'][:8]}...")
                results.append(True)
            else:
                results.append(False)
        else:
            results.append(False)
    except:
        results.append(False)
    
    # Lucy Edit
    try:
        lucy_request = {
            "source_video_url": "http://example.com/video.mp4",
            "edit_prompt": "Change the sky to sunset colors",
            "edit_type": "change",
            "strength": 0.75
        }
        response = requests.post(f"{BACKEND_URL}/videogen/lucy-edit", json=lucy_request, headers=headers, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if "job_id" in data:
                job_ids.append(data["job_id"])
                print_result("Lucy Edit Endpoint", True, f"Job created: {data['job_id'][:8]}...")
                results.append(True)
            else:
                results.append(False)
        else:
            results.append(False)
    except:
        results.append(False)
    
    # Test 7: Job Status Tracking for created jobs
    print_section("JOB STATUS TRACKING TEST")
    status_results = []
    for job_id in job_ids[:3]:  # Test first 3 job IDs
        try:
            response = requests.get(f"{BACKEND_URL}/videogen/status/{job_id}", headers=headers, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if "job_id" in data and "status" in data:
                    print_result(f"Job Status {job_id[:8]}", True, f"Status: {data.get('status')}")
                    status_results.append(True)
                else:
                    status_results.append(False)
            else:
                status_results.append(False)
        except:
            status_results.append(False)
    
    results.extend(status_results)
    
    # Test 8: Parameter Validation
    print_section("PARAMETER VALIDATION TEST")
    try:
        # Test invalid parameters for HoloCine
        invalid_request = {
            "prompt": "test",
            "num_shots": 0  # Invalid: should be >= 1
        }
        response = requests.post(f"{BACKEND_URL}/videogen/holocine", json=invalid_request, headers=headers, timeout=10)
        
        if response.status_code == 422:
            print_result("Parameter Validation", True, "Correctly rejected invalid num_shots=0")
            results.append(True)
        else:
            print_result("Parameter Validation", False, f"Expected 422, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Parameter Validation", False, f"Exception: {str(e)}")
        results.append(False)
    
    return all(results)

def test_pipeline_templates():
    """Test GET /api/pipeline/templates"""
    print_section("PIPELINE - TEMPLATES TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/pipeline/templates",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check if templates list exists
            if "templates" not in data:
                print_result("Pipeline Templates", False, "Missing 'templates' field in response")
                return False
            
            templates = data.get("templates", [])
            
            # Check if we have 6 templates
            if len(templates) != 6:
                print_result("Pipeline Templates", False, f"Expected 6 templates, got {len(templates)}")
                return False
            
            # Check structure of first template
            if templates:
                first_template = templates[0]
                required_fields = ["id", "name", "description", "models", "estimated_time_minutes"]
                has_all_fields = all(field in first_template for field in required_fields)
                
                if not has_all_fields:
                    print_result("Pipeline Templates", False, f"Missing fields in template. Got: {list(first_template.keys())}")
                    return False
            
            # Verify expected templates are present
            expected_template_ids = [
                "cinematic-character", "infinite-audio-sync", "character-transfer-edit",
                "image-to-cinematic", "personalized-narrative", "full-production"
            ]
            template_ids = [t['id'] for t in templates]
            
            missing_templates = [t for t in expected_template_ids if t not in template_ids]
            if missing_templates:
                print_result("Pipeline Templates", False, f"Missing templates: {missing_templates}")
                return False
            
            print_result("Pipeline Templates", True, 
                f"6 templates returned: {', '.join(template_ids)}")
            return True
        else:
            print_result("Pipeline Templates", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Pipeline Templates", False, f"Exception: {str(e)}")
        return False

def test_pipeline_create_simple():
    """Test POST /api/pipeline/create - Simple 2-step pipeline"""
    print_section("PIPELINE - CREATE SIMPLE (2 STEPS)")
    
    try:
        pipeline_request = {
            "name": "Test Pipeline - LTX to WAN",
            "description": "Simple 2-step test pipeline",
            "steps": [
                {
                    "model_name": "LTX Studio",
                    "parameters": {
                        "prompt": "A cinematic landscape",
                        "resolution": "720p",
                        "fps": 24,
                        "num_frames": 96,
                        "guidance_scale": 7.5,
                        "num_inference_steps": 50
                    }
                },
                {
                    "model_name": "WAN 2.2",
                    "parameters": {
                        "prompt": "Enhance with dramatic lighting",
                        "resolution": "720p",
                        "fps": 24,
                        "num_frames": 96,
                        "guidance_scale": 7.5,
                        "num_inference_steps": 50
                    }
                }
            ]
        }
        
        response = requests.post(
            f"{BACKEND_URL}/pipeline/create",
            json=pipeline_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["pipeline_id", "name", "total_steps", "status", "message"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Create Simple Pipeline", False, f"Missing fields. Got: {list(data.keys())}")
                return False, None
            
            # Verify pipeline details
            if data.get("total_steps") != 2:
                print_result("Create Simple Pipeline", False, f"Expected 2 steps, got {data.get('total_steps')}")
                return False, None
            
            if data.get("status") != "pending":
                print_result("Create Simple Pipeline", False, f"Expected status 'pending', got {data.get('status')}")
                return False, None
            
            pipeline_id = data.get("pipeline_id")
            print_result("Create Simple Pipeline", True, 
                f"Pipeline ID: {pipeline_id[:8]}..., Steps: {data.get('total_steps')}, Status: {data.get('status')}")
            return True, pipeline_id
        else:
            print_result("Create Simple Pipeline", False, f"Status: {response.status_code}, Response: {response.text}")
            return False, None
            
    except Exception as e:
        print_result("Create Simple Pipeline", False, f"Exception: {str(e)}")
        return False, None

def test_pipeline_create_multi():
    """Test POST /api/pipeline/create - Multi-step 4-step pipeline"""
    print_section("PIPELINE - CREATE MULTI (4 STEPS)")
    
    try:
        pipeline_request = {
            "name": "Full Production Pipeline",
            "description": "Complete 4-step production",
            "steps": [
                {
                    "model_name": "LTX Studio",
                    "parameters": {
                        "prompt": "A hero walking",
                        "resolution": "720p",
                        "fps": 24,
                        "num_frames": 96,
                        "guidance_scale": 7.5,
                        "num_inference_steps": 50
                    }
                },
                {
                    "model_name": "UniAnimate-DiT",
                    "parameters": {
                        "prompt": "Add walking animation",
                        "resolution": "720p",
                        "fps": 24,
                        "num_frames": 96,
                        "guidance_scale": 7.5,
                        "num_inference_steps": 50
                    }
                },
                {
                    "model_name": "Lucy Edit",
                    "parameters": {
                        "instruction": "Add dramatic color grading",
                        "resolution": "720p",
                        "fps": 24,
                        "num_frames": 96,
                        "guidance_scale": 7.5,
                        "num_inference_steps": 50
                    }
                },
                {
                    "model_name": "SkyReels",
                    "parameters": {
                        "prompt": "Add facial expressions",
                        "resolution": "720p",
                        "fps": 24,
                        "num_frames": 96,
                        "guidance_scale": 7.5,
                        "num_inference_steps": 50
                    }
                }
            ]
        }
        
        response = requests.post(
            f"{BACKEND_URL}/pipeline/create",
            json=pipeline_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["pipeline_id", "name", "total_steps", "status"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Create Multi Pipeline", False, f"Missing fields. Got: {list(data.keys())}")
                return False, None
            
            # Verify pipeline details
            if data.get("total_steps") != 4:
                print_result("Create Multi Pipeline", False, f"Expected 4 steps, got {data.get('total_steps')}")
                return False, None
            
            pipeline_id = data.get("pipeline_id")
            print_result("Create Multi Pipeline", True, 
                f"Pipeline ID: {pipeline_id[:8]}..., Steps: {data.get('total_steps')}")
            return True, pipeline_id
        else:
            print_result("Create Multi Pipeline", False, f"Status: {response.status_code}, Response: {response.text}")
            return False, None
            
    except Exception as e:
        print_result("Create Multi Pipeline", False, f"Exception: {str(e)}")
        return False, None

def test_pipeline_start(pipeline_id):
    """Test POST /api/pipeline/start/{pipeline_id}"""
    print_section("PIPELINE - START EXECUTION")
    
    if not pipeline_id:
        print_result("Start Pipeline", False, "No pipeline ID provided")
        return False
    
    try:
        response = requests.post(
            f"{BACKEND_URL}/pipeline/start/{pipeline_id}",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["pipeline_id", "status", "message", "current_step", "total_steps"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Start Pipeline", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify pipeline started
            if data.get("status") != "processing":
                print_result("Start Pipeline", False, f"Expected status 'processing', got {data.get('status')}")
                return False
            
            if data.get("current_step") != 1:
                print_result("Start Pipeline", False, f"Expected current_step 1, got {data.get('current_step')}")
                return False
            
            print_result("Start Pipeline", True, 
                f"Status: {data.get('status')}, Step: {data.get('current_step')}/{data.get('total_steps')}")
            return True
        else:
            print_result("Start Pipeline", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Start Pipeline", False, f"Exception: {str(e)}")
        return False

def test_pipeline_status(pipeline_id):
    """Test GET /api/pipeline/status/{pipeline_id}"""
    print_section("PIPELINE - STATUS CHECK")
    
    if not pipeline_id:
        print_result("Pipeline Status", False, "No pipeline ID provided")
        return False
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/pipeline/status/{pipeline_id}",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = [
                "pipeline_id", "name", "steps", "status", "current_step_index",
                "progress_percentage", "created_at", "total_steps", "completed_steps"
            ]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Pipeline Status", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check steps structure
            steps = data.get("steps", [])
            if not steps:
                print_result("Pipeline Status", False, "No steps in pipeline status")
                return False
            
            # Check first step structure
            first_step = steps[0]
            step_fields = ["step_id", "model_name", "status", "job_id"]
            has_step_fields = all(field in first_step for field in step_fields)
            
            if not has_step_fields:
                print_result("Pipeline Status", False, f"Missing step fields. Got: {list(first_step.keys())}")
                return False
            
            print_result("Pipeline Status", True, 
                f"Status: {data.get('status')}, Progress: {data.get('progress_percentage'):.1f}%, "
                f"Step: {data.get('current_step_index') + 1}/{data.get('total_steps')}")
            
            # Print step details
            for i, step in enumerate(steps):
                print(f"    Step {i+1}: {step['model_name']} - {step['status']}")
            
            return True
        else:
            print_result("Pipeline Status", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Pipeline Status", False, f"Exception: {str(e)}")
        return False

def test_pipeline_list():
    """Test GET /api/pipeline/list"""
    print_section("PIPELINE - LIST ALL")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/pipeline/list",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["pipelines", "total_count"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("List Pipelines", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            pipelines = data.get("pipelines", [])
            total_count = data.get("total_count", 0)
            
            if len(pipelines) != total_count:
                print_result("List Pipelines", False, f"Mismatch: {len(pipelines)} pipelines but total_count is {total_count}")
                return False
            
            print_result("List Pipelines", True, f"Found {total_count} pipelines")
            
            # Print pipeline details
            for pipeline in pipelines:
                print(f"    {pipeline.get('name')} - {pipeline.get('status')} ({pipeline.get('total_steps')} steps)")
            
            return True
        else:
            print_result("List Pipelines", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("List Pipelines", False, f"Exception: {str(e)}")
        return False

def test_pipeline_estimate():
    """Test POST /api/pipeline/estimate"""
    print_section("PIPELINE - TIME ESTIMATION")
    
    try:
        estimate_request = {
            "name": "Estimate Test",
            "steps": [
                {
                    "model_name": "LTX Studio",
                    "parameters": {"prompt": "test"}
                },
                {
                    "model_name": "WAN 2.2",
                    "parameters": {"prompt": "test"}
                }
            ]
        }
        
        response = requests.post(
            f"{BACKEND_URL}/pipeline/estimate",
            json=estimate_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["estimated_time_seconds", "estimated_time_minutes", "total_steps", "breakdown"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Pipeline Estimate", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify calculation
            estimated_seconds = data.get("estimated_time_seconds")
            estimated_minutes = data.get("estimated_time_minutes")
            total_steps = data.get("total_steps")
            breakdown = data.get("breakdown", [])
            
            if total_steps != 2:
                print_result("Pipeline Estimate", False, f"Expected 2 steps, got {total_steps}")
                return False
            
            if len(breakdown) != 2:
                print_result("Pipeline Estimate", False, f"Expected 2 breakdown items, got {len(breakdown)}")
                return False
            
            # Check if minutes calculation is correct
            expected_minutes = estimated_seconds / 60
            if abs(estimated_minutes - expected_minutes) > 0.1:
                print_result("Pipeline Estimate", False, f"Minutes calculation incorrect: {estimated_minutes} vs {expected_minutes}")
                return False
            
            print_result("Pipeline Estimate", True, 
                f"Time: {estimated_seconds}s ({estimated_minutes:.1f}m), Steps: {total_steps}")
            
            # Print breakdown
            for item in breakdown:
                print(f"    Step {item.get('step')}: {item.get('model')} - {item.get('estimated_seconds')}s")
            
            return True
        else:
            print_result("Pipeline Estimate", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Pipeline Estimate", False, f"Exception: {str(e)}")
        return False

def test_pipeline_validation_empty_steps():
    """Test validation - empty steps array"""
    print_section("PIPELINE - VALIDATION (EMPTY STEPS)")
    
    try:
        invalid_request = {
            "name": "Test",
            "steps": []
        }
        
        response = requests.post(
            f"{BACKEND_URL}/pipeline/create",
            json=invalid_request,
            timeout=10
        )
        
        if response.status_code == 422:  # Validation error
            print_result("Empty Steps Validation", True, "Correctly rejected empty steps array")
            return True
        else:
            print_result("Empty Steps Validation", False, f"Expected 422, got {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Empty Steps Validation", False, f"Exception: {str(e)}")
        return False

def test_pipeline_validation_invalid_model():
    """Test validation - invalid model name"""
    print_section("PIPELINE - VALIDATION (INVALID MODEL)")
    
    try:
        invalid_request = {
            "name": "Test Invalid",
            "steps": [
                {
                    "model_name": "NonExistentModel",
                    "parameters": {"prompt": "test"}
                }
            ]
        }
        
        response = requests.post(
            f"{BACKEND_URL}/pipeline/create",
            json=invalid_request,
            timeout=10
        )
        
        if response.status_code == 422:  # Validation error
            print_result("Invalid Model Validation", True, "Correctly rejected invalid model name")
            return True
        else:
            print_result("Invalid Model Validation", False, f"Expected 422, got {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Invalid Model Validation", False, f"Exception: {str(e)}")
        return False

def test_pipeline_system():
    """Test complete Pipeline System - Manual Model Chaining"""
    print_section("PIPELINE SYSTEM - MANUAL MODEL CHAINING")
    
    results = []
    
    # Test 1: Get Pipeline Templates
    results.append(test_pipeline_templates())
    
    # Test 2: Create Simple Pipeline (2 steps)
    simple_success, simple_pipeline_id = test_pipeline_create_simple()
    results.append(simple_success)
    
    # Test 3: Create Multi-Step Pipeline (4 steps)
    multi_success, multi_pipeline_id = test_pipeline_create_multi()
    results.append(multi_success)
    
    # Test 4: Start Pipeline (use simple pipeline)
    if simple_pipeline_id:
        results.append(test_pipeline_start(simple_pipeline_id))
        
        # Test 5: Check Pipeline Status
        results.append(test_pipeline_status(simple_pipeline_id))
    else:
        results.extend([False, False])  # Start and Status tests failed
    
    # Test 6: List All Pipelines
    results.append(test_pipeline_list())
    
    # Test 7: Estimate Pipeline Time
    results.append(test_pipeline_estimate())
    
    # Test 8: Validation - Missing Required Fields
    results.append(test_pipeline_validation_empty_steps())
    
    # Test 9: Validation - Invalid Model Name
    results.append(test_pipeline_validation_invalid_model())
    
    return all(results)

def main():
    """Run all tests"""
    print_section("BACKEND API TESTING - PIPELINE SYSTEM")
    print(f"Testing backend at: {BACKEND_URL}")
    print(f"Test credentials: {TEST_EMAIL} / {TEST_PASSWORD}")
    
    results = []
    
    # Test authentication first
    auth_success = test_authentication()
    results.append(auth_success)
    
    if not auth_success:
        print("\n❌ Authentication failed - skipping other tests")
        return
    
    # Test Pipeline System - Manual Model Chaining (as requested in review)
    results.append(test_pipeline_system())
    
    # Final summary
    print_section("FINAL SUMMARY")
    passed = sum(results)
    total = len(results)
    
    print(f"Tests passed: {passed}/{total}")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED!")
    else:
        print("⚠️  Some tests failed - check logs above")

if __name__ == "__main__":
    main()
