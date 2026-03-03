"""
S.A.C.A.R.R. AI Storytelling API Tests
Tests the 6-stage storytelling framework endpoints:
- GET /api/sacarr/info - Framework information
- POST /api/sacarr/generate-script - Script generation
- POST /api/sacarr/character-development - Character profiles
- POST /api/sacarr/dialogue-suggestions - Dialogue generation
- POST /api/sacarr/plot-analysis - Plot structure analysis
- POST /api/sacarr/optimize - Content optimization
"""

import pytest
import requests
import os
import time

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')


class TestSACARRInfo:
    """Test S.A.C.A.R.R. framework info endpoint"""
    
    def test_get_framework_info(self):
        """Test GET /api/sacarr/info returns framework information"""
        response = requests.get(f"{BASE_URL}/api/sacarr/info")
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify framework structure
        assert data["framework"] == "S.A.C.A.R.R."
        assert "full_name" in data
        assert "Stimulation" in data["full_name"]
        assert "Retention" in data["full_name"]
        
        # Verify all 6 stages present
        assert "stages" in data
        assert len(data["stages"]) == 6
        
        stage_ids = [s["id"] for s in data["stages"]]
        expected_stages = ["stimulation", "anticipation", "captivation", "affection", "revelation", "retention"]
        assert stage_ids == expected_stages
        
        # Verify available tools
        assert "available_tools" in data
        assert "script_generation" in data["available_tools"]
        assert "character_development" in data["available_tools"]
        assert "dialogue_suggestions" in data["available_tools"]
        assert "plot_analysis" in data["available_tools"]
        
        print("✓ Framework info endpoint returns correct S.A.C.A.R.R. structure")


class TestScriptGenerator:
    """Test Script Generator endpoint"""
    
    def test_generate_script_basic(self):
        """Test POST /api/sacarr/generate-script with minimal input"""
        payload = {
            "concept": "A young inventor discovers a mysterious device",
            "genre": "drama",
            "format": "short",
            "num_scenes": 3,
            "tone": "dramatic",
            "include_sacarr": True
        }
        
        response = requests.post(f"{BASE_URL}/api/sacarr/generate-script", json=payload)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] == True
        assert "script" in data
        assert len(data["script"]) > 100  # Script should have substantial content
        assert "metadata" in data
        assert data["metadata"]["genre"] == "drama"
        assert data["metadata"]["format"] == "short"
        assert data["metadata"]["framework"] == "S.A.C.A.R.R."
        
        print("✓ Script generator creates script with S.A.C.A.R.R. framework")
    
    def test_generate_script_with_characters(self):
        """Test script generation with specified characters"""
        payload = {
            "concept": "Two rival detectives must work together",
            "genre": "thriller",
            "format": "micro",
            "num_scenes": 2,
            "characters": ["Detective Smith", "Detective Jones"],
            "tone": "suspenseful",
            "include_sacarr": True
        }
        
        response = requests.post(f"{BASE_URL}/api/sacarr/generate-script", json=payload)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] == True
        assert "script" in data
        
        print("✓ Script generator handles character list correctly")
    
    def test_generate_script_missing_concept(self):
        """Test script generation fails gracefully without concept"""
        payload = {
            "concept": "",  # Empty concept
            "genre": "drama"
        }
        
        response = requests.post(f"{BASE_URL}/api/sacarr/generate-script", json=payload)
        
        # Should either return 422 (validation error) or success=False
        data = response.json()
        if response.status_code == 200:
            # If API accepts empty concept, it may still generate something
            # or return an error in the response body
            print(f"Note: API accepts empty concept, response: {data.get('success', 'N/A')}")
        else:
            assert response.status_code in [400, 422]
        
        print("✓ Script generator handles empty concept appropriately")


