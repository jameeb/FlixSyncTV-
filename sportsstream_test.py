#!/usr/bin/env python3
"""
SportsStream Backend API Testing
Tests all SportsStream API endpoints for legal sports streaming
"""

import requests
import json

# Backend URL from frontend/.env
BACKEND_URL = "https://blender-pipeline.preview.emergentagent.com/api"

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

def test_sportsstream_streams():
    """Test GET /api/sportsstream/streams - All sports"""
    print_section("SPORTSSTREAM - STREAMS TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/sportsstream/streams",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["streams", "total_streams", "sources", "filter"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("SportsStream Streams", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check streams structure
            streams = data.get("streams", {})
            expected_sources = ["pluto_tv", "youtube", "twitch"]
            has_all_sources = all(source in streams for source in expected_sources)
            
            if not has_all_sources:
                print_result("SportsStream Streams", False, f"Missing sources. Got: {list(streams.keys())}")
                return False
            
            # Check if we have streams
            total_streams = data.get("total_streams", 0)
            if total_streams == 0:
                print_result("SportsStream Streams", False, "No streams returned")
                return False
            
            # Check sources list
            sources = data.get("sources", [])
            if sources != expected_sources:
                print_result("SportsStream Streams", False, f"Incorrect sources. Expected: {expected_sources}, Got: {sources}")
                return False
            
            # Check filter
            filter_value = data.get("filter")
            if filter_value != "all":
                print_result("SportsStream Streams", False, f"Expected filter 'all', got: {filter_value}")
                return False
            
            print_result("SportsStream Streams", True, 
                f"Total streams: {total_streams}, Sources: {len(sources)}, Filter: {filter_value}")
            
            # Print sample streams
            pluto_count = len(streams.get("pluto_tv", []))
            youtube_count = len(streams.get("youtube", []))
            twitch_count = len(streams.get("twitch", []))
            print(f"    Pluto TV: {pluto_count}, YouTube: {youtube_count}, Twitch: {twitch_count}")
            
            return True
        else:
            print_result("SportsStream Streams", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("SportsStream Streams", False, f"Exception: {str(e)}")
        return False

def test_sportsstream_streams_filtered():
    """Test GET /api/sportsstream/streams with sport filter"""
    print_section("SPORTSSTREAM - FILTERED STREAMS TEST")
    
    try:
        # Test with NFL filter
        response = requests.get(
            f"{BACKEND_URL}/sportsstream/streams?sport=NFL",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["streams", "total_streams", "sources", "filter"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("SportsStream Filtered Streams", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check filter value
            filter_value = data.get("filter")
            if filter_value != "NFL":
                print_result("SportsStream Filtered Streams", False, f"Expected filter 'NFL', got: {filter_value}")
                return False
            
            # Check streams structure
            streams = data.get("streams", {})
            expected_sources = ["pluto_tv", "youtube", "twitch"]
            has_all_sources = all(source in streams for source in expected_sources)
            
            if not has_all_sources:
                print_result("SportsStream Filtered Streams", False, f"Missing sources. Got: {list(streams.keys())}")
                return False
            
            total_streams = data.get("total_streams", 0)
            
            print_result("SportsStream Filtered Streams", True, 
                f"NFL streams: {total_streams}, Filter: {filter_value}")
            
            return True
        else:
            print_result("SportsStream Filtered Streams", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("SportsStream Filtered Streams", False, f"Exception: {str(e)}")
        return False

def test_sportsstream_categories():
    """Test GET /api/sportsstream/categories"""
    print_section("SPORTSSTREAM - CATEGORIES TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/sportsstream/categories",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["categories", "total_count"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("SportsStream Categories", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check categories
            categories = data.get("categories", [])
            total_count = data.get("total_count", 0)
            
            if not isinstance(categories, list):
                print_result("SportsStream Categories", False, f"Categories should be a list, got: {type(categories)}")
                return False
            
            if len(categories) != total_count:
                print_result("SportsStream Categories", False, f"Count mismatch. Categories: {len(categories)}, total_count: {total_count}")
                return False
            
            if total_count == 0:
                print_result("SportsStream Categories", False, "No categories returned")
                return False
            
            print_result("SportsStream Categories", True, 
                f"Categories: {total_count}, List: {categories}")
            
            return True
        else:
            print_result("SportsStream Categories", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("SportsStream Categories", False, f"Exception: {str(e)}")
        return False

def test_sportsstream_public_domain():
    """Test GET /api/sportsstream/public-domain"""
    print_section("SPORTSSTREAM - PUBLIC DOMAIN TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/sportsstream/public-domain",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["sources", "total_count", "note"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("SportsStream Public Domain", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check sources
            sources = data.get("sources", [])
            total_count = data.get("total_count", 0)
            note = data.get("note", "")
            
            if not isinstance(sources, list):
                print_result("SportsStream Public Domain", False, f"Sources should be a list, got: {type(sources)}")
                return False
            
            if len(sources) != total_count:
                print_result("SportsStream Public Domain", False, f"Count mismatch. Sources: {len(sources)}, total_count: {total_count}")
                return False
            
            if total_count == 0:
                print_result("SportsStream Public Domain", False, "No public domain sources returned")
                return False
            
            # Check note content
            if "public domain" not in note.lower():
                print_result("SportsStream Public Domain", False, f"Note should mention public domain. Got: {note}")
                return False
            
            # Check source structure (if sources exist)
            if sources:
                first_source = sources[0]
                expected_source_fields = ["id", "name", "description", "type", "url", "content_type"]
                has_source_fields = all(field in first_source for field in expected_source_fields)
                
                if not has_source_fields:
                    print_result("SportsStream Public Domain", False, f"Missing source fields. Got: {list(first_source.keys())}")
                    return False
            
            print_result("SportsStream Public Domain", True, 
                f"Sources: {total_count}, Note: {note[:50]}...")
            
            # Print source names
            source_names = [s.get("name", "Unknown") for s in sources]
            print(f"    Sources: {', '.join(source_names)}")
            
            return True
        else:
            print_result("SportsStream Public Domain", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("SportsStream Public Domain", False, f"Exception: {str(e)}")
        return False

def test_sportsstream_info():
    """Test GET /api/sportsstream/info"""
    print_section("SPORTSSTREAM - INFO TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/sportsstream/info",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check required fields
            required_fields = ["platform", "description", "sources", "content_policy", "features"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("SportsStream Info", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check platform name
            platform = data.get("platform")
            if platform != "SportsStream":
                print_result("SportsStream Info", False, f"Expected platform 'SportsStream', got: {platform}")
                return False
            
            # Check sources structure
            sources = data.get("sources", {})
            expected_source_keys = ["pluto_tv", "youtube", "twitch", "public_domain"]
            has_all_source_keys = all(key in sources for key in expected_source_keys)
            
            if not has_all_source_keys:
                print_result("SportsStream Info", False, f"Missing source keys. Expected: {expected_source_keys}, Got: {list(sources.keys())}")
                return False
            
            # Check each source has description and examples
            for source_key, source_info in sources.items():
                if not isinstance(source_info, dict):
                    print_result("SportsStream Info", False, f"Source {source_key} should be a dict, got: {type(source_info)}")
                    return False
                
                if "description" not in source_info or "examples" not in source_info:
                    print_result("SportsStream Info", False, f"Source {source_key} missing description or examples")
                    return False
            
            # Check content policy
            content_policy = data.get("content_policy", "")
            if "legal" not in content_policy.lower():
                print_result("SportsStream Info", False, f"Content policy should mention legal content. Got: {content_policy}")
                return False
            
            # Check features
            features = data.get("features", [])
            if not isinstance(features, list) or len(features) == 0:
                print_result("SportsStream Info", False, f"Features should be a non-empty list, got: {features}")
                return False
            
            print_result("SportsStream Info", True, 
                f"Platform: {platform}, Sources: {len(sources)}, Features: {len(features)}")
            
            print(f"    Content Policy: {content_policy[:50]}...")
            print(f"    Features: {', '.join(features[:2])}...")
            
            return True
        else:
            print_result("SportsStream Info", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("SportsStream Info", False, f"Exception: {str(e)}")
        return False

def main():
    """Run SportsStream API tests"""
    print_section("SPORTSSTREAM BACKEND API TESTING")
    print(f"Testing backend at: {BACKEND_URL}")
    
    results = []
    
    # Test all streams endpoint
    results.append(test_sportsstream_streams())
    
    # Test filtered streams endpoint
    results.append(test_sportsstream_streams_filtered())
    
    # Test categories endpoint
    results.append(test_sportsstream_categories())
    
    # Test public domain endpoint
    results.append(test_sportsstream_public_domain())
    
    # Test info endpoint
    results.append(test_sportsstream_info())
    
    # Print final summary
    print_section("SPORTSSTREAM TEST SUMMARY")
    total_tests = len(results)
    passed_tests = sum(results)
    
    print(f"Total SportsStream tests: {total_tests}")
    print(f"Passed: {passed_tests}")
    print(f"Failed: {total_tests - passed_tests}")
    
    if all(results):
        print("\n🎉 ALL SPORTSSTREAM TESTS PASSED!")
        return True
    else:
        print(f"\n❌ {total_tests - passed_tests} SportsStream tests failed")
        return False

if __name__ == "__main__":
    main()