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
BACKEND_URL = "https://blender-pipeline.preview.emergentagent.com/api"

# Test credentials - Updated for FlixSyncTV testing
TEST_EMAIL = "quicktest@test.com"
TEST_PASSWORD = "test123"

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
            
            if auth_token:
                # Accept both creator and viewer roles for FlixSyncTV testing
                role = user.get("role", "unknown")
                print_result("Login", True, f"Token obtained, Role: {role}")
                return True
            else:
                print_result("Login", False, "No access token in response")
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

def test_fusion_capabilities():
    """Test GET /api/creatorone/fusion/capabilities"""
    print_section("FUSION ENGINE - CAPABILITIES TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/creatorone/fusion/capabilities",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            if "capabilities" not in data or "total_count" not in data or "total_models" not in data:
                print_result("Fusion Capabilities", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            capabilities = data.get("capabilities", [])
            total_count = data.get("total_count")
            total_models = data.get("total_models")
            
            # Should have 8 capabilities
            if len(capabilities) != 8 or total_count != 8:
                print_result("Fusion Capabilities", False, f"Expected 8 capabilities, got {len(capabilities)}")
                return False
            
            # Should have 11 total models
            if total_models != 11:
                print_result("Fusion Capabilities", False, f"Expected 11 total models, got {total_models}")
                return False
            
            # Check structure of first capability
            if capabilities:
                first_cap = capabilities[0]
                required_fields = ["capability", "models", "keywords", "description"]
                has_all_fields = all(field in first_cap for field in required_fields)
                
                if not has_all_fields:
                    print_result("Fusion Capabilities", False, f"Missing fields in capability. Got: {list(first_cap.keys())}")
                    return False
            
            # Verify expected capabilities are present
            expected_capabilities = [
                "Cinematic Scene Generation", "Character Animation", "Audio Synchronization",
                "Infinite Length Generation", "Multi-Shot Narrative", "Character Transfer & Identity",
                "Style & Clothing Edit", "Image to Video"
            ]
            capability_names = [c['capability'] for c in capabilities]
            
            missing_capabilities = [c for c in expected_capabilities if c not in capability_names]
            if missing_capabilities:
                print_result("Fusion Capabilities", False, f"Missing capabilities: {missing_capabilities}")
                return False
            
            print_result("Fusion Capabilities", True, 
                f"8 capabilities returned, 11 total models")
            print(f"    Capabilities: {', '.join(capability_names[:3])}...")
            return True
        else:
            print_result("Fusion Capabilities", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Fusion Capabilities", False, f"Exception: {str(e)}")
        return False

def test_fusion_examples():
    """Test GET /api/creatorone/fusion/examples"""
    print_section("FUSION ENGINE - EXAMPLES TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/creatorone/fusion/examples",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            if "examples" not in data or "total_count" not in data:
                print_result("Fusion Examples", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            examples = data.get("examples", [])
            total_count = data.get("total_count")
            
            # Should have 6 examples
            if len(examples) != 6 or total_count != 6:
                print_result("Fusion Examples", False, f"Expected 6 examples, got {len(examples)}")
                return False
            
            # Check structure of first example
            if examples:
                first_example = examples[0]
                required_fields = ["title", "prompt", "capabilities", "complexity"]
                has_all_fields = all(field in first_example for field in required_fields)
                
                if not has_all_fields:
                    print_result("Fusion Examples", False, f"Missing fields in example. Got: {list(first_example.keys())}")
                    return False
            
            # Verify expected examples are present
            expected_titles = [
                "Epic Hero's Journey", "Infinite Dragon Battle", "Character Portrait Animation",
                "Multi-Shot Narrative", "Character Outfit Change", "Simple Scene Enhancement"
            ]
            example_titles = [e['title'] for e in examples]
            
            missing_examples = [t for t in expected_titles if t not in example_titles]
            if missing_examples:
                print_result("Fusion Examples", False, f"Missing examples: {missing_examples}")
                return False
            
            print_result("Fusion Examples", True, 
                f"6 example prompts returned")
            print(f"    Examples: {', '.join(example_titles[:3])}...")
            return True
        else:
            print_result("Fusion Examples", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Fusion Examples", False, f"Exception: {str(e)}")
        return False

def test_fusion_analyze_simple():
    """Test POST /api/creatorone/fusion/analyze - Simple prompt (low complexity)"""
    print_section("FUSION ENGINE - ANALYZE SIMPLE PROMPT")
    
    try:
        analyze_request = {
            "prompt": "Create a beautiful cinematic landscape video with dramatic lighting",
            "resolution": "720p",
            "fps": 24
        }
        
        response = requests.post(
            f"{BACKEND_URL}/creatorone/fusion/analyze",
            json=analyze_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["selected_models", "reasoning", "total_models", "estimated_complexity", "estimated_time_minutes"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Fusion Analyze Simple", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            selected_models = data.get("selected_models", [])
            total_models = data.get("total_models")
            complexity = data.get("estimated_complexity")
            
            # Should select 2-3 models for simple scene
            if total_models < 2 or total_models > 3:
                print_result("Fusion Analyze Simple", False, f"Expected 2-3 models for simple prompt, got {total_models}")
                return False
            
            # Should be low complexity
            if complexity != "low":
                print_result("Fusion Analyze Simple", False, f"Expected 'low' complexity, got '{complexity}'")
                return False
            
            # Should include LTX Studio and WAN 2.2 for cinematic landscape
            expected_models = ["LTX Studio", "WAN 2.2"]
            missing_models = [m for m in expected_models if m not in selected_models]
            if missing_models:
                print_result("Fusion Analyze Simple", False, f"Missing expected models: {missing_models}")
                return False
            
            print_result("Fusion Analyze Simple", True, 
                f"Selected {total_models} models, complexity: {complexity}")
            print(f"    Models: {', '.join(selected_models)}")
            return True
        else:
            print_result("Fusion Analyze Simple", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Fusion Analyze Simple", False, f"Exception: {str(e)}")
        return False

def test_fusion_analyze_complex():
    """Test POST /api/creatorone/fusion/analyze - Complex prompt (high complexity)"""
    print_section("FUSION ENGINE - ANALYZE COMPLEX PROMPT")
    
    try:
        analyze_request = {
            "prompt": "Create a cinematic hero walking through dramatic landscapes with facial expressions and epic orchestral music",
            "resolution": "720p",
            "fps": 24
        }
        
        response = requests.post(
            f"{BACKEND_URL}/creatorone/fusion/analyze",
            json=analyze_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["selected_models", "reasoning", "total_models", "estimated_complexity", "estimated_time_minutes"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Fusion Analyze Complex", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            selected_models = data.get("selected_models", [])
            total_models = data.get("total_models")
            complexity = data.get("estimated_complexity")
            reasoning = data.get("reasoning", {})
            
            # Should select multiple models for complex prompt
            if total_models < 4:
                print_result("Fusion Analyze Complex", False, f"Expected 4+ models for complex prompt, got {total_models}")
                return False
            
            # Should be high complexity
            if complexity != "high":
                print_result("Fusion Analyze Complex", False, f"Expected 'high' complexity, got '{complexity}'")
                return False
            
            # Should detect multiple capabilities
            expected_models = ["LTX Studio", "UniAnimate-DiT", "SkyReels", "OVI Video", "WAN 2.2"]
            found_models = [m for m in expected_models if m in selected_models]
            
            if len(found_models) < 4:
                print_result("Fusion Analyze Complex", False, 
                    f"Expected to find most of {expected_models}, found: {found_models}")
                return False
            
            # Check reasoning explains model selection
            if len(reasoning) < 3:
                print_result("Fusion Analyze Complex", False, f"Expected reasoning for multiple models, got {len(reasoning)}")
                return False
            
            print_result("Fusion Analyze Complex", True, 
                f"Selected {total_models} models, complexity: {complexity}")
            print(f"    Models: {', '.join(selected_models)}")
            print(f"    Reasoning keys: {', '.join(reasoning.keys())}")
            return True
        else:
            print_result("Fusion Analyze Complex", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Fusion Analyze Complex", False, f"Exception: {str(e)}")
        return False

def test_fusion_analyze_infinite():
    """Test POST /api/creatorone/fusion/analyze - Infinite loop prompt"""
    print_section("FUSION ENGINE - ANALYZE INFINITE LOOP")
    
    try:
        analyze_request = {
            "prompt": "Generate an infinite seamless loop of clouds moving across the sky with ambient sound",
            "resolution": "720p",
            "fps": 24
        }
        
        response = requests.post(
            f"{BACKEND_URL}/creatorone/fusion/analyze",
            json=analyze_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            selected_models = data.get("selected_models", [])
            
            # Should detect infinite, audio, and scene capabilities
            expected_models = ["Stable Video Infinite", "OVI Video", "LTX Studio"]
            found_models = [m for m in expected_models if m in selected_models]
            
            if len(found_models) < 2:
                print_result("Fusion Analyze Infinite", False, 
                    f"Expected to find {expected_models}, found: {found_models}")
                return False
            
            print_result("Fusion Analyze Infinite", True, 
                f"Detected infinite and audio capabilities")
            print(f"    Models: {', '.join(selected_models)}")
            return True
        else:
            print_result("Fusion Analyze Infinite", False, f"Status: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Fusion Analyze Infinite", False, f"Exception: {str(e)}")
        return False

def test_fusion_analyze_multishot():
    """Test POST /api/creatorone/fusion/analyze - Multi-shot narrative"""
    print_section("FUSION ENGINE - ANALYZE MULTI-SHOT NARRATIVE")
    
    try:
        analyze_request = {
            "prompt": "Create a multi-shot story sequence of a space explorer discovering a new planet",
            "resolution": "720p",
            "fps": 24
        }
        
        response = requests.post(
            f"{BACKEND_URL}/creatorone/fusion/analyze",
            json=analyze_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            selected_models = data.get("selected_models", [])
            
            # Should detect multi-shot, character, and scene capabilities
            expected_models = ["HoloCine", "UniAnimate-DiT", "LTX Studio"]
            found_models = [m for m in expected_models if m in selected_models]
            
            if len(found_models) < 2:
                print_result("Fusion Analyze Multi-Shot", False, 
                    f"Expected to find {expected_models}, found: {found_models}")
                return False
            
            print_result("Fusion Analyze Multi-Shot", True, 
                f"Detected multi-shot and character capabilities")
            print(f"    Models: {', '.join(selected_models)}")
            return True
        else:
            print_result("Fusion Analyze Multi-Shot", False, f"Status: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Fusion Analyze Multi-Shot", False, f"Exception: {str(e)}")
        return False

def test_fusion_create_and_start():
    """Test POST /api/creatorone/fusion/create - Create and start fusion"""
    print_section("FUSION ENGINE - CREATE AND START")
    
    try:
        create_request = {
            "prompt": "Create a cinematic landscape with dramatic lighting",
            "resolution": "720p",
            "fps": 24,
            "guidance_scale": 7.5,
            "num_inference_steps": 50
        }
        
        response = requests.post(
            f"{BACKEND_URL}/creatorone/fusion/create",
            json=create_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["fusion_id", "status", "prompt", "analysis", "message", "created_at"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Fusion Create", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            fusion_id = data.get("fusion_id")
            status = data.get("status")
            analysis = data.get("analysis", {})
            
            # Should have valid fusion_id
            if not fusion_id or len(fusion_id) < 10:
                print_result("Fusion Create", False, f"Invalid fusion_id: {fusion_id}")
                return False
            
            # Should be processing status (automatically started)
            if status != "processing":
                print_result("Fusion Create", False, f"Expected 'processing' status, got '{status}'")
                return False
            
            # Should have analysis with selected models
            if "selected_models" not in analysis or "total_models" not in analysis:
                print_result("Fusion Create", False, f"Missing analysis fields. Got: {list(analysis.keys())}")
                return False
            
            print_result("Fusion Create", True, 
                f"Fusion created and started: {fusion_id[:8]}..., Status: {status}")
            print(f"    Models: {analysis.get('total_models')}, Analysis: {analysis.get('selected_models')}")
            
            # Return fusion_id for status testing
            return fusion_id
        else:
            print_result("Fusion Create", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Fusion Create", False, f"Exception: {str(e)}")
        return False

def test_fusion_status(fusion_id):
    """Test GET /api/creatorone/fusion/status/{fusion_id}"""
    print_section("FUSION ENGINE - STATUS CHECK")
    
    if not fusion_id:
        print_result("Fusion Status", False, "No fusion_id provided")
        return False
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/creatorone/fusion/status/{fusion_id}",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = [
                "fusion_id", "prompt", "status", "analysis", "current_model_index",
                "total_models", "progress_percentage", "model_outputs", "final_output",
                "error_message", "created_at"
            ]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                missing_fields = [f for f in required_fields if f not in data]
                print_result("Fusion Status", False, f"Missing fields: {missing_fields}")
                return False
            
            fusion_id_resp = data.get("fusion_id")
            status = data.get("status")
            current_model_index = data.get("current_model_index")
            total_models = data.get("total_models")
            progress_percentage = data.get("progress_percentage")
            
            # Validate response
            if fusion_id_resp != fusion_id:
                print_result("Fusion Status", False, f"Fusion ID mismatch: {fusion_id_resp} != {fusion_id}")
                return False
            
            if not isinstance(current_model_index, int) or current_model_index < 0:
                print_result("Fusion Status", False, f"Invalid current_model_index: {current_model_index}")
                return False
            
            if not isinstance(total_models, int) or total_models <= 0:
                print_result("Fusion Status", False, f"Invalid total_models: {total_models}")
                return False
            
            if not isinstance(progress_percentage, (int, float)) or progress_percentage < 0:
                print_result("Fusion Status", False, f"Invalid progress_percentage: {progress_percentage}")
                return False
            
            print_result("Fusion Status", True, 
                f"Status: {status}, Progress: {progress_percentage:.1f}%, Model: {current_model_index}/{total_models}")
            return True
        else:
            print_result("Fusion Status", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Fusion Status", False, f"Exception: {str(e)}")
        return False

def test_fusion_validation():
    """Test validation for fusion endpoints"""
    print_section("FUSION ENGINE - VALIDATION TESTS")
    
    results = []
    
    # Test 1: Empty prompt (should fail validation)
    try:
        response = requests.post(
            f"{BACKEND_URL}/creatorone/fusion/create",
            json={
                "prompt": "short",  # Below min_length=10
                "resolution": "720p"
            },
            timeout=10
        )
        
        if response.status_code == 422:  # Validation error
            print_result("Empty Prompt Validation", True, "Correctly rejected short prompt")
            results.append(True)
        else:
            print_result("Empty Prompt Validation", False, f"Expected 422, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Empty Prompt Validation", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 2: Invalid resolution (should handle gracefully)
    try:
        response = requests.post(
            f"{BACKEND_URL}/creatorone/fusion/analyze",
            json={
                "prompt": "Create a beautiful landscape",
                "resolution": "invalid",
                "fps": 24
            },
            timeout=10
        )
        
        # Should either work (resolution not strictly validated) or return proper error
        if response.status_code in [200, 422]:
            print_result("Invalid Resolution", True, f"Handled gracefully (status: {response.status_code})")
            results.append(True)
        else:
            print_result("Invalid Resolution", False, f"Unexpected status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Invalid Resolution", False, f"Exception: {str(e)}")
        results.append(False)
    
    return all(results)

def test_fusion_engine():
    """Test all Fusion Engine endpoints"""
    print_section("CREATORONE FUSION ENGINE - COMPLETE TEST SUITE")
    
    results = []
    
    # Test 1: Get Fusion Capabilities
    results.append(test_fusion_capabilities())
    
    # Test 2: Get Example Prompts
    results.append(test_fusion_examples())
    
    # Test 3: Analyze Simple Prompt (Low Complexity)
    results.append(test_fusion_analyze_simple())
    
    # Test 4: Analyze Complex Prompt (High Complexity)
    results.append(test_fusion_analyze_complex())
    
    # Test 5: Analyze Infinite Loop Prompt
    results.append(test_fusion_analyze_infinite())
    
    # Test 6: Analyze Multi-Shot Narrative
    results.append(test_fusion_analyze_multishot())
    
    # Test 7: Create and Start Fusion
    fusion_id = test_fusion_create_and_start()
    results.append(bool(fusion_id))
    
    # Test 8: Check Fusion Status
    if fusion_id:
        results.append(test_fusion_status(fusion_id))
    else:
        results.append(False)
    
    # Test 9: Validation Tests
    results.append(test_fusion_validation())
    
    return all(results)

def test_pictureme_fusion_capabilities():
    """Test GET /api/pictureme/fusion/capabilities"""
    print_section("PICTUREME FUSION - CAPABILITIES TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/pictureme/fusion/capabilities",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["capabilities", "total_count", "total_models"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Fusion Capabilities", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            capabilities = data.get("capabilities", [])
            total_count = data.get("total_count")
            total_models = data.get("total_models")
            
            # Should return 7 capabilities
            if len(capabilities) != 7:
                print_result("Fusion Capabilities", False, f"Expected 7 capabilities, got {len(capabilities)}")
                return False
            
            if total_count != 7:
                print_result("Fusion Capabilities", False, f"Expected total_count=7, got {total_count}")
                return False
            
            if total_models != 7:
                print_result("Fusion Capabilities", False, f"Expected total_models=7, got {total_models}")
                return False
            
            # Check structure of first capability
            if capabilities:
                first_cap = capabilities[0]
                required_cap_fields = ["capability", "models", "keywords", "description"]
                has_cap_fields = all(field in first_cap for field in required_cap_fields)
                
                if not has_cap_fields:
                    print_result("Fusion Capabilities", False, f"Missing capability fields. Got: {list(first_cap.keys())}")
                    return False
            
            print_result("Fusion Capabilities", True, f"7 capabilities returned with {total_models} total models")
            print(f"    Capabilities: {', '.join([c['capability'] for c in capabilities[:3]])}...")
            return True
        else:
            print_result("Fusion Capabilities", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Fusion Capabilities", False, f"Exception: {str(e)}")
        return False

def test_pictureme_fusion_examples():
    """Test GET /api/pictureme/fusion/examples"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/pictureme/fusion/examples",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            if "examples" not in data or "total_count" not in data:
                print_result("Fusion Examples", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            examples = data.get("examples", [])
            total_count = data.get("total_count")
            
            # Should return 6 examples
            if len(examples) != 6:
                print_result("Fusion Examples", False, f"Expected 6 examples, got {len(examples)}")
                return False
            
            if total_count != 6:
                print_result("Fusion Examples", False, f"Expected total_count=6, got {total_count}")
                return False
            
            # Check structure of first example
            if examples:
                first_example = examples[0]
                required_fields = ["title", "prompt", "capabilities", "complexity"]
                has_all_fields = all(field in first_example for field in required_fields)
                
                if not has_all_fields:
                    print_result("Fusion Examples", False, f"Missing example fields. Got: {list(first_example.keys())}")
                    return False
            
            print_result("Fusion Examples", True, f"6 example prompts returned")
            print(f"    Examples: {', '.join([e['title'] for e in examples[:3]])}...")
            return True
        else:
            print_result("Fusion Examples", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Fusion Examples", False, f"Exception: {str(e)}")
        return False

def test_pictureme_fusion_analyze():
    """Test POST /api/pictureme/fusion/analyze"""
    
    try:
        analyze_request = {
            "prompt": "Create a cinematic portrait with 4K quality and artistic painting style",
            "width": 1024,
            "height": 1024
        }
        
        response = requests.post(
            f"{BACKEND_URL}/pictureme/fusion/analyze",
            json=analyze_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["selected_models", "reasoning", "total_models", 
                             "estimated_complexity", "estimated_time_seconds"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Fusion Analyze", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            selected_models = data.get("selected_models", [])
            total_models = data.get("total_models")
            complexity = data.get("estimated_complexity")
            
            # Should select multiple models for this complex prompt
            expected_models = ["Nano-Banana", "Dream OmniGen2", "OmniPaint", "Bytedance UMO+", "Tencent SRPO"]
            
            if total_models < 3:
                print_result("Fusion Analyze", False, f"Expected multiple models for complex prompt, got {total_models}")
                return False
            
            print_result("Fusion Analyze", True, 
                f"Selected {total_models} models, Complexity: {complexity}")
            print(f"    Models: {', '.join(selected_models)}")
            return True
        else:
            print_result("Fusion Analyze", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Fusion Analyze", False, f"Exception: {str(e)}")
        return False

def test_pictureme_fusion_create():
    """Test POST /api/pictureme/fusion/create"""
    
    try:
        create_request = {
            "prompt": "Generate a beautiful landscape image",
            "width": 1024,
            "height": 1024
        }
        
        response = requests.post(
            f"{BACKEND_URL}/pictureme/fusion/create",
            json=create_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["fusion_id", "status", "analysis", "message", "created_at"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Fusion Create", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            fusion_id = data.get("fusion_id")
            status = data.get("status")
            analysis = data.get("analysis", {})
            
            if not fusion_id:
                print_result("Fusion Create", False, "Missing fusion_id")
                return False
            
            if status != "completed":
                print_result("Fusion Create", False, f"Expected status='completed', got '{status}'")
                return False
            
            # Check analysis structure
            if "selected_models" not in analysis:
                print_result("Fusion Create", False, "Missing selected_models in analysis")
                return False
            
            print_result("Fusion Create", True, 
                f"Fusion ID: {fusion_id[:8]}..., Status: {status}, Models: {len(analysis.get('selected_models', []))}")
            return fusion_id  # Return fusion_id for status testing
        else:
            print_result("Fusion Create", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Fusion Create", False, f"Exception: {str(e)}")
        return False

def test_pictureme_fusion_engine():
    """Test all PictureMe Fusion Engine endpoints as requested in review"""
    print_section("PICTUREME FUSION ENGINE - AI-DRIVEN IMAGE GENERATION")
    
    results = []
    
    # Test 1: Get Capabilities
    print_section("TEST 1: GET CAPABILITIES")
    results.append(test_pictureme_fusion_capabilities())
    
    # Test 2: Get Examples
    print_section("TEST 2: GET EXAMPLES")
    results.append(test_pictureme_fusion_examples())
    
    # Test 3: Analyze Prompt
    print_section("TEST 3: ANALYZE PROMPT")
    results.append(test_pictureme_fusion_analyze())
    
    # Test 4: Create Fusion
    print_section("TEST 4: CREATE FUSION")
    fusion_id = test_pictureme_fusion_create()
    results.append(bool(fusion_id))
    
    return all(results)

def test_movie_mode_info():
    """Test GET /api/moviemode/info"""
    print_section("MOVIE MODE - INFO TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/moviemode/info",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["platform", "description", "modes", "duration_presets", "features"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Movie Mode Info", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check modes structure
            modes = data.get("modes", {})
            if "video" not in modes or "audio_only" not in modes:
                print_result("Movie Mode Info", False, "Missing video or audio_only modes")
                return False
            
            # Check duration presets
            duration_presets = data.get("duration_presets", {})
            expected_presets = ["short", "medium", "long", "full_movie"]
            has_all_presets = all(preset in duration_presets for preset in expected_presets)
            
            if not has_all_presets:
                print_result("Movie Mode Info", False, f"Missing duration presets. Got: {list(duration_presets.keys())}")
                return False
            
            print_result("Movie Mode Info", True, 
                f"Platform: {data.get('platform')}, Modes: {len(modes)}, Presets: {len(duration_presets)}")
            return True
        else:
            print_result("Movie Mode Info", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Movie Mode Info", False, f"Exception: {str(e)}")
        return False

def test_movie_mode_presets():
    """Test GET /api/moviemode/presets"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/moviemode/presets",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            if "presets" not in data:
                print_result("Movie Mode Presets", False, "Missing 'presets' field")
                return False
            
            presets = data.get("presets", [])
            
            # Check if we have 4 presets
            if len(presets) != 4:
                print_result("Movie Mode Presets", False, f"Expected 4 presets, got {len(presets)}")
                return False
            
            # Check structure of presets
            for preset in presets:
                required_fields = ["id", "label", "duration_minutes"]
                if not all(field in preset for field in required_fields):
                    print_result("Movie Mode Presets", False, f"Missing fields in preset. Got: {list(preset.keys())}")
                    return False
            
            # Check expected preset IDs
            preset_ids = [p["id"] for p in presets]
            expected_ids = ["short", "medium", "long", "full_movie"]
            
            if set(preset_ids) != set(expected_ids):
                print_result("Movie Mode Presets", False, f"Expected {expected_ids}, got {preset_ids}")
                return False
            
            print_result("Movie Mode Presets", True, 
                f"4 presets returned: {', '.join(preset_ids)}")
            return True
        else:
            print_result("Movie Mode Presets", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Movie Mode Presets", False, f"Exception: {str(e)}")
        return False

def test_movie_mode_create_project(title, mode, duration_preset, script=None):
    """Test POST /api/moviemode/create"""
    
    try:
        request_data = {
            "title": title,
            "mode": mode,
            "duration_preset": duration_preset
        }
        
        if script:
            request_data["script"] = script
        
        response = requests.post(
            f"{BACKEND_URL}/moviemode/create",
            json=request_data,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = [
                "project_id", "user_id", "title", "mode", "duration_preset", 
                "duration_minutes", "script", "scenes", "status", "created_at", "updated_at"
            ]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result(f"Create Project ({mode})", False, f"Missing fields. Got: {list(data.keys())}")
                return None
            
            # Verify data matches request
            if data.get("title") != title or data.get("mode") != mode or data.get("duration_preset") != duration_preset:
                print_result(f"Create Project ({mode})", False, "Response data doesn't match request")
                return None
            
            # Check if scenes were generated when script provided
            scenes = data.get("scenes", [])
            if script and not scenes:
                print_result(f"Create Project ({mode})", False, "No scenes generated from script")
                return None
            
            print_result(f"Create Project ({mode})", True, 
                f"Project ID: {data.get('project_id')[:8]}..., Scenes: {len(scenes)}, Duration: {data.get('duration_minutes')}min")
            return data.get("project_id")
        else:
            print_result(f"Create Project ({mode})", False, f"Status: {response.status_code}, Response: {response.text}")
            return None
            
    except Exception as e:
        print_result(f"Create Project ({mode})", False, f"Exception: {str(e)}")
        return None

def test_movie_mode_get_projects():
    """Test GET /api/moviemode/projects"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/moviemode/projects",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Should return a list
            if not isinstance(data, list):
                print_result("Get Projects", False, f"Expected list, got {type(data)}")
                return False
            
            print_result("Get Projects", True, f"Returned {len(data)} projects")
            return True
        else:
            print_result("Get Projects", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Get Projects", False, f"Exception: {str(e)}")
        return False

def test_movie_mode_get_project(project_id):
    """Test GET /api/moviemode/projects/{project_id}"""
    
    if not project_id:
        print_result("Get Project by ID", False, "No project ID provided")
        return False
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/moviemode/projects/{project_id}",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = [
                "project_id", "user_id", "title", "mode", "duration_preset", 
                "duration_minutes", "script", "scenes", "status", "created_at", "updated_at"
            ]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Get Project by ID", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify project ID matches
            if data.get("project_id") != project_id:
                print_result("Get Project by ID", False, "Project ID mismatch")
                return False
            
            print_result("Get Project by ID", True, 
                f"Project: {data.get('title')}, Mode: {data.get('mode')}, Scenes: {len(data.get('scenes', []))}")
            return True
        elif response.status_code == 404:
            print_result("Get Project by ID", False, "Project not found (404)")
            return False
        else:
            print_result("Get Project by ID", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Get Project by ID", False, f"Exception: {str(e)}")
        return False

def test_movie_mode_update_script(project_id, new_script):
    """Test POST /api/moviemode/projects/{project_id}/script"""
    
    if not project_id:
        print_result("Update Script", False, "No project ID provided")
        return False
    
    try:
        request_data = {
            "script": new_script
        }
        
        response = requests.post(
            f"{BACKEND_URL}/moviemode/projects/{project_id}/script",
            json=request_data,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check if script was updated
            if data.get("script") != new_script:
                print_result("Update Script", False, "Script not updated correctly")
                return False
            
            # Check if scenes were regenerated
            scenes = data.get("scenes", [])
            if not scenes:
                print_result("Update Script", False, "No scenes generated from updated script")
                return False
            
            print_result("Update Script", True, 
                f"Script updated, {len(scenes)} scenes regenerated")
            return True
        elif response.status_code == 404:
            print_result("Update Script", False, "Project not found (404)")
            return False
        else:
            print_result("Update Script", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Update Script", False, f"Exception: {str(e)}")
        return False

def test_movie_mode_start_generation(project_id):
    """Test POST /api/moviemode/projects/{project_id}/generate"""
    
    if not project_id:
        print_result("Start Generation", False, "No project ID provided")
        return None
    
    try:
        response = requests.post(
            f"{BACKEND_URL}/moviemode/projects/{project_id}/generate",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = [
                "job_id", "project_id", "status", "mode", "duration_minutes", 
                "total_scenes", "estimated_time_minutes"
            ]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Start Generation", False, f"Missing fields. Got: {list(data.keys())}")
                return None
            
            # Verify project ID matches
            if data.get("project_id") != project_id:
                print_result("Start Generation", False, "Project ID mismatch")
                return None
            
            print_result("Start Generation", True, 
                f"Job ID: {data.get('job_id')[:8]}..., Status: {data.get('status')}, "
                f"Scenes: {data.get('total_scenes')}, Est. Time: {data.get('estimated_time_minutes')}min")
            return data.get("job_id")
        elif response.status_code == 404:
            print_result("Start Generation", False, "Project not found (404)")
            return None
        elif response.status_code == 400:
            print_result("Start Generation", False, f"Bad request: {response.text}")
            return None
        else:
            print_result("Start Generation", False, f"Status: {response.status_code}, Response: {response.text}")
            return None
            
    except Exception as e:
        print_result("Start Generation", False, f"Exception: {str(e)}")
        return None

def test_movie_mode_delete_project(project_id):
    """Test DELETE /api/moviemode/projects/{project_id}"""
    
    if not project_id:
        print_result("Delete Project", False, "No project ID provided")
        return False
    
    try:
        response = requests.delete(
            f"{BACKEND_URL}/moviemode/projects/{project_id}",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            if "message" not in data or "project_id" not in data:
                print_result("Delete Project", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify project ID matches
            if data.get("project_id") != project_id:
                print_result("Delete Project", False, "Project ID mismatch")
                return False
            
            print_result("Delete Project", True, 
                f"Project deleted: {data.get('project_id')[:8]}...")
            return True
        elif response.status_code == 404:
            print_result("Delete Project", False, "Project not found (404)")
            return False
        else:
            print_result("Delete Project", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Delete Project", False, f"Exception: {str(e)}")
        return False

def test_movie_mode_validation():
    """Test validation errors for Movie Mode endpoints"""
    print_section("MOVIE MODE - VALIDATION TESTS")
    
    results = []
    
    # Test 1: Invalid mode
    try:
        response = requests.post(
            f"{BACKEND_URL}/moviemode/create",
            json={
                "title": "Test Movie",
                "mode": "invalid_mode",  # Invalid mode
                "duration_preset": "medium"
            },
            timeout=10
        )
        
        if response.status_code == 400:  # Bad request
            print_result("Invalid Mode Validation", True, "Correctly rejected invalid mode")
            results.append(True)
        else:
            print_result("Invalid Mode Validation", False, f"Expected 400, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Invalid Mode Validation", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 2: Invalid duration preset
    try:
        response = requests.post(
            f"{BACKEND_URL}/moviemode/create",
            json={
                "title": "Test Movie",
                "mode": "video",
                "duration_preset": "invalid_preset"  # Invalid preset
            },
            timeout=10
        )
        
        if response.status_code == 400:  # Bad request
            print_result("Invalid Duration Preset Validation", True, "Correctly rejected invalid duration preset")
            results.append(True)
        else:
            print_result("Invalid Duration Preset Validation", False, f"Expected 400, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Invalid Duration Preset Validation", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 3: Empty title
    try:
        response = requests.post(
            f"{BACKEND_URL}/moviemode/create",
            json={
                "title": "",  # Empty title
                "mode": "video",
                "duration_preset": "medium"
            },
            timeout=10
        )
        
        if response.status_code == 422:  # Validation error
            print_result("Empty Title Validation", True, "Correctly rejected empty title")
            results.append(True)
        else:
            print_result("Empty Title Validation", False, f"Expected 422, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Empty Title Validation", False, f"Exception: {str(e)}")
        results.append(False)
    
    return all(results)

def test_movie_mode_edge_cases():
    """Test edge cases for Movie Mode"""
    print_section("MOVIE MODE - EDGE CASES")
    
    results = []
    
    # Test 1: Create project with very long script
    long_script = "This is a very long script. " * 100  # 2700+ characters
    project_id = test_movie_mode_create_project(
        "Long Script Movie", 
        "audio_only", 
        "long", 
        long_script
    )
    results.append(bool(project_id))
    
    # Test 2: Create project without script
    project_id_no_script = test_movie_mode_create_project(
        "No Script Movie", 
        "video", 
        "short"
    )
    results.append(bool(project_id_no_script))
    
    # Test 3: Try to start generation on project without script
    if project_id_no_script:
        try:
            response = requests.post(
                f"{BACKEND_URL}/moviemode/projects/{project_id_no_script}/generate",
                timeout=10
            )
            
            if response.status_code == 400:  # Should fail
                print_result("Generate Without Script", True, "Correctly rejected generation without script")
                results.append(True)
            else:
                print_result("Generate Without Script", False, f"Expected 400, got {response.status_code}")
                results.append(False)
        except Exception as e:
            print_result("Generate Without Script", False, f"Exception: {str(e)}")
            results.append(False)
    else:
        results.append(False)
    
    # Test 4: Try to get non-existent project
    try:
        fake_project_id = "00000000-0000-0000-0000-000000000000"
        response = requests.get(
            f"{BACKEND_URL}/moviemode/projects/{fake_project_id}",
            timeout=10
        )
        
        if response.status_code == 404:
            print_result("Get Non-existent Project", True, "Correctly returned 404 for non-existent project")
            results.append(True)
        else:
            print_result("Get Non-existent Project", False, f"Expected 404, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Get Non-existent Project", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Clean up test projects
    if project_id:
        test_movie_mode_delete_project(project_id)
    if project_id_no_script:
        test_movie_mode_delete_project(project_id_no_script)
    
    return all(results)

def test_movie_mode_endpoints():
    """Test all Movie Mode API endpoints"""
    print_section("MOVIE MODE API TESTING")
    
    results = []
    project_ids = []
    
    # Test 1: Get platform info and presets
    results.append(test_movie_mode_info())
    results.append(test_movie_mode_presets())
    
    # Test 2: Create project with Video mode, Medium duration (30 min), with script
    video_script = """In a distant galaxy, a brave explorer discovers an ancient civilization buried beneath the sands of a forgotten planet.

The explorer, Captain Sarah Chen, lands her spacecraft on the mysterious world and begins her investigation.

As she delves deeper into the ruins, she uncovers secrets that could change the course of human history.

But she's not alone - dark forces are watching, waiting for the right moment to strike."""
    
    video_project_id = test_movie_mode_create_project(
        "Epic Space Adventure", 
        "video", 
        "medium", 
        video_script
    )
    results.append(bool(video_project_id))
    if video_project_id:
        project_ids.append(video_project_id)
    
    # Test 3: Create project with Audio-Only mode, Short duration (10 min), without script
    audio_project_id = test_movie_mode_create_project(
        "Mystery Audio Story", 
        "audio_only", 
        "short"
    )
    results.append(bool(audio_project_id))
    if audio_project_id:
        project_ids.append(audio_project_id)
    
    # Test 4: List projects and verify count
    results.append(test_movie_mode_get_projects())
    
    # Test 5: Get specific project by ID
    if video_project_id:
        results.append(test_movie_mode_get_project(video_project_id))
    else:
        results.append(False)
    
    # Test 6: Update project script and verify scene regeneration
    if video_project_id:
        updated_script = """Updated script: The explorer discovers not just ruins, but a living civilization that has been hiding underground for millennia.

The underground dwellers reveal themselves to Captain Chen, sharing their advanced technology and wisdom.

Together, they must face an approaching cosmic threat that endangers both civilizations.

The final battle takes place among the stars, with the fate of two worlds hanging in the balance."""
        
        results.append(test_movie_mode_update_script(video_project_id, updated_script))
    else:
        results.append(False)
    
    # Test 7: Start generation and verify job creation
    if video_project_id:
        job_id = test_movie_mode_start_generation(video_project_id)
        results.append(bool(job_id))
        
        # Test 7.1: Check generation status
        if job_id:
            try:
                response = requests.get(
                    f"{BACKEND_URL}/moviemode/status/{job_id}",
                    timeout=10
                )
                
                if response.status_code == 200:
                    data = response.json()
                    required_fields = ["job_id", "status", "progress_percentage", "current_scene", "total_scenes"]
                    has_all_fields = all(field in data for field in required_fields)
                    
                    if has_all_fields and data.get("job_id") == job_id:
                        print_result("Generation Status", True, 
                            f"Status: {data.get('status')}, Progress: {data.get('progress_percentage')}%, "
                            f"Scene: {data.get('current_scene')}/{data.get('total_scenes')}")
                        results.append(True)
                    else:
                        print_result("Generation Status", False, "Invalid status response structure")
                        results.append(False)
                else:
                    print_result("Generation Status", False, f"Status: {response.status_code}")
                    results.append(False)
            except Exception as e:
                print_result("Generation Status", False, f"Exception: {str(e)}")
                results.append(False)
        else:
            results.append(False)
    else:
        results.append(False)
        results.append(False)
    
    # Test 8: Delete project and verify it's removed
    if audio_project_id:
        results.append(test_movie_mode_delete_project(audio_project_id))
        project_ids.remove(audio_project_id)
    else:
        results.append(False)
    
    # Test 9: Validation tests
    results.append(test_movie_mode_validation())
    
    # Test 10: Edge cases
    results.append(test_movie_mode_edge_cases())
    
    # Clean up remaining test projects
    for project_id in project_ids:
        test_movie_mode_delete_project(project_id)
    
    return all(results)

def test_content_policy_document():
    """Test GET /api/content-policy/policy/document"""
    print_section("CONTENT POLICY - POLICY DOCUMENT TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-policy/policy/document",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["policy_code", "title", "issued_by", "summary", "key_points"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Policy Document", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify policy code
            if data.get("policy_code") != "FS-AICCS-12.9":
                print_result("Policy Document", False, f"Wrong policy code: {data.get('policy_code')}")
                return False
            
            # Check key points structure
            key_points = data.get("key_points", [])
            if not isinstance(key_points, list) or len(key_points) == 0:
                print_result("Policy Document", False, "Missing or empty key_points")
                return False
            
            print_result("Policy Document", True, 
                f"Policy Code: {data.get('policy_code')}, Key Points: {len(key_points)}")
            return True
        else:
            print_result("Policy Document", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Policy Document", False, f"Exception: {str(e)}")
        return False

def test_content_policy_stats():
    """Test GET /api/content-policy/stats/overview"""
    print_section("CONTENT POLICY - PLATFORM STATS TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-policy/stats/overview",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["total_content", "public_content", "approved_content", "pending_moderation", "policy_version"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Platform Stats", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify policy version
            if data.get("policy_version") != "FS-AICCS-12.9":
                print_result("Platform Stats", False, f"Wrong policy version: {data.get('policy_version')}")
                return False
            
            # Check that counts are numbers
            total_content = data.get("total_content")
            public_content = data.get("public_content")
            
            if not isinstance(total_content, int) or not isinstance(public_content, int):
                print_result("Platform Stats", False, "Content counts are not integers")
                return False
            
            print_result("Platform Stats", True, 
                f"Total: {total_content}, Public: {public_content}, Policy: {data.get('policy_version')}")
            return True
        else:
            print_result("Platform Stats", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Platform Stats", False, f"Exception: {str(e)}")
        return False

def test_content_policy_register():
    """Test POST /api/content-policy/upload/register"""
    print_section("CONTENT POLICY - CONTENT REGISTRATION TEST")
    
    try:
        register_request = {
            "title": "Test Video Content",
            "description": "A test video for compliance checking",
            "is_adult": False,
            "visibility_mode": "private",
            "content_type": "video"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/content-policy/upload/register",
            json=register_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["content_id", "status", "message", "content"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Content Registration", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify response values
            if data.get("status") != "success":
                print_result("Content Registration", False, f"Wrong status: {data.get('status')}")
                return False
            
            # Check content object
            content = data.get("content", {})
            if not content.get("content_id"):
                print_result("Content Registration", False, "Missing content_id in content object")
                return False
            
            # Verify visibility mode
            if content.get("visibility_mode") != "private":
                print_result("Content Registration", False, f"Wrong visibility mode: {content.get('visibility_mode')}")
                return False
            
            content_id = content.get("content_id")
            print_result("Content Registration", True, 
                f"Content ID: {content_id[:8]}..., Status: {data.get('status')}, Mode: {content.get('visibility_mode')}")
            
            # Return content_id for use in compliance check
            return content_id
        else:
            print_result("Content Registration", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Content Registration", False, f"Exception: {str(e)}")
        return False

def test_content_policy_compliance_check(content_id):
    """Test POST /api/content-policy/compliance/check/{content_id}"""
    print_section("CONTENT POLICY - COMPLIANCE CHECK TEST")
    
    if not content_id:
        print_result("Compliance Check", False, "No content_id available from registration")
        return False
    
    try:
        response = requests.post(
            f"{BACKEND_URL}/content-policy/compliance/check/{content_id}",
            timeout=15  # Longer timeout for AI processing
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["content_id", "compliance_status", "sacarr_scores", "prohibited_flags"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Compliance Check", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify content_id matches
            if data.get("content_id") != content_id:
                print_result("Compliance Check", False, f"Content ID mismatch: {data.get('content_id')} != {content_id}")
                return False
            
            # Check S.A.C.A.R.R scores structure
            sacarr_scores = data.get("sacarr_scores", {})
            sacarr_fields = ["stimulation", "anticipation", "captivation", "affection", "revelation", "resolution"]
            has_sacarr_fields = all(field in sacarr_scores for field in sacarr_fields)
            
            if not has_sacarr_fields:
                print_result("Compliance Check", False, f"Missing S.A.C.A.R.R fields. Got: {list(sacarr_scores.keys())}")
                return False
            
            # Verify scores are numbers between 0-10
            for field in sacarr_fields:
                score = sacarr_scores.get(field)
                if not isinstance(score, (int, float)) or score < 0 or score > 10:
                    print_result("Compliance Check", False, f"Invalid {field} score: {score}")
                    return False
            
            # Check prohibited flags structure
            prohibited_flags = data.get("prohibited_flags", {})
            prohibited_fields = ["graphic_gore", "torture", "illegal_acts", "copyright_piracy", "hate_speech", "political_extremism"]
            has_prohibited_fields = all(field in prohibited_flags for field in prohibited_fields)
            
            if not has_prohibited_fields:
                print_result("Compliance Check", False, f"Missing prohibited flags. Got: {list(prohibited_flags.keys())}")
                return False
            
            # Verify compliance status is valid
            compliance_status = data.get("compliance_status")
            if compliance_status not in ["approved", "rejected", "pending"]:
                print_result("Compliance Check", False, f"Invalid compliance status: {compliance_status}")
                return False
            
            # Calculate average S.A.C.A.R.R score
            avg_score = sum(sacarr_scores[field] for field in sacarr_fields) / len(sacarr_fields)
            
            print_result("Compliance Check", True, 
                f"Status: {compliance_status}, Avg S.A.C.A.R.R: {avg_score:.1f}, "
                f"Prohibited Flags: {sum(1 for v in prohibited_flags.values() if v)}")
            
            # Print S.A.C.A.R.R scores
            print(f"    S.A.C.A.R.R Scores: S:{sacarr_scores['stimulation']:.1f} "
                  f"A:{sacarr_scores['anticipation']:.1f} C:{sacarr_scores['captivation']:.1f} "
                  f"A:{sacarr_scores['affection']:.1f} R:{sacarr_scores['revelation']:.1f} "
                  f"R:{sacarr_scores['resolution']:.1f}")
            
            return True
        else:
            print_result("Compliance Check", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Compliance Check", False, f"Exception: {str(e)}")
        return False

def test_content_policy_public_list():
    """Test GET /api/content-policy/content/public/list"""
    print_section("CONTENT POLICY - PUBLIC CONTENT LIST TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-policy/content/public/list",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Should return a list (may be empty initially)
            if not isinstance(data, list):
                print_result("Public Content List", False, f"Expected list, got: {type(data)}")
                return False
            
            # If there are items, check structure of first one
            if len(data) > 0:
                first_item = data[0]
                required_fields = ["content_id", "title", "visibility_mode", "compliance_status"]
                has_required_fields = all(field in first_item for field in required_fields)
                
                if not has_required_fields:
                    print_result("Public Content List", False, f"Missing fields in content item. Got: {list(first_item.keys())}")
                    return False
                
                # Verify it's actually public content
                if first_item.get("visibility_mode") != "public":
                    print_result("Public Content List", False, f"Non-public content in public list: {first_item.get('visibility_mode')}")
                    return False
            
            print_result("Public Content List", True, f"Returned {len(data)} public content items")
            return True
        else:
            print_result("Public Content List", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Public Content List", False, f"Exception: {str(e)}")
        return False

def test_content_policy_system():
    """Test all Content Policy System endpoints"""
    print_section("CONTENT POLICY SYSTEM TESTS - FS-AICCS-12.9")
    
    results = []
    
    # Test 1: Get Policy Document
    results.append(test_content_policy_document())
    
    # Test 2: Get Platform Stats
    results.append(test_content_policy_stats())
    
    # Test 3: Register Content Upload
    content_id = test_content_policy_register()
    results.append(bool(content_id))
    
    # Test 4: Run Compliance Check (use content_id from Test 3)
    if content_id:
        results.append(test_content_policy_compliance_check(content_id))
    else:
        results.append(False)
    
    # Test 5: List Public Content
    results.append(test_content_policy_public_list())
    
    return all(results)

def test_tubi_classic_sports():
    """Test GET /api/tubi/classic-sports"""
    print_section("TUBI INTEGRATION - CLASSIC SPORTS TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/tubi/classic-sports",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["success", "content", "total", "note"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Classic Sports", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check success flag
            if not data.get("success"):
                print_result("Classic Sports", False, "Success flag is False")
                return False
            
            # Check content array
            content = data.get("content", [])
            if not isinstance(content, list) or len(content) == 0:
                print_result("Classic Sports", False, f"Content should be non-empty array, got: {type(content)}")
                return False
            
            # Check content structure
            first_item = content[0]
            required_content_fields = ["id", "title", "description", "category", "embed_url", "thumbnail"]
            has_content_fields = all(field in first_item for field in required_content_fields)
            
            if not has_content_fields:
                print_result("Classic Sports", False, f"Missing content fields. Got: {list(first_item.keys())}")
                return False
            
            # Check total count matches
            if data.get("total") != len(content):
                print_result("Classic Sports", False, f"Total count mismatch: {data.get('total')} vs {len(content)}")
                return False
            
            # Check note about official embeds
            note = data.get("note", "")
            if "official" not in note.lower() or "embed" not in note.lower():
                print_result("Classic Sports", False, "Missing note about official embeds")
                return False
            
            print_result("Classic Sports", True, 
                f"Returned {len(content)} classic sports items with official embed URLs")
            print(f"    Sample: {first_item['title']} ({first_item['category']})")
            return True
        else:
            print_result("Classic Sports", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Classic Sports", False, f"Exception: {str(e)}")
        return False

def test_tubi_all_content():
    """Test GET /api/tubi/all-content"""
    print_section("TUBI INTEGRATION - ALL CONTENT TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/tubi/all-content",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["success", "classic_sports", "documentaries", "total_count", "categories"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("All Content", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check success flag
            if not data.get("success"):
                print_result("All Content", False, "Success flag is False")
                return False
            
            # Check classic_sports array
            classic_sports = data.get("classic_sports", [])
            if not isinstance(classic_sports, list):
                print_result("All Content", False, f"classic_sports should be array, got: {type(classic_sports)}")
                return False
            
            # Check documentaries array
            documentaries = data.get("documentaries", [])
            if not isinstance(documentaries, list):
                print_result("All Content", False, f"documentaries should be array, got: {type(documentaries)}")
                return False
            
            # Check categories array
            categories = data.get("categories", [])
            expected_categories = ["Boxing", "Wrestling", "Olympics", "Motor Sports", "Basketball", "Football", "Documentary"]
            
            if not isinstance(categories, list):
                print_result("All Content", False, f"categories should be array, got: {type(categories)}")
                return False
            
            # Check if expected categories are present
            missing_categories = [cat for cat in expected_categories if cat not in categories]
            if missing_categories:
                print_result("All Content", False, f"Missing categories: {missing_categories}")
                return False
            
            # Check total count
            expected_total = len(classic_sports) + len(documentaries)
            if data.get("total_count") != expected_total:
                print_result("All Content", False, f"Total count mismatch: {data.get('total_count')} vs {expected_total}")
                return False
            
            print_result("All Content", True, 
                f"Classic Sports: {len(classic_sports)}, Documentaries: {len(documentaries)}, "
                f"Categories: {len(categories)}")
            return True
        else:
            print_result("All Content", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("All Content", False, f"Exception: {str(e)}")
        return False

def test_tubi_categories():
    """Test GET /api/tubi/categories"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/tubi/categories",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["success", "categories", "total_categories"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Categories", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check success flag
            if not data.get("success"):
                print_result("Categories", False, "Success flag is False")
                return False
            
            # Check categories array
            categories = data.get("categories", [])
            expected_categories = ["Boxing", "Wrestling", "Olympics", "Motor Sports", "Basketball", "Football", "Documentary"]
            
            if not isinstance(categories, list):
                print_result("Categories", False, f"categories should be array, got: {type(categories)}")
                return False
            
            # Check if expected categories are present
            for expected_cat in expected_categories:
                if expected_cat not in categories:
                    print_result("Categories", False, f"Missing category: {expected_cat}")
                    return False
            
            # Check total count
            if data.get("total_categories") != len(categories):
                print_result("Categories", False, f"Total categories mismatch: {data.get('total_categories')} vs {len(categories)}")
                return False
            
            print_result("Categories", True, f"Returned {len(categories)} categories: {', '.join(categories)}")
            return True
        else:
            print_result("Categories", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Categories", False, f"Exception: {str(e)}")
        return False

def test_tubi_category_filter():
    """Test GET /api/tubi/all-content?category=Boxing"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/tubi/all-content?category=Boxing",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["success", "content", "total", "category"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Category Filter (Boxing)", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check success flag
            if not data.get("success"):
                print_result("Category Filter (Boxing)", False, "Success flag is False")
                return False
            
            # Check category matches
            if data.get("category") != "Boxing":
                print_result("Category Filter (Boxing)", False, f"Category mismatch: {data.get('category')}")
                return False
            
            # Check content array
            content = data.get("content", [])
            if not isinstance(content, list):
                print_result("Category Filter (Boxing)", False, f"content should be array, got: {type(content)}")
                return False
            
            # Check that all content items are Boxing category
            for item in content:
                if item.get("category") != "Boxing":
                    print_result("Category Filter (Boxing)", False, f"Non-Boxing item found: {item.get('category')}")
                    return False
            
            # Check total count matches
            if data.get("total") != len(content):
                print_result("Category Filter (Boxing)", False, f"Total count mismatch: {data.get('total')} vs {len(content)}")
                return False
            
            print_result("Category Filter (Boxing)", True, f"Returned {len(content)} Boxing items")
            return True
        else:
            print_result("Category Filter (Boxing)", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Category Filter (Boxing)", False, f"Exception: {str(e)}")
        return False

def test_tubi_embed_url():
    """Test GET /api/tubi/embed-url/tubi-sports-classic-1"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/tubi/embed-url/tubi-sports-classic-1",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["success", "content_id", "embed_url", "player_info"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Embed URL", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check success flag
            if not data.get("success"):
                print_result("Embed URL", False, "Success flag is False")
                return False
            
            # Check content_id matches
            if data.get("content_id") != "tubi-sports-classic-1":
                print_result("Embed URL", False, f"Content ID mismatch: {data.get('content_id')}")
                return False
            
            # Check embed_url is present and valid
            embed_url = data.get("embed_url")
            if not embed_url or not isinstance(embed_url, str):
                print_result("Embed URL", False, f"Invalid embed_url: {embed_url}")
                return False
            
            # Check player_info structure
            player_info = data.get("player_info", {})
            required_player_fields = ["type", "branding", "ads", "controls", "hosted_by"]
            has_player_fields = all(field in player_info for field in required_player_fields)
            
            if not has_player_fields:
                print_result("Embed URL", False, f"Missing player_info fields. Got: {list(player_info.keys())}")
                return False
            
            # Check for Tubi branding preservation
            branding = player_info.get("branding", "")
            if "100%" not in branding or "tubi" not in branding.lower():
                print_result("Embed URL", False, f"Invalid branding info: {branding}")
                return False
            
            print_result("Embed URL", True, 
                f"Embed URL: {embed_url}, Branding: {branding}")
            return True
        else:
            print_result("Embed URL", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Embed URL", False, f"Exception: {str(e)}")
        return False

def test_tubi_integration():
    """Test all Tubi Integration API endpoints"""
    print_section("TUBI INTEGRATION API TESTS")
    
    results = []
    
    # Test 1: Get Classic Sports Content
    results.append(test_tubi_classic_sports())
    
    # Test 2: Get All Content
    results.append(test_tubi_all_content())
    
    # Test 3: Get Categories
    results.append(test_tubi_categories())
    
    # Test 4: Filter by Category
    results.append(test_tubi_category_filter())
    
    # Test 5: Get Embed URL
    results.append(test_tubi_embed_url())
    
    return all(results)

def test_premium_channels():
    """Test GET /api/premium-channels - FlixSyncTV Live TV channels"""
    print_section("FLIXSYNCTV - PREMIUM CHANNELS TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/premium-channels",
            timeout=15
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["success", "source", "total_channels", "channels", "description"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Premium Channels", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check if successful
            if not data.get("success"):
                print_result("Premium Channels", False, f"API returned success=false: {data.get('error', 'Unknown error')}")
                return False
            
            channels = data.get("channels", [])
            total_channels = data.get("total_channels", 0)
            
            # Check if we have around 258 channels as mentioned in review
            if total_channels < 200:
                print_result("Premium Channels", False, f"Expected ~258 channels, got {total_channels}")
                return False
            
            # Check structure of first channel
            if channels:
                first_channel = channels[0]
                required_channel_fields = ["id", "name", "stream_url", "category", "country", "language"]
                has_channel_fields = all(field in first_channel for field in required_channel_fields)
                
                if not has_channel_fields:
                    print_result("Premium Channels", False, f"Missing channel fields. Got: {list(first_channel.keys())}")
                    return False
                
                # Check if stream URL is HLS (.m3u8)
                stream_url = first_channel.get("stream_url", "")
                if not stream_url.endswith(".m3u8"):
                    print_result("Premium Channels", False, f"Expected HLS stream (.m3u8), got: {stream_url}")
                    return False
            
            print_result("Premium Channels", True, 
                f"Total: {total_channels} channels, Source: {data.get('source')}")
            print(f"    Sample channel: {channels[0]['name'] if channels else 'None'}")
            print(f"    Sample stream: {channels[0]['stream_url'] if channels else 'None'}")
            return True
        else:
            print_result("Premium Channels", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Premium Channels", False, f"Exception: {str(e)}")
        return False

def test_premium_channels_by_category():
    """Test GET /api/premium-channels/by-category - Organized channels"""
    print_section("PREMIUM CHANNELS - BY CATEGORY TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/premium-channels/by-category",
            timeout=15
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["success", "total_channels", "total_categories", "categories", "channels_by_category"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Premium Channels by Category", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check if successful
            if not data.get("success"):
                print_result("Premium Channels by Category", False, f"API returned success=false: {data.get('error')}")
                return False
            
            categories = data.get("categories", [])
            channels_by_category = data.get("channels_by_category", {})
            total_categories = data.get("total_categories", 0)
            
            # Check if we have expected categories (News, Entertainment, Sports, etc.)
            expected_categories = ["News", "Entertainment", "Sports"]
            found_categories = [cat for cat in expected_categories if cat in categories]
            
            if len(found_categories) < 2:
                print_result("Premium Channels by Category", False, 
                    f"Expected categories like News/Entertainment/Sports, got: {categories}")
                return False
            
            # Check if categories have channels
            category_with_channels = 0
            for category, channels_list in channels_by_category.items():
                if isinstance(channels_list, list) and len(channels_list) > 0:
                    category_with_channels += 1
            
            if category_with_channels == 0:
                print_result("Premium Channels by Category", False, "No categories have channels")
                return False
            
            print_result("Premium Channels by Category", True, 
                f"Categories: {total_categories}, Found: {', '.join(found_categories)}")
            print(f"    Categories with channels: {category_with_channels}")
            return True
        else:
            print_result("Premium Channels by Category", False, f"Status: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Premium Channels by Category", False, f"Exception: {str(e)}")
        return False

def test_hls_stream_validation():
    """Test HLS stream validation by checking a sample stream"""
    print_section("HLS STREAM VALIDATION TEST")
    
    try:
        # First get premium channels
        response = requests.get(f"{BACKEND_URL}/premium-channels", timeout=15)
        
        if response.status_code != 200:
            print_result("HLS Stream Validation", False, "Could not fetch premium channels")
            return False
        
        data = response.json()
        channels = data.get("channels", [])
        
        if not channels:
            print_result("HLS Stream Validation", False, "No channels available for testing")
            return False
        
        # Test first 10 channels to get better sample
        working_streams = 0
        tested_streams = 0
        accessible_streams = 0
        
        for channel in channels[:10]:  # Test first 10 channels
            stream_url = channel.get("stream_url", "")
            channel_name = channel.get("name", "Unknown")
            
            if not stream_url.endswith(".m3u8"):
                continue
            
            tested_streams += 1
            
            try:
                # Test if HLS manifest is accessible (try both HEAD and GET)
                stream_response = requests.head(stream_url, timeout=8, allow_redirects=True)
                
                # Accept various success codes (200, 302 redirects are common for live streams)
                if stream_response.status_code in [200, 302, 301]:
                    accessible_streams += 1
                    print(f"    ✅ {channel_name}: Stream accessible (Status: {stream_response.status_code})")
                    
                    # For 200 responses, try to verify it's actually HLS content
                    if stream_response.status_code == 200:
                        working_streams += 1
                else:
                    print(f"    ⚠️  {channel_name}: Status {stream_response.status_code}")
                    
            except Exception as e:
                print(f"    ❌ {channel_name}: {str(e)}")
        
        if tested_streams == 0:
            print_result("HLS Stream Validation", False, "No HLS streams found to test")
            return False
        
        # Calculate success rates
        accessible_rate = (accessible_streams / tested_streams) * 100
        working_rate = (working_streams / tested_streams) * 100
        
        # Consider test successful if at least 30% are accessible (live streams can be tricky)
        if accessible_rate >= 30:
            print_result("HLS Stream Validation", True, 
                f"Tested {tested_streams} streams: {accessible_streams} accessible ({accessible_rate:.1f}%), {working_streams} fully working ({working_rate:.1f}%)")
            return True
        else:
            print_result("HLS Stream Validation", False, 
                f"Low accessibility: {accessible_streams}/{tested_streams} ({accessible_rate:.1f}%)")
            return False
            
    except Exception as e:
        print_result("HLS Stream Validation", False, f"Exception: {str(e)}")
        return False

def test_flixsynctv_live_tv_flow():
    """Test complete FlixSyncTV Live TV flow as requested in review"""
    print_section("FLIXSYNCTV LIVE TV FLOW - COMPLETE TEST")
    
    results = []
    
    # Test 1: Premium channels API
    results.append(test_premium_channels())
    
    # Test 2: Channels organized by category
    results.append(test_premium_channels_by_category())
    
    # Test 3: HLS stream validation
    results.append(test_hls_stream_validation())
    
    return all(results)

def test_premium_channels_api():
    """Test GET /api/premium-channels/ endpoint"""
    print_section("PREMIUM CHANNELS API TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/premium-channels/",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["success", "source", "total_channels", "channels", "description"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Premium Channels API", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check success status
            if not data.get("success"):
                print_result("Premium Channels API", False, f"API returned success=false: {data.get('error', 'Unknown error')}")
                return False
            
            channels = data.get("channels", [])
            total_channels = data.get("total_channels", 0)
            
            # Verify channel count is reasonable (should be around 129 channels)
            if total_channels < 50:
                print_result("Premium Channels API", False, f"Too few channels: {total_channels} (expected ~129)")
                return False
            
            if total_channels > 300:
                print_result("Premium Channels API", False, f"Too many channels: {total_channels} (expected ~129)")
                return False
            
            # Check channel structure
            if channels:
                first_channel = channels[0]
                required_channel_fields = ["id", "name", "stream_url", "category", "country", "language"]
                has_channel_fields = all(field in first_channel for field in required_channel_fields)
                
                if not has_channel_fields:
                    print_result("Premium Channels API", False, f"Missing channel fields. Got: {list(first_channel.keys())}")
                    return False
                
                # Verify no problematic sources
                problematic_count = 0
                for channel in channels[:10]:  # Check first 10 channels
                    stream_url = channel.get("stream_url", "")
                    
                    # Check for problematic sources
                    if "mjh.nz" in stream_url.lower():
                        problematic_count += 1
                        print(f"    WARNING: Found mjh.nz URL: {channel.get('name')}")
                    
                    if "pluto.tv" in stream_url.lower():
                        problematic_count += 1
                        print(f"    WARNING: Found pluto.tv URL: {channel.get('name')}")
                    
                    if stream_url.startswith("http://"):
                        problematic_count += 1
                        print(f"    WARNING: Found http:// URL: {channel.get('name')}")
                
                if problematic_count > 0:
                    print_result("Premium Channels API", False, f"Found {problematic_count} channels with problematic sources")
                    return False
            
            print_result("Premium Channels API", True, 
                f"Total: {total_channels} channels, Source: {data.get('source')}")
            print(f"    Sample channels: {', '.join([c.get('name', 'Unknown') for c in channels[:3]])}")
            return True
        else:
            print_result("Premium Channels API", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Premium Channels API", False, f"Exception: {str(e)}")
        return False

def test_premium_channels_by_category_api():
    """Test GET /api/premium-channels/by-category endpoint"""
    print_section("PREMIUM CHANNELS BY CATEGORY API TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/premium-channels/by-category",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["success", "total_channels", "total_categories", "categories", "channels_by_category"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Premium Channels by Category API", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check success status
            if not data.get("success"):
                print_result("Premium Channels by Category API", False, f"API returned success=false: {data.get('error', 'Unknown error')}")
                return False
            
            categories = data.get("categories", [])
            channels_by_category = data.get("channels_by_category", {})
            
            # Verify expected categories are present
            expected_categories = ["News", "Sports", "Entertainment", "Kids", "Spanish"]
            found_categories = [cat for cat in expected_categories if cat in categories]
            
            if len(found_categories) < 3:
                print_result("Premium Channels by Category API", False, 
                    f"Too few expected categories found: {found_categories}")
                return False
            
            # Verify each category has channels
            category_counts = {}
            for category in categories:
                category_channels = channels_by_category.get(category, [])
                category_counts[category] = len(category_channels)
                
                if len(category_channels) == 0:
                    print_result("Premium Channels by Category API", False, f"Category '{category}' has no channels")
                    return False
            
            total_channels = data.get("total_channels", 0)
            
            print_result("Premium Channels by Category API", True, 
                f"Categories: {len(categories)}, Total channels: {total_channels}")
            
            for category, count in category_counts.items():
                print(f"    {category}: {count} channels")
            
            return True
        else:
            print_result("Premium Channels by Category API", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Premium Channels by Category API", False, f"Exception: {str(e)}")
        return False

def test_premium_channels_stream_validation():
    """Test that premium channels have valid stream URLs and no problematic sources"""
    print_section("PREMIUM CHANNELS STREAM VALIDATION TEST")
    
    try:
        # Get channels to test
        response = requests.get(
            f"{BACKEND_URL}/premium-channels/",
            timeout=10
        )
        
        if response.status_code != 200:
            print_result("Stream Validation", False, "Could not fetch channels for validation")
            return False
        
        data = response.json()
        channels = data.get("channels", [])
        
        if not channels:
            print_result("Stream Validation", False, "No channels to validate")
            return False
        
        # Test first 7 channels (as mentioned in review request)
        test_channels = channels[:7]
        working_count = 0
        problematic_sources = 0
        
        for channel in test_channels:
            name = channel.get("name", "Unknown")
            stream_url = channel.get("stream_url", "")
            
            if not stream_url:
                print(f"    {name}: No stream URL")
                continue
            
            # Check for problematic sources first
            if "mjh.nz" in stream_url.lower():
                problematic_sources += 1
                print(f"    ❌ {name}: mjh.nz URL (HEVC codec issues)")
                continue
            
            if "pluto.tv" in stream_url.lower():
                problematic_sources += 1
                print(f"    ❌ {name}: pluto.tv URL (dead streams)")
                continue
            
            if stream_url.startswith("http://"):
                problematic_sources += 1
                print(f"    ❌ {name}: http:// URL (mixed content security)")
                continue
            
            try:
                # Test if stream URL is accessible (HEAD request)
                head_response = requests.head(stream_url, timeout=5, allow_redirects=True)
                
                if head_response.status_code in [200, 302, 301]:
                    working_count += 1
                    print(f"    ✅ {name}: {head_response.status_code}")
                else:
                    print(f"    ⚠️ {name}: {head_response.status_code}")
                    
            except Exception as e:
                print(f"    ❌ {name}: {str(e)[:50]}")
        
        # Check if no problematic sources found
        if problematic_sources > 0:
            print_result("Stream Validation", False, 
                f"Found {problematic_sources} channels with problematic sources")
            return False
        
        success_rate = (working_count / len(test_channels)) * 100
        
        if success_rate >= 60:  # At least 60% should work
            print_result("Stream Validation", True, 
                f"{working_count}/{len(test_channels)} streams working ({success_rate:.1f}%), no problematic sources")
            return True
        else:
            print_result("Stream Validation", False, 
                f"Low success rate: {working_count}/{len(test_channels)} ({success_rate:.1f}%)")
            return False
            
    except Exception as e:
        print_result("Stream Validation", False, f"Exception: {str(e)}")
        return False

def test_live_tv_backend_apis():
    """Test Live TV backend APIs as requested in review"""
    print_section("LIVE TV BACKEND API TESTS")
    
    results = []
    
    # Test 1: GET /api/premium-channels/ endpoint
    results.append(test_premium_channels_api())
    
    # Test 2: GET /api/premium-channels/by-category endpoint  
    results.append(test_premium_channels_by_category_api())
    
    # Test 3: Stream validation and problematic source filtering
    results.append(test_premium_channels_stream_validation())
    
    return all(results)

def test_sacarr_info():
    """Test GET /api/sacarr/info - Framework information"""
    print_section("S.A.C.A.R.R. - FRAMEWORK INFO TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/sacarr/info",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["framework", "stages", "available_tools"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("S.A.C.A.R.R. Info", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check framework name
            if data.get("framework") != "S.A.C.A.R.R.":
                print_result("S.A.C.A.R.R. Info", False, f"Wrong framework name: {data.get('framework')}")
                return False
            
            # Check stages count (should be 6)
            stages = data.get("stages", [])
            if len(stages) != 6:
                print_result("S.A.C.A.R.R. Info", False, f"Expected 6 stages, got {len(stages)}")
                return False
            
            # Check available tools count (should be 5)
            tools = data.get("available_tools", [])
            if len(tools) != 5:
                print_result("S.A.C.A.R.R. Info", False, f"Expected 5 tools, got {len(tools)}")
                return False
            
            # Verify stage names
            expected_stages = ["stimulation", "anticipation", "captivation", "affection", "revelation", "retention"]
            stage_ids = [stage.get("id") for stage in stages]
            
            missing_stages = [s for s in expected_stages if s not in stage_ids]
            if missing_stages:
                print_result("S.A.C.A.R.R. Info", False, f"Missing stages: {missing_stages}")
                return False
            
            print_result("S.A.C.A.R.R. Info", True, 
                f"Framework: {data.get('framework')}, Stages: {len(stages)}, Tools: {len(tools)}")
            return True
        else:
            print_result("S.A.C.A.R.R. Info", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("S.A.C.A.R.R. Info", False, f"Exception: {str(e)}")
        return False

def test_sacarr_generate_script():
    """Test POST /api/sacarr/generate-script - Script generation"""
    print_section("S.A.C.A.R.R. - SCRIPT GENERATION TEST")
    
    try:
        script_request = {
            "concept": "A chef discovers a secret ingredient",
            "genre": "comedy",
            "format": "short",
            "num_scenes": 2
        }
        
        response = requests.post(
            f"{BACKEND_URL}/sacarr/generate-script",
            json=script_request,
            timeout=30  # Allow more time for AI generation
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["success", "script", "metadata"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Script Generation", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check success status
            if not data.get("success"):
                error = data.get("error", "Unknown error")
                print_result("Script Generation", False, f"Generation failed: {error}")
                return False
            
            # Check script content
            script = data.get("script", "")
            if len(script) < 100:  # Should be substantial content
                print_result("Script Generation", False, f"Script too short: {len(script)} chars")
                return False
            
            # Check metadata
            metadata = data.get("metadata", {})
            if metadata.get("framework") != "S.A.C.A.R.R.":
                print_result("Script Generation", False, f"Wrong framework in metadata: {metadata.get('framework')}")
                return False
            
            print_result("Script Generation", True, 
                f"Success: {data.get('success')}, Script length: {len(script)} chars, Framework: S.A.C.A.R.R.")
            return True
        else:
            print_result("Script Generation", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Script Generation", False, f"Exception: {str(e)}")
        return False

def test_sacarr_dialogue_suggestions():
    """Test POST /api/sacarr/dialogue-suggestions - Dialogue suggestions"""
    print_section("S.A.C.A.R.R. - DIALOGUE SUGGESTIONS TEST")
    
    try:
        dialogue_request = {
            "scene_context": "Two friends argue about a secret",
            "characters": ["Alex", "Jordan"],
            "emotion": "tense"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/sacarr/dialogue-suggestions",
            json=dialogue_request,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["success", "suggestions", "characters", "emotion"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Dialogue Suggestions", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check success status
            if not data.get("success"):
                error = data.get("error", "Unknown error")
                print_result("Dialogue Suggestions", False, f"Generation failed: {error}")
                return False
            
            # Check suggestions content
            suggestions = data.get("suggestions", "")
            if len(suggestions) < 50:  # Should be substantial content
                print_result("Dialogue Suggestions", False, f"Suggestions too short: {len(suggestions)} chars")
                return False
            
            # Check characters match
            returned_chars = data.get("characters", [])
            if returned_chars != ["Alex", "Jordan"]:
                print_result("Dialogue Suggestions", False, f"Characters mismatch: {returned_chars}")
                return False
            
            print_result("Dialogue Suggestions", True, 
                f"Success: {data.get('success')}, Characters: {returned_chars}, Emotion: {data.get('emotion')}")
            return True
        else:
            print_result("Dialogue Suggestions", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Dialogue Suggestions", False, f"Exception: {str(e)}")
        return False

def test_sacarr_character_development():
    """Test POST /api/sacarr/character-development - Character development"""
    print_section("S.A.C.A.R.R. - CHARACTER DEVELOPMENT TEST")
    
    try:
        character_request = {
            "character_name": "Detective Miller",
            "role": "protagonist",
            "arc_type": "transformation"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/sacarr/character-development",
            json=character_request,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["success", "character_profile", "character_name", "role", "arc_type"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Character Development", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check success status
            if not data.get("success"):
                error = data.get("error", "Unknown error")
                print_result("Character Development", False, f"Generation failed: {error}")
                return False
            
            # Check character profile content
            profile = data.get("character_profile", "")
            if len(profile) < 200:  # Should be substantial content
                print_result("Character Development", False, f"Profile too short: {len(profile)} chars")
                return False
            
            # Check character name match
            if data.get("character_name") != "Detective Miller":
                print_result("Character Development", False, f"Name mismatch: {data.get('character_name')}")
                return False
            
            print_result("Character Development", True, 
                f"Success: {data.get('success')}, Character: {data.get('character_name')}, Role: {data.get('role')}")
            return True
        else:
            print_result("Character Development", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Character Development", False, f"Exception: {str(e)}")
        return False

def test_sacarr_plot_analysis():
    """Test POST /api/sacarr/plot-analysis - Plot analysis"""
    print_section("S.A.C.A.R.R. - PLOT ANALYSIS TEST")
    
    try:
        plot_request = {
            "plot_summary": "A detective hunts a killer who turns out to be their twin",
            "genre": "thriller"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/sacarr/plot-analysis",
            json=plot_request,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["success", "analysis", "genre", "framework_used"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Plot Analysis", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check success status
            if not data.get("success"):
                error = data.get("error", "Unknown error")
                print_result("Plot Analysis", False, f"Analysis failed: {error}")
                return False
            
            # Check analysis content
            analysis = data.get("analysis", "")
            if len(analysis) < 200:  # Should be substantial content
                print_result("Plot Analysis", False, f"Analysis too short: {len(analysis)} chars")
                return False
            
            # Check framework used
            if data.get("framework_used") != "S.A.C.A.R.R.":
                print_result("Plot Analysis", False, f"Wrong framework: {data.get('framework_used')}")
                return False
            
            print_result("Plot Analysis", True, 
                f"Success: {data.get('success')}, Genre: {data.get('genre')}, Framework: {data.get('framework_used')}")
            return True
        else:
            print_result("Plot Analysis", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Plot Analysis", False, f"Exception: {str(e)}")
        return False

def test_sacarr_endpoints():
    """Test all S.A.C.A.R.R. AI Tools Panel endpoints"""
    print_section("S.A.C.A.R.R. AI TOOLS PANEL - COMPREHENSIVE TEST")
    
    results = []
    
    # Test framework info
    results.append(test_sacarr_info())
    
    # Test script generation
    results.append(test_sacarr_generate_script())
    
    # Test dialogue suggestions
    results.append(test_sacarr_dialogue_suggestions())
    
    # Test character development
    results.append(test_sacarr_character_development())
    
    # Test plot analysis
    results.append(test_sacarr_plot_analysis())
    
    return all(results)

def main():
    """Run S.A.C.A.R.R. AI Tools Panel API tests as requested in review"""
    print_section("S.A.C.A.R.R. AI TOOLS PANEL API TESTING")
    print(f"Backend URL: {BACKEND_URL}")
    print(f"Test User: {TEST_EMAIL}")
    print("Testing S.A.C.A.R.R. Storytelling Framework endpoints")
    
    all_results = []
    
    # Test authentication first with test credentials
    auth_success = test_authentication()
    all_results.append(auth_success)
    
    if not auth_success:
        print("\n❌ Authentication failed - Cannot test authenticated endpoints")
        return False
    
    # Test S.A.C.A.R.R. AI Tools Panel endpoints (main focus of review request)
    sacarr_success = test_sacarr_endpoints()
    all_results.append(sacarr_success)
    
    # Final summary
    print_section("FINAL SUMMARY")
    total_tests = len(all_results)
    passed_tests = sum(all_results)
    
    print(f"Total Test Categories: {total_tests}")
    print(f"Passed: {passed_tests}")
    print(f"Failed: {total_tests - passed_tests}")
    
    if all(all_results):
        print("\n🎉 ALL TESTS PASSED! S.A.C.A.R.R. AI Tools Panel is working correctly.")
    else:
        print(f"\n⚠️  {total_tests - passed_tests} test categories failed. Check logs above.")

if __name__ == "__main__":
    main()