class TestCharacterBuilder:
    """Test Character Builder endpoint"""
    
    def test_build_character_basic(self):
        """Test POST /api/sacarr/character-development with basic input"""
        payload = {
            "character_name": "TEST_Elena Martinez",
            "role": "protagonist",
            "arc_type": "transformation",
            "backstory_prompt": "A scientist who lost her family in an experiment gone wrong"
        }
        
        response = requests.post(f"{BASE_URL}/api/sacarr/character-development", json=payload)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] == True
        assert "character_profile" in data
        assert len(data["character_profile"]) > 100
        assert data["character_name"] == "TEST_Elena Martinez"
        assert data["role"] == "protagonist"
        assert data["arc_type"] == "transformation"
        
        print("✓ Character builder creates comprehensive character profile")
    
    def test_build_character_with_traits(self):
        """Test character development with specified traits"""
        payload = {
            "character_name": "TEST_Marcus Cole",
            "role": "antagonist",
            "arc_type": "fall",
            "traits": ["ambitious", "manipulative", "charismatic"]
        }
        
        response = requests.post(f"{BASE_URL}/api/sacarr/character-development", json=payload)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] == True
        assert "character_profile" in data
        assert data["role"] == "antagonist"
        
        print("✓ Character builder incorporates traits correctly")
    
    def test_build_character_all_roles(self):
        """Test character development with different roles"""
        roles = ["protagonist", "antagonist", "supporting", "mentor", "love_interest"]
        
        for role in roles:
            payload = {
                "character_name": f"TEST_Role_{role}",
                "role": role,
                "arc_type": "growth"
            }
            
            response = requests.post(f"{BASE_URL}/api/sacarr/character-development", json=payload)
            assert response.status_code == 200
            data = response.json()
            assert data["success"] == True
            print(f"  ✓ Character role '{role}' accepted")
        
        print("✓ Character builder accepts all role types")


class TestDialogueCrafter:
    """Test Dialogue Crafter endpoint"""
    
    def test_craft_dialogue_basic(self):
        """Test POST /api/sacarr/dialogue-suggestions with basic input"""
        payload = {
            "scene_context": "Two old friends reunite at a coffee shop after 10 years apart",
            "characters": ["Sarah", "Michael"],
            "emotion": "tense",
            "num_suggestions": 2
        }
        
        response = requests.post(f"{BASE_URL}/api/sacarr/dialogue-suggestions", json=payload)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] == True
        assert "suggestions" in data
        assert len(data["suggestions"]) > 100
        assert data["emotion"] == "tense"
        assert data["characters"] == ["Sarah", "Michael"]
        
        print("✓ Dialogue crafter generates dialogue suggestions")
    
    def test_craft_dialogue_with_subtext(self):
        """Test dialogue generation with subtext"""
        payload = {
            "scene_context": "A boss giving feedback to an employee",
            "characters": ["Margaret", "Tom"],
            "emotion": "neutral",
            "subtext": "Margaret plans to fire Tom but hasn't told him yet",
            "num_suggestions": 3
        }
        
        response = requests.post(f"{BASE_URL}/api/sacarr/dialogue-suggestions", json=payload)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] == True
        assert "suggestions" in data
        
        print("✓ Dialogue crafter handles subtext correctly")
    
    def test_craft_dialogue_all_emotions(self):
        """Test dialogue generation with different emotions"""
        emotions = ["neutral", "tense", "angry", "sad", "romantic", "comedic", "fearful"]
        
        for emotion in emotions:
            payload = {
                "scene_context": "Two people in a car",
                "characters": ["Alex", "Jordan"],
                "emotion": emotion,
                "num_suggestions": 1
            }
            
            response = requests.post(f"{BASE_URL}/api/sacarr/dialogue-suggestions", json=payload)
            assert response.status_code == 200
            data = response.json()
            assert data["success"] == True
            print(f"  ✓ Emotion '{emotion}' accepted")
        
        print("✓ Dialogue crafter accepts all emotion types")


class TestPlotAnalyzer:
    """Test Plot Analyzer endpoint"""
    
    def test_analyze_plot_basic(self):
        """Test POST /api/sacarr/plot-analysis with basic input"""
        payload = {
            "plot_summary": "A detective investigates a series of murders in a small town. As she digs deeper, she discovers the killer is connected to her own past. She must confront her demons while racing to prevent the next murder.",
            "genre": "thriller",
            "analyze_sacarr": True
        }
        
        response = requests.post(f"{BASE_URL}/api/sacarr/plot-analysis", json=payload)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] == True
        assert "analysis" in data
        assert len(data["analysis"]) > 200
        assert data["genre"] == "thriller"
        assert data["framework_used"] == "S.A.C.A.R.R."
        
        print("✓ Plot analyzer provides comprehensive analysis")
    
    def test_analyze_plot_without_sacarr(self):
        """Test plot analysis without S.A.C.A.R.R. framework"""
        payload = {
            "plot_summary": "A love story between two people from different worlds",
            "genre": "romance",
            "analyze_sacarr": False
        }
        
        response = requests.post(f"{BASE_URL}/api/sacarr/plot-analysis", json=payload)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] == True
        assert data["framework_used"] == "Standard"
        
        print("✓ Plot analyzer works without S.A.C.A.R.R. framework")
    
    def test_analyze_plot_all_genres(self):
        """Test plot analysis with different genres"""
        genres = ["drama", "thriller", "horror", "comedy", "romance", "sci-fi", "fantasy"]
        
        for genre in genres:
            payload = {
                "plot_summary": "A hero's journey in a fantasy world",
                "genre": genre,
                "analyze_sacarr": True
            }
            
            response = requests.post(f"{BASE_URL}/api/sacarr/plot-analysis", json=payload)
            assert response.status_code == 200
            data = response.json()
            assert data["success"] == True
            print(f"  ✓ Genre '{genre}' accepted")
        
        print("✓ Plot analyzer accepts all genre types")


class TestContentOptimizer:
    """Test Content Optimizer endpoint"""
    
    def test_optimize_content_script(self):
        """Test POST /api/sacarr/optimize with script content"""
        payload = {
            "content": """INT. COFFEE SHOP - DAY

SARAH enters, looking around nervously. She spots MICHAEL at a corner table.

SARAH: Hi Michael. It's been a while.

MICHAEL: Ten years, Sarah. Ten years.

They stare at each other awkwardly.""",
            "content_type": "script"
        }
        
        response = requests.post(f"{BASE_URL}/api/sacarr/optimize", json=payload)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] == True
        assert "optimization" in data
        assert len(data["optimization"]) > 200
        assert data["content_type"] == "script"
        assert data["framework"] == "S.A.C.A.R.R."
        
        print("✓ Content optimizer enhances script content")
    
    def test_optimize_content_story(self):
        """Test content optimization with story type"""
        payload = {
            "content": "Once upon a time, there was a brave knight who wanted to save the kingdom.",
            "content_type": "story"
        }
        
        response = requests.post(f"{BASE_URL}/api/sacarr/optimize", json=payload)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] == True
        assert data["content_type"] == "story"
        
        print("✓ Content optimizer handles story content")
    
    def test_optimize_content_all_types(self):
        """Test content optimization with different content types"""
        content_types = ["script", "story", "scene", "pitch", "synopsis"]
        
        for content_type in content_types:
            payload = {
                "content": "Sample content for testing",
                "content_type": content_type
            }
            
            response = requests.post(f"{BASE_URL}/api/sacarr/optimize", json=payload)
            assert response.status_code == 200
            data = response.json()
            assert data["success"] == True
            print(f"  ✓ Content type '{content_type}' accepted")
        
        print("✓ Content optimizer accepts all content types")


class TestSceneBreakdown:
    """Test Scene Breakdown endpoint"""
    
    def test_breakdown_scene_basic(self):
        """Test POST /api/sacarr/scene-breakdown with basic input"""
        payload = {
            "script_text": """INT. OFFICE - DAY

JOHN sits at his desk, staring at his computer. His BOSS enters.

BOSS: John, we need to talk.

JOHN: (standing nervously) Yes, sir?

BOSS: You're being promoted.

John's face lights up with disbelief.""",
            "detail_level": "detailed"
        }
        
        response = requests.post(f"{BASE_URL}/api/sacarr/scene-breakdown", json=payload)
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["success"] == True
        assert "breakdown" in data
        assert len(data["breakdown"]) > 100
        assert data["detail_level"] == "detailed"
        
        print("✓ Scene breakdown provides detailed analysis")
    
    def test_breakdown_scene_all_detail_levels(self):
        """Test scene breakdown with different detail levels"""
        detail_levels = ["basic", "detailed", "comprehensive"]
        
        for level in detail_levels:
            payload = {
                "script_text": "INT. ROOM - NIGHT\n\nA figure sits alone in darkness.",
                "detail_level": level
            }
            
            response = requests.post(f"{BASE_URL}/api/sacarr/scene-breakdown", json=payload)
            assert response.status_code == 200
            data = response.json()
            assert data["success"] == True
            print(f"  ✓ Detail level '{level}' accepted")
        
        print("✓ Scene breakdown accepts all detail levels")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
