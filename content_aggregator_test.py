#!/usr/bin/env python3
"""
Content Aggregator API Testing - Comprehensive Test Suite
Tests all 11 Content Aggregator API endpoints with real-time Pluto TV integration
"""

import requests
import json
import os
from datetime import datetime

# Backend URL from frontend/.env
BACKEND_URL = "https://blender-pipeline.preview.emergentagent.com/api"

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

def test_content_aggregator_pluto_tv_channels():
    """Test GET /api/content-aggregator/pluto-tv/channels"""
    print_section("CONTENT AGGREGATOR - PLUTO TV CHANNELS TEST")
    
    results = []
    
    # Test 1: Get all channels without filters
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/pluto-tv/channels",
            timeout=30  # Longer timeout for API call
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["success", "source", "total_channels", "cache_age_minutes", "channels"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields and data.get("success"):
                channels = data.get("channels", [])
                if channels:
                    # Check first channel structure
                    first_channel = channels[0]
                    channel_fields = ["id", "name", "description", "category", "thumbnail", "stream_url"]
                    has_channel_fields = all(field in first_channel for field in channel_fields)
                    
                    if has_channel_fields:
                        print_result("Pluto TV Channels - All", True, 
                            f"Total: {data.get('total_channels')}, Cache age: {data.get('cache_age_minutes')}min")
                        
                        # Check for current/next program info
                        if first_channel.get("current_program"):
                            print(f"    Current program: {first_channel['current_program'].get('title', 'N/A')}")
                        if first_channel.get("next_program"):
                            print(f"    Next program: {first_channel['next_program'].get('title', 'N/A')}")
                        
                        results.append(True)
                    else:
                        print_result("Pluto TV Channels - All", False, f"Missing channel fields: {list(first_channel.keys())}")
                        results.append(False)
                else:
                    print_result("Pluto TV Channels - All", False, "No channels returned")
                    results.append(False)
            else:
                print_result("Pluto TV Channels - All", False, f"Missing fields or success=false: {list(data.keys())}")
                results.append(False)
        else:
            print_result("Pluto TV Channels - All", False, f"Status: {response.status_code}, Response: {response.text[:200]}")
            results.append(False)
    except Exception as e:
        print_result("Pluto TV Channels - All", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 2: Get channels with category filter
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/pluto-tv/channels",
            params={"category": "Movies"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                print_result("Pluto TV Channels - Movies Filter", True, 
                    f"Filtered channels: {data.get('total_channels')}")
                results.append(True)
            else:
                print_result("Pluto TV Channels - Movies Filter", False, "Success=false")
                results.append(False)
        else:
            print_result("Pluto TV Channels - Movies Filter", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Pluto TV Channels - Movies Filter", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 3: Force refresh cache
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/pluto-tv/channels",
            params={"force_refresh": "true"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                print_result("Pluto TV Channels - Force Refresh", True, 
                    f"Refreshed channels: {data.get('total_channels')}")
                results.append(True)
            else:
                print_result("Pluto TV Channels - Force Refresh", False, "Success=false")
                results.append(False)
        else:
            print_result("Pluto TV Channels - Force Refresh", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Pluto TV Channels - Force Refresh", False, f"Exception: {str(e)}")
        results.append(False)
    
    return all(results)

def test_content_aggregator_pluto_tv_categories():
    """Test GET /api/content-aggregator/pluto-tv/categories"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/pluto-tv/categories",
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["success", "source", "categories", "total_categories"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields and data.get("success"):
                categories = data.get("categories", [])
                if isinstance(categories, list) and len(categories) > 0:
                    print_result("Pluto TV Categories", True, 
                        f"Categories: {len(categories)} ({', '.join(categories[:3])}...)")
                    return True
                else:
                    print_result("Pluto TV Categories", False, "No categories returned")
                    return False
            else:
                print_result("Pluto TV Categories", False, f"Missing fields: {list(data.keys())}")
                return False
        else:
            print_result("Pluto TV Categories", False, f"Status: {response.status_code}")
            return False
    except Exception as e:
        print_result("Pluto TV Categories", False, f"Exception: {str(e)}")
        return False

def test_content_aggregator_content():
    """Test GET /api/content-aggregator/content"""
    print_section("CONTENT AGGREGATOR - AGGREGATED CONTENT TEST")
    
    results = []
    
    # Test 1: Get all content
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/content",
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            
            required_fields = ["success", "content", "total_items", "sources", "filters"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields and data.get("success"):
                content = data.get("content", [])
                sources = data.get("sources", [])
                print_result("Aggregated Content - All", True, 
                    f"Items: {data.get('total_items')}, Sources: {len(sources)}")
                print(f"    Sources: {', '.join(sources)}")
                results.append(True)
            else:
                print_result("Aggregated Content - All", False, f"Missing fields: {list(data.keys())}")
                results.append(False)
        else:
            print_result("Aggregated Content - All", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Aggregated Content - All", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 2: Filter by content_type=live_tv
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/content",
            params={"content_type": "live_tv"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                print_result("Aggregated Content - Live TV", True, 
                    f"Live TV items: {data.get('total_items')}")
                results.append(True)
            else:
                print_result("Aggregated Content - Live TV", False, "Success=false")
                results.append(False)
        else:
            print_result("Aggregated Content - Live TV", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Aggregated Content - Live TV", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 3: Filter by content_type=movies
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/content",
            params={"content_type": "movies"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                print_result("Aggregated Content - Movies", True, 
                    f"Movie items: {data.get('total_items')}")
                results.append(True)
            else:
                print_result("Aggregated Content - Movies", False, "Success=false")
                results.append(False)
        else:
            print_result("Aggregated Content - Movies", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Aggregated Content - Movies", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 4: Filter by source=Pluto TV
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/content",
            params={"source": "Pluto TV"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                print_result("Aggregated Content - Pluto TV Source", True, 
                    f"Pluto TV items: {data.get('total_items')}")
                results.append(True)
            else:
                print_result("Aggregated Content - Pluto TV Source", False, "Success=false")
                results.append(False)
        else:
            print_result("Aggregated Content - Pluto TV Source", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Aggregated Content - Pluto TV Source", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 5: Exclude Pluto TV
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/content",
            params={"include_pluto": "false"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                print_result("Aggregated Content - Exclude Pluto", True, 
                    f"Non-Pluto items: {data.get('total_items')}")
                results.append(True)
            else:
                print_result("Aggregated Content - Exclude Pluto", False, "Success=false")
                results.append(False)
        else:
            print_result("Aggregated Content - Exclude Pluto", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Aggregated Content - Exclude Pluto", False, f"Exception: {str(e)}")
        results.append(False)
    
    return all(results)

def test_content_aggregator_public_domain():
    """Test GET /api/content-aggregator/public-domain/movies"""
    print_section("CONTENT AGGREGATOR - PUBLIC DOMAIN MOVIES TEST")
    
    results = []
    
    # Test different era filters
    eras = ["all", "pre_1927", "1928_1963"]
    
    for era in eras:
        try:
            response = requests.get(
                f"{BACKEND_URL}/content-aggregator/public-domain/movies",
                params={"era": era},
                timeout=15
            )
            
            if response.status_code == 200:
                data = response.json()
                
                required_fields = ["success", "source", "era_filter", "movies", "total_movies"]
                has_all_fields = all(field in data for field in required_fields)
                
                if has_all_fields and data.get("success"):
                    movies = data.get("movies", [])
                    print_result(f"Public Domain Movies - {era}", True, 
                        f"Movies: {len(movies)}, Era: {data.get('era_filter')}")
                    results.append(True)
                else:
                    print_result(f"Public Domain Movies - {era}", False, f"Missing fields: {list(data.keys())}")
                    results.append(False)
            else:
                print_result(f"Public Domain Movies - {era}", False, f"Status: {response.status_code}")
                results.append(False)
        except Exception as e:
            print_result(f"Public Domain Movies - {era}", False, f"Exception: {str(e)}")
            results.append(False)
    
    return all(results)

def test_content_aggregator_old_tv_shows():
    """Test GET /api/content-aggregator/old-tv-shows"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/old-tv-shows",
            timeout=15
        )
        
        if response.status_code == 200:
            data = response.json()
            
            required_fields = ["success", "tv_shows", "total_shows", "era"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields and data.get("success"):
                shows = data.get("tv_shows", [])
                print_result("Old TV Shows", True, 
                    f"Shows: {len(shows)}, Era: {data.get('era')}")
                return True
            else:
                print_result("Old TV Shows", False, f"Missing fields: {list(data.keys())}")
                return False
        else:
            print_result("Old TV Shows", False, f"Status: {response.status_code}")
            return False
    except Exception as e:
        print_result("Old TV Shows", False, f"Exception: {str(e)}")
        return False

def test_content_aggregator_modern_free():
    """Test GET /api/content-aggregator/modern-free"""
    print_section("CONTENT AGGREGATOR - MODERN FREE CONTENT TEST")
    
    results = []
    
    # Test 1: Include Pluto TV real-time
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/modern-free",
            params={"include_pluto_realtime": "true"},
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            
            required_fields = ["success", "content", "total_items"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields and data.get("success"):
                content = data.get("content", [])
                print_result("Modern Free - Include Pluto", True, 
                    f"Items: {len(content)}")
                results.append(True)
            else:
                print_result("Modern Free - Include Pluto", False, f"Missing fields: {list(data.keys())}")
                results.append(False)
        else:
            print_result("Modern Free - Include Pluto", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Modern Free - Include Pluto", False, f"Exception: {str(e)}")
        results.append(False)
    
    # Test 2: Exclude Pluto TV real-time
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/modern-free",
            params={"include_pluto_realtime": "false"},
            timeout=15
        )
        
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                content = data.get("content", [])
                print_result("Modern Free - Exclude Pluto", True, 
                    f"Items: {len(content)}")
                results.append(True)
            else:
                print_result("Modern Free - Exclude Pluto", False, "Success=false")
                results.append(False)
        else:
            print_result("Modern Free - Exclude Pluto", False, f"Status: {response.status_code}")
            results.append(False)
    except Exception as e:
        print_result("Modern Free - Exclude Pluto", False, f"Exception: {str(e)}")
        results.append(False)
    
    return all(results)

def test_content_aggregator_refresh_cache():
    """Test POST /api/content-aggregator/refresh-cache"""
    
    try:
        response = requests.post(
            f"{BACKEND_URL}/content-aggregator/refresh-cache",
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            
            required_fields = ["success", "message", "channels_cached", "cached_at"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields and data.get("success"):
                print_result("Refresh Cache", True, 
                    f"Cached: {data.get('channels_cached')} channels at {data.get('cached_at')}")
                return True
            else:
                print_result("Refresh Cache", False, f"Missing fields: {list(data.keys())}")
                return False
        else:
            print_result("Refresh Cache", False, f"Status: {response.status_code}")
            return False
    except Exception as e:
        print_result("Refresh Cache", False, f"Exception: {str(e)}")
        return False

def test_content_aggregator_stats():
    """Test GET /api/content-aggregator/stats"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/stats",
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            
            required_fields = ["success", "stats"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields and data.get("success"):
                stats = data.get("stats", {})
                pluto_count = stats.get("pluto_tv_channels_live", "N/A")
                print_result("Content Stats", True, 
                    f"Pluto TV channels: {pluto_count}")
                
                # Print additional stats if available
                for key, value in stats.items():
                    if key != "pluto_tv_channels_live":
                        print(f"    {key}: {value}")
                
                return True
            else:
                print_result("Content Stats", False, f"Missing fields: {list(data.keys())}")
                return False
        else:
            print_result("Content Stats", False, f"Status: {response.status_code}")
            return False
    except Exception as e:
        print_result("Content Stats", False, f"Exception: {str(e)}")
        return False

def test_content_aggregator_sources():
    """Test GET /api/content-aggregator/sources"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/sources",
            timeout=15
        )
        
        if response.status_code == 200:
            data = response.json()
            
            required_fields = ["success", "sources", "total_sources"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields and data.get("success"):
                sources = data.get("sources", [])
                print_result("Content Sources", True, 
                    f"Sources: {len(sources)}")
                
                # Print source names if available
                if isinstance(sources, list) and sources:
                    source_names = [s.get('name', 'Unknown') if isinstance(s, dict) else str(s) for s in sources[:3]]
                    print(f"    Examples: {', '.join(source_names)}...")
                
                return True
            else:
                print_result("Content Sources", False, f"Missing fields: {list(data.keys())}")
                return False
        else:
            print_result("Content Sources", False, f"Status: {response.status_code}")
            return False
    except Exception as e:
        print_result("Content Sources", False, f"Exception: {str(e)}")
        return False

def test_content_aggregator_verify_copyright():
    """Test GET /api/content-aggregator/verify-copyright/{year}"""
    print_section("CONTENT AGGREGATOR - COPYRIGHT VERIFICATION TEST")
    
    results = []
    
    # Test different years
    test_cases = [
        (1925, "Some Old Film"),
        (1950, "Classic Movie"),
        (1970, "Modern Film")
    ]
    
    for year, title in test_cases:
        try:
            response = requests.get(
                f"{BACKEND_URL}/content-aggregator/verify-copyright/{year}",
                params={"title": title},
                timeout=15
            )
            
            if response.status_code == 200:
                data = response.json()
                
                required_fields = ["success", "copyright_status", "disclaimer"]
                has_all_fields = all(field in data for field in required_fields)
                
                if has_all_fields and data.get("success"):
                    status = data.get("copyright_status", {})
                    print_result(f"Copyright Verify - {year}", True, 
                        f"Title: {title}, Status: {status.get('likely_public_domain', 'N/A')}")
                    results.append(True)
                else:
                    print_result(f"Copyright Verify - {year}", False, f"Missing fields: {list(data.keys())}")
                    results.append(False)
            else:
                print_result(f"Copyright Verify - {year}", False, f"Status: {response.status_code}")
                results.append(False)
        except Exception as e:
            print_result(f"Copyright Verify - {year}", False, f"Exception: {str(e)}")
            results.append(False)
    
    return all(results)

def test_content_aggregator_info():
    """Test GET /api/content-aggregator/info"""
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/content-aggregator/info",
            timeout=15
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check for key fields
            required_fields = ["platform", "description", "sources", "content_types", "features"]
            has_all_fields = all(field in data for field in required_fields)
            
            if has_all_fields:
                sources = data.get("sources", {})
                features = data.get("features", [])
                content_types = data.get("content_types", {})
                
                print_result("Platform Info", True, 
                    f"Sources: {len(sources)}, Features: {len(features)}, Content Types: {len(content_types)}")
                
                # Print platform details
                print(f"    Platform: {data.get('platform')}")
                print(f"    Description: {data.get('description', '')[:100]}...")
                
                return True
            else:
                print_result("Platform Info", False, f"Missing fields: {list(data.keys())}")
                return False
        else:
            print_result("Platform Info", False, f"Status: {response.status_code}")
            return False
    except Exception as e:
        print_result("Platform Info", False, f"Exception: {str(e)}")
        return False

def test_content_aggregator_api():
    """Test all Content Aggregator API endpoints"""
    print_section("CONTENT AGGREGATOR API - COMPREHENSIVE TEST SUITE")
    print("Testing all 11 Content Aggregator endpoints with real-time Pluto TV integration")
    
    results = []
    
    # Test all 11 endpoints as requested in review
    print("\n1. Testing Pluto TV Channels endpoint...")
    results.append(test_content_aggregator_pluto_tv_channels())
    
    print("\n2. Testing Pluto TV Categories endpoint...")
    results.append(test_content_aggregator_pluto_tv_categories())
    
    print("\n3. Testing Aggregated Content endpoint...")
    results.append(test_content_aggregator_content())
    
    print("\n4. Testing Public Domain Movies endpoint...")
    results.append(test_content_aggregator_public_domain())
    
    print("\n5. Testing Old TV Shows endpoint...")
    results.append(test_content_aggregator_old_tv_shows())
    
    print("\n6. Testing Modern Free Content endpoint...")
    results.append(test_content_aggregator_modern_free())
    
    print("\n7. Testing Cache Refresh endpoint...")
    results.append(test_content_aggregator_refresh_cache())
    
    print("\n8. Testing Content Stats endpoint...")
    results.append(test_content_aggregator_stats())
    
    print("\n9. Testing Content Sources endpoint...")
    results.append(test_content_aggregator_sources())
    
    print("\n10. Testing Copyright Verification endpoint...")
    results.append(test_content_aggregator_verify_copyright())
    
    print("\n11. Testing Platform Info endpoint...")
    results.append(test_content_aggregator_info())
    
    return all(results)

def main():
    """Run Content Aggregator API tests"""
    print_section("CONTENT AGGREGATOR API TESTING - COMPREHENSIVE SUITE")
    print(f"Testing backend at: {BACKEND_URL}")
    print(f"Test credentials: {TEST_EMAIL}")
    print("Testing real-time Pluto TV API integration with caching")
    
    all_results = []
    
    # Test authentication first (optional for most endpoints)
    auth_success = test_authentication()
    all_results.append(auth_success)
    
    # Test Content Aggregator API (all 11 endpoints)
    content_aggregator_success = test_content_aggregator_api()
    all_results.append(content_aggregator_success)
    
    # Final summary
    print_section("FINAL RESULTS SUMMARY")
    total_tests = len(all_results)
    passed_tests = sum(all_results)
    
    print(f"Total test suites: {total_tests}")
    print(f"Passed: {passed_tests}")
    print(f"Failed: {total_tests - passed_tests}")
    print(f"Success rate: {(passed_tests/total_tests)*100:.1f}%")
    
    if content_aggregator_success:
        print("\n🎉 CONTENT AGGREGATOR API TESTS PASSED!")
        print("✅ All 11 endpoints working correctly")
        print("✅ Real-time Pluto TV integration functional")
        print("✅ Caching mechanism working")
        print("✅ Response structures validated")
        return True
    else:
        print("\n⚠️  Some Content Aggregator tests failed - check logs above")
        return False


if __name__ == "__main__":
    main()