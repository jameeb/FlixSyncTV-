#!/usr/bin/env python3
"""
EasyEdit Backend API Testing
Tests all EasyEdit API endpoints as requested in the review
"""

import requests
import json
import os

# Backend URL from frontend/.env
BACKEND_URL = "https://blender-pipeline.preview.emergentagent.com/api"

# Test credentials (no auth required for EasyEdit - uses mock user_id)
TEST_EMAIL = "creator@test.com"
TEST_PASSWORD = "password123"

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

def test_easyedit_info():
    """Test GET /api/easyedit/info"""
    print_section("EASYEDIT - PLATFORM INFO TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/easyedit/info",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["platform", "description", "modes", "tools", "features"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("EasyEdit Info", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check modes structure
            modes = data.get("modes", {})
            if "auto" not in modes or "manual" not in modes:
                print_result("EasyEdit Info", False, "Missing auto or manual mode")
                return False
            
            # Check tools
            tools = data.get("tools", {})
            expected_tools = ["keyout", "frame", "natron"]
            if not all(tool in tools for tool in expected_tools):
                print_result("EasyEdit Info", False, f"Missing tools. Got: {list(tools.keys())}")
                return False
            
            print_result("EasyEdit Info", True, 
                f"Platform: {data.get('platform')}, Tools: {len(tools)}, Modes: {len(modes)}")
            return True
        else:
            print_result("EasyEdit Info", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("EasyEdit Info", False, f"Exception: {str(e)}")
        return False

def test_easyedit_tools():
    """Test GET /api/easyedit/tools"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/easyedit/tools",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check structure
            if "tools" not in data or "total_count" not in data:
                print_result("EasyEdit Tools", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            tools = data.get("tools", [])
            
            # Should have 3 tools: KeyOut, Frame, Natron
            if len(tools) != 3:
                print_result("EasyEdit Tools", False, f"Expected 3 tools, got {len(tools)}")
                return False
            
            # Check tool structure
            expected_tool_names = ["KeyOut", "Frame", "Natron"]
            tool_names = [tool.get("name") for tool in tools]
            
            if not all(name in tool_names for name in expected_tool_names):
                print_result("EasyEdit Tools", False, f"Missing tools. Got: {tool_names}")
                return False
            
            # Check first tool structure
            first_tool = tools[0]
            required_tool_fields = ["id", "name", "description", "capabilities", "typical_time_per_minute"]
            has_tool_fields = all(field in first_tool for field in required_tool_fields)
            
            if not has_tool_fields:
                print_result("EasyEdit Tools", False, f"Missing tool fields. Got: {list(first_tool.keys())}")
                return False
            
            print_result("EasyEdit Tools", True, 
                f"3 tools returned: {', '.join(tool_names)}")
            return True
        else:
            print_result("EasyEdit Tools", False, f"Status: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("EasyEdit Tools", False, f"Exception: {str(e)}")
        return False

def test_easyedit_presets():
    """Test GET /api/easyedit/presets"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/easyedit/presets",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check structure
            if "presets" not in data or "total_count" not in data:
                print_result("EasyEdit Presets", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            presets = data.get("presets", [])
            
            # Should have 4 presets
            if len(presets) != 4:
                print_result("EasyEdit Presets", False, f"Expected 4 presets, got {len(presets)}")
                return False
            
            # Check preset names
            expected_presets = ["Background Removal", "Color Grading", "Smooth Transitions", "Full Production"]
            preset_names = [preset.get("name") for preset in presets]
            
            if not all(name in preset_names for name in expected_presets):
                print_result("EasyEdit Presets", False, f"Missing presets. Got: {preset_names}")
                return False
            
            # Check first preset structure
            first_preset = presets[0]
            required_preset_fields = ["id", "name", "description", "tools", "auto_settings"]
            has_preset_fields = all(field in first_preset for field in required_preset_fields)
            
            if not has_preset_fields:
                print_result("EasyEdit Presets", False, f"Missing preset fields. Got: {list(first_preset.keys())}")
                return False
            
            print_result("EasyEdit Presets", True, 
                f"4 presets returned: {', '.join(preset_names)}")
            return True
        else:
            print_result("EasyEdit Presets", False, f"Status: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("EasyEdit Presets", False, f"Exception: {str(e)}")
        return False

def test_easyedit_create_auto_project():
    """Test POST /api/easyedit/create - Auto mode project"""
    
    try:
        auto_request = {
            "title": "Background Removal Project",
            "mode": "auto",
            "preset": "background_removal"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/easyedit/create",
            json=auto_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["project_id", "user_id", "title", "mode", "selected_tools", "status"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Create Auto Project", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify auto mode settings
            if data.get("mode") != "auto":
                print_result("Create Auto Project", False, f"Expected mode 'auto', got {data.get('mode')}")
                return False
            
            # Verify tools automatically set from preset
            selected_tools = data.get("selected_tools", [])
            if "keyout" not in selected_tools:
                print_result("Create Auto Project", False, f"Expected 'keyout' tool for background_removal preset")
                return False
            
            # Verify status is draft
            if data.get("status") != "draft":
                print_result("Create Auto Project", False, f"Expected status 'draft', got {data.get('status')}")
                return False
            
            print_result("Create Auto Project", True, 
                f"Project ID: {data.get('project_id')[:8]}..., Tools: {selected_tools}")
            return data.get("project_id")  # Return project_id for further tests
        else:
            print_result("Create Auto Project", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Create Auto Project", False, f"Exception: {str(e)}")
        return False

def test_easyedit_create_manual_project():
    """Test POST /api/easyedit/create - Manual mode project"""
    
    try:
        manual_request = {
            "title": "Custom Editing Project",
            "mode": "manual",
            "selected_tools": ["keyout", "frame", "natron"]
        }
        
        response = requests.post(
            f"{BACKEND_URL}/easyedit/create",
            json=manual_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["project_id", "user_id", "title", "mode", "selected_tools", "status"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Create Manual Project", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify manual mode settings
            if data.get("mode") != "manual":
                print_result("Create Manual Project", False, f"Expected mode 'manual', got {data.get('mode')}")
                return False
            
            # Verify tools correctly set
            selected_tools = data.get("selected_tools", [])
            expected_tools = ["keyout", "frame", "natron"]
            if not all(tool in selected_tools for tool in expected_tools):
                print_result("Create Manual Project", False, f"Missing tools. Expected: {expected_tools}, Got: {selected_tools}")
                return False
            
            # Verify status is draft
            if data.get("status") != "draft":
                print_result("Create Manual Project", False, f"Expected status 'draft', got {data.get('status')}")
                return False
            
            print_result("Create Manual Project", True, 
                f"Project ID: {data.get('project_id')[:8]}..., Tools: {selected_tools}")
            return data.get("project_id")  # Return project_id for further tests
        else:
            print_result("Create Manual Project", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Create Manual Project", False, f"Exception: {str(e)}")
        return False

def test_easyedit_list_projects(project_ids):
    """Test GET /api/easyedit/projects"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/easyedit/projects",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Should return a list
            if not isinstance(data, list):
                print_result("List Projects", False, f"Expected list, got {type(data)}")
                return False
            
            # Should have at least the projects we created
            valid_project_ids = [p for p in project_ids if p]
            if len(data) < len(valid_project_ids):
                print_result("List Projects", False, f"Expected at least {len(valid_project_ids)} projects, got {len(data)}")
                return False
            
            # Check first project structure
            if data:
                first_project = data[0]
                required_fields = ["project_id", "title", "mode", "status", "created_at"]
                has_all_fields = all(field in first_project for field in required_fields)
                
                if not has_all_fields:
                    print_result("List Projects", False, f"Missing project fields. Got: {list(first_project.keys())}")
                    return False
            
            # Verify projects are sorted by creation date (newest first)
            if len(data) > 1:
                first_created = data[0].get("created_at")
                second_created = data[1].get("created_at")
                if first_created < second_created:
                    print_result("List Projects", False, "Projects not sorted by creation date (newest first)")
                    return False
            
            print_result("List Projects", True, f"Returned {len(data)} projects")
            return True
        else:
            print_result("List Projects", False, f"Status: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("List Projects", False, f"Exception: {str(e)}")
        return False

def test_easyedit_get_project(project_id):
    """Test GET /api/easyedit/projects/{project_id}"""
    
    if not project_id:
        print_result("Get Specific Project", False, "No project ID available")
        return False
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/easyedit/projects/{project_id}",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["project_id", "title", "mode", "selected_tools", "status"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Get Specific Project", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify project ID matches
            if data.get("project_id") != project_id:
                print_result("Get Specific Project", False, f"Project ID mismatch. Expected: {project_id}, Got: {data.get('project_id')}")
                return False
            
            print_result("Get Specific Project", True, 
                f"Project: {data.get('title')}, Mode: {data.get('mode')}")
            return True
        else:
            print_result("Get Specific Project", False, f"Status: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Get Specific Project", False, f"Exception: {str(e)}")
        return False

def test_easyedit_upload_video(project_id):
    """Test POST /api/easyedit/projects/{project_id}/upload-video"""
    
    if not project_id:
        print_result("Upload Video", False, "No project ID available")
        return False
    
    try:
        upload_request = {
            "video_url": "https://example.com/test-video.mp4",
            "duration_seconds": 120.5
        }
        
        response = requests.post(
            f"{BACKEND_URL}/easyedit/projects/{project_id}/upload-video",
            json=upload_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["project_id", "video_url", "video_duration_seconds", "editing_steps"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Upload Video", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify video URL is set
            if data.get("video_url") != upload_request["video_url"]:
                print_result("Upload Video", False, "Video URL not set correctly")
                return False
            
            # Verify duration is set
            if data.get("video_duration_seconds") != upload_request["duration_seconds"]:
                print_result("Upload Video", False, "Video duration not set correctly")
                return False
            
            # Verify editing steps are generated
            editing_steps = data.get("editing_steps", [])
            selected_tools = data.get("selected_tools", [])
            
            if len(editing_steps) != len(selected_tools):
                print_result("Upload Video", False, f"Editing steps count mismatch. Tools: {len(selected_tools)}, Steps: {len(editing_steps)}")
                return False
            
            print_result("Upload Video", True, 
                f"Video uploaded, Duration: {data.get('video_duration_seconds')}s, Steps: {len(editing_steps)}")
            return True
        else:
            print_result("Upload Video", False, f"Status: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Upload Video", False, f"Exception: {str(e)}")
        return False

def test_easyedit_start_editing(project_id):
    """Test POST /api/easyedit/projects/{project_id}/edit"""
    
    if not project_id:
        print_result("Start Editing", False, "No project ID available")
        return False
    
    try:
        response = requests.post(
            f"{BACKEND_URL}/easyedit/projects/{project_id}/edit",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["job_id", "project_id", "status", "mode", "tools", "total_steps", "estimated_time_seconds"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Start Editing", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify job ID is returned
            job_id = data.get("job_id")
            if not job_id:
                print_result("Start Editing", False, "No job_id returned")
                return False
            
            # Verify status is editing
            if data.get("status") != "editing":
                print_result("Start Editing", False, f"Expected status 'editing', got {data.get('status')}")
                return False
            
            # Verify estimated time is reasonable
            estimated_time = data.get("estimated_time_seconds")
            if not isinstance(estimated_time, int) or estimated_time <= 0:
                print_result("Start Editing", False, f"Invalid estimated time: {estimated_time}")
                return False
            
            print_result("Start Editing", True, 
                f"Job ID: {job_id[:8]}..., Est. Time: {estimated_time}s, Steps: {data.get('total_steps')}")
            return job_id
        else:
            print_result("Start Editing", False, f"Status: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Start Editing", False, f"Exception: {str(e)}")
        return False

def test_easyedit_delete_project(project_id):
    """Test DELETE /api/easyedit/projects/{project_id}"""
    
    if not project_id:
        print_result("Delete Project", False, "No project ID available")
        return False
    
    try:
        response = requests.delete(
            f"{BACKEND_URL}/easyedit/projects/{project_id}",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            if "message" not in data or "project_id" not in data:
                print_result("Delete Project", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify project ID matches
            if data.get("project_id") != project_id:
                print_result("Delete Project", False, "Project ID mismatch in response")
                return False
            
            print_result("Delete Project", True, f"Project {project_id[:8]}... deleted")
            return True
        else:
            print_result("Delete Project", False, f"Status: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Delete Project", False, f"Exception: {str(e)}")
        return False

def test_easyedit_validation():
    """Test validation for EasyEdit endpoints"""
    print_section("EASYEDIT - VALIDATION TESTS")
    
    results = []
    
    # Test 1: Invalid mode
    try:
        invalid_request = {
            "title": "Test Project",
            "mode": "invalid_mode"
        }
        response = requests.post(f"{BACKEND_URL}/easyedit/create", json=invalid_request, timeout=10)
        
        if response.status_code == 400:
            print_result("Invalid Mode", True, "Correctly rejected invalid mode")
            results.append(True)
        else:
            print_result("Invalid Mode", False, f"Expected 400, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Invalid Mode", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 2: Invalid preset
    try:
        invalid_request = {
            "title": "Test Project",
            "mode": "auto",
            "preset": "invalid_preset"
        }
        response = requests.post(f"{BACKEND_URL}/easyedit/create", json=invalid_request, timeout=10)
        
        if response.status_code == 400:
            print_result("Invalid Preset", True, "Correctly rejected invalid preset")
            results.append(True)
        else:
            print_result("Invalid Preset", False, f"Expected 400, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Invalid Preset", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 3: Invalid tool
    try:
        invalid_request = {
            "title": "Test Project",
            "mode": "manual",
            "selected_tools": ["invalid_tool"]
        }
        response = requests.post(f"{BACKEND_URL}/easyedit/create", json=invalid_request, timeout=10)
        
        if response.status_code == 400:
            print_result("Invalid Tool", True, "Correctly rejected invalid tool")
            results.append(True)
        else:
            print_result("Invalid Tool", False, f"Expected 400, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Invalid Tool", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 4: Start editing without video
    try:
        # First create a project without video
        create_request = {
            "title": "Test Project Without Video",
            "mode": "auto",
            "preset": "background_removal"
        }
        create_response = requests.post(f"{BACKEND_URL}/easyedit/create", json=create_request, timeout=10)
        
        if create_response.status_code == 200:
            project_id = create_response.json().get("project_id")
            
            # Try to start editing without uploading video
            edit_response = requests.post(f"{BACKEND_URL}/easyedit/projects/{project_id}/edit", timeout=10)
            
            if edit_response.status_code == 400:
                print_result("Start Editing Without Video", True, "Correctly rejected editing without video")
                results.append(True)
            else:
                print_result("Start Editing Without Video", False, f"Expected 400, got {edit_response.status_code}")
                results.append(False)
        else:
            print_result("Start Editing Without Video", False, "Failed to create test project")
            results.append(False)
    except Exception as e:
        print_result("Start Editing Without Video", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 5: Get non-existent project
    try:
        response = requests.get(f"{BACKEND_URL}/easyedit/projects/non-existent-id", timeout=10)
        
        if response.status_code == 404:
            print_result("Non-existent Project", True, "Correctly returned 404 for non-existent project")
            results.append(True)
        else:
            print_result("Non-existent Project", False, f"Expected 404, got {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Non-existent Project", False, f"Exception: {str(e)}")
        results.append(False)
    
    return all(results)

def test_easyedit_api():
    """Test all EasyEdit API endpoints"""
    print_section("EASYEDIT API COMPREHENSIVE TESTING")
    
    results = []
    project_ids = []
    
    # Test 1: Get Platform Info, Tools, and Presets
    print_section("PLATFORM INFORMATION")
    results.append(test_easyedit_info())
    results.append(test_easyedit_tools())
    results.append(test_easyedit_presets())
    
    # Test 2: Create Auto Mode Project
    print_section("AUTO MODE PROJECT CREATION")
    auto_project_id = test_easyedit_create_auto_project()
    results.append(bool(auto_project_id))
    project_ids.append(auto_project_id)
    
    # Test 3: Create Manual Mode Project
    print_section("MANUAL MODE PROJECT CREATION")
    manual_project_id = test_easyedit_create_manual_project()
    results.append(bool(manual_project_id))
    project_ids.append(manual_project_id)
    
    # Test 4: List Projects
    print_section("PROJECT LISTING")
    results.append(test_easyedit_list_projects(project_ids))
    
    # Test 5: Get Specific Project
    print_section("PROJECT RETRIEVAL")
    results.append(test_easyedit_get_project(auto_project_id))
    
    # Test 6: Upload Video to Project
    print_section("VIDEO UPLOAD")
    results.append(test_easyedit_upload_video(auto_project_id))
    
    # Test 7: Start Editing Process
    print_section("EDITING PROCESS")
    job_id = test_easyedit_start_editing(auto_project_id)
    results.append(bool(job_id))
    
    # Test 8: Delete Project
    print_section("PROJECT DELETION")
    results.append(test_easyedit_delete_project(manual_project_id))
    
    # Test 9: Validation Tests
    results.append(test_easyedit_validation())
    
    return all(results)

def main():
    """Run EasyEdit Backend API Tests"""
    print_section("EASYEDIT BACKEND API TESTING")
    print(f"Backend URL: {BACKEND_URL}")
    print("Testing EasyEdit AI-powered video editing pipeline")
    
    # Test EasyEdit API (as requested in review)
    easyedit_success = test_easyedit_api()
    
    # Final summary
    print_section("FINAL SUMMARY")
    
    if easyedit_success:
        print("✅ ALL EASYEDIT TESTS PASSED!")
        print("\nEasyEdit Backend API Test Results:")
        print("✅ Platform Info - Returns platform information with modes and tools")
        print("✅ Tools Endpoint - Returns 3 editing tools (KeyOut, Frame, Natron)")
        print("✅ Presets Endpoint - Returns 4 editing presets")
        print("✅ Auto Mode Project Creation - Creates project with preset tools")
        print("✅ Manual Mode Project Creation - Creates project with selected tools")
        print("✅ Project Listing - Lists all user projects")
        print("✅ Project Retrieval - Gets specific project details")
        print("✅ Video Upload - Uploads video and generates editing steps")
        print("✅ Editing Process - Starts editing and returns job ID")
        print("✅ Project Deletion - Deletes project successfully")
        print("✅ Validation - Correctly handles invalid inputs")
        print("\n🎉 EasyEdit Backend API is fully functional!")
    else:
        print("❌ SOME EASYEDIT TESTS FAILED")
        print("Check the detailed test results above for specific failures.")

if __name__ == "__main__":
    main()