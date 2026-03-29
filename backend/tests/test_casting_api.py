"""
FlixSyncTV — Perfect Casting System API Tests
==============================================

Tests for the 220 AI avatar casting system with:
- Avatar database (220 avatars across 8 categories)
- Archetype-based matching
- Evolution memory (GenSim)
- Crowd system (6 templates)
- Budget-aware casting

Expected avatar distribution:
- 50 actors (ACTOR001-050)
- 50 actresses (ACTRESS051-100)
- 25 teen actors (TEENACT101-125)
- 25 teen actresses (TEENACTRESS126-150)
- 20 child actors (CHILD151-170)
- 20 child actresses (CHILDACTRESS171-190)
- 15 young child actors (YCHILD191-205)
- 15 young child actresses (YCHILDACTRESS206-220)
"""

import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')


class TestCastingSystemInfo:
    """Test casting system info and stats endpoints"""
    
    def test_get_casting_info(self):
        """GET /api/casting/info - System info and features"""
        response = requests.get(f"{BASE_URL}/api/casting/info")
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == "FlixSyncTV Perfect Casting System"
        assert data["version"] == "1.0.0"
        assert data["total_avatars"] == 220
        
        # Verify features
        assert "AI-powered script analysis" in data["features"]
        assert "220 AI avatar database" in data["features"]
        assert "Archetype-based matching" in data["features"]
        assert "Evolution memory (GenSim)" in data["features"]
        assert "Crowd system with 6 templates" in data["features"]
        assert "Budget-aware casting" in data["features"]
        
        # Verify match formula
        assert data["match_formula"]["archetype_fit"] == "40%"
        assert data["match_formula"]["personality_match"] == "25%"
        assert data["match_formula"]["visual_match"] == "20%"
        assert data["match_formula"]["evolution_score"] == "15%"
        
        print("✓ Casting info endpoint returns correct system info")
    
    def test_get_casting_stats(self):
        """GET /api/casting/stats - Should show 220 total avatars with correct distribution"""
        response = requests.get(f"{BASE_URL}/api/casting/stats")
        assert response.status_code == 200
        
        data = response.json()
        assert data["total_avatars"] == 220
        
        # Verify category distribution
        by_category = data["by_category"]
        assert by_category.get("actor", 0) == 50, f"Expected 50 actors, got {by_category.get('actor', 0)}"
        assert by_category.get("actress", 0) == 50, f"Expected 50 actresses, got {by_category.get('actress', 0)}"
        assert by_category.get("teen_actor", 0) == 25, f"Expected 25 teen actors, got {by_category.get('teen_actor', 0)}"
        assert by_category.get("teen_actress", 0) == 25, f"Expected 25 teen actresses, got {by_category.get('teen_actress', 0)}"
        assert by_category.get("child_actor", 0) == 20, f"Expected 20 child actors, got {by_category.get('child_actor', 0)}"
        assert by_category.get("child_actress", 0) == 20, f"Expected 20 child actresses, got {by_category.get('child_actress', 0)}"
        assert by_category.get("young_child_actor", 0) == 15, f"Expected 15 young child actors, got {by_category.get('young_child_actor', 0)}"
        assert by_category.get("young_child_actress", 0) == 15, f"Expected 15 young child actresses, got {by_category.get('young_child_actress', 0)}"
        
        # Verify archetypes exist
        assert "by_archetype" in data
        assert len(data["by_archetype"]) > 0
        
        # Verify ethnicities exist
        assert "by_ethnicity" in data
        assert len(data["by_ethnicity"]) > 0
        
        print(f"✓ Stats show correct distribution: {data['by_category']}")


class TestAvatarDatabase:
    """Test avatar database endpoints"""
    
    def test_list_avatars_default(self):
        """GET /api/casting/avatars - List avatars with pagination"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars")
        assert response.status_code == 200
        
        data = response.json()
        assert "avatars" in data
        assert "total" in data
        assert data["total"] <= 50  # Default limit
        
        # Verify avatar structure
        if data["avatars"]:
            avatar = data["avatars"][0]
            assert "id" in avatar
            assert "name" in avatar
            assert "category" in avatar
            assert "ethnicity" in avatar
            assert "primary_archetype" in avatar
            assert "traits" in avatar
        
        print(f"✓ Listed {data['total']} avatars with correct structure")
    
    def test_list_avatars_with_limit(self):
        """GET /api/casting/avatars?limit=10 - Test pagination"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars?limit=10")
        assert response.status_code == 200
        
        data = response.json()
        assert data["total"] <= 10
        print(f"✓ Pagination works: returned {data['total']} avatars with limit=10")
    
    def test_get_specific_avatar_actor001(self):
        """GET /api/casting/avatars/ACTOR001 - Get first actor"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars/ACTOR001")
        assert response.status_code == 200
        
        data = response.json()
        assert data["id"] == "ACTOR001"
        assert data["name"] == "Caleb Hart"
        assert data["category"] == "actor"
        assert data["primary_archetype"] == "intellectual"
        assert "calm" in data["traits"]
        assert "methodical" in data["traits"]
        
        # Verify evolution data
        assert "evolution" in data
        assert "total_roles" in data["evolution"]
        assert "casting_weight" in data["evolution"]
        
        print(f"✓ ACTOR001 (Caleb Hart) retrieved with correct data")
    
    def test_get_specific_avatar_actress051(self):
        """GET /api/casting/avatars/ACTRESS051 - Get first actress"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars/ACTRESS051")
        assert response.status_code == 200
        
        data = response.json()
        assert data["id"] == "ACTRESS051"
        assert data["name"] == "Margaret Hale"
        assert data["category"] == "actress"
        assert data["primary_archetype"] == "leader"
        
        print(f"✓ ACTRESS051 (Margaret Hale) retrieved with correct data")
    
    def test_get_specific_avatar_teenact101(self):
        """GET /api/casting/avatars/TEENACT101 - Get first teen actor"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars/TEENACT101")
        assert response.status_code == 200
        
        data = response.json()
        assert data["id"] == "TEENACT101"
        assert data["name"] == "Aiden Hart"
        assert data["category"] == "teen_actor"
        assert data["primary_archetype"] == "rebel"
        
        print(f"✓ TEENACT101 (Aiden Hart) retrieved with correct data")
    
    def test_get_avatar_not_found(self):
        """GET /api/casting/avatars/INVALID - Should return 404"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars/INVALID_ID")
        assert response.status_code == 404
        print("✓ Invalid avatar ID returns 404")


class TestAvatarsByCategory:
    """Test getting avatars by category"""
    
    def test_get_actors_category(self):
        """GET /api/casting/avatars/category/actor - Should return 50 actors"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars/category/actor")
        assert response.status_code == 200
        
        data = response.json()
        assert data["category"] == "actor"
        assert data["count"] == 50, f"Expected 50 actors, got {data['count']}"
        
        # Verify all are actors
        for avatar in data["avatars"]:
            assert avatar["id"].startswith("ACTOR")
        
        print(f"✓ Actor category returns {data['count']} actors")
    
    def test_get_actresses_category(self):
        """GET /api/casting/avatars/category/actress - Should return 50 actresses"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars/category/actress")
        assert response.status_code == 200
        
        data = response.json()
        assert data["category"] == "actress"
        assert data["count"] == 50, f"Expected 50 actresses, got {data['count']}"
        
        print(f"✓ Actress category returns {data['count']} actresses")
    
    def test_get_teen_actors_category(self):
        """GET /api/casting/avatars/category/teen_actor - Should return 25 teen actors"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars/category/teen_actor")
        assert response.status_code == 200
        
        data = response.json()
        assert data["category"] == "teen_actor"
        assert data["count"] == 25, f"Expected 25 teen actors, got {data['count']}"
        
        print(f"✓ Teen actor category returns {data['count']} teen actors")
    
    def test_get_teen_actresses_category(self):
        """GET /api/casting/avatars/category/teen_actress - Should return 25 teen actresses"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars/category/teen_actress")
        assert response.status_code == 200
        
        data = response.json()
        assert data["category"] == "teen_actress"
        assert data["count"] == 25, f"Expected 25 teen actresses, got {data['count']}"
        
        print(f"✓ Teen actress category returns {data['count']} teen actresses")
    
    def test_get_child_actors_category(self):
        """GET /api/casting/avatars/category/child_actor - Should return 20 child actors"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars/category/child_actor")
        assert response.status_code == 200
        
        data = response.json()
        assert data["category"] == "child_actor"
        assert data["count"] == 20, f"Expected 20 child actors, got {data['count']}"
        
        print(f"✓ Child actor category returns {data['count']} child actors")
    
    def test_get_child_actresses_category(self):
        """GET /api/casting/avatars/category/child_actress - Should return 20 child actresses"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars/category/child_actress")
        assert response.status_code == 200
        
        data = response.json()
        assert data["category"] == "child_actress"
        assert data["count"] == 20, f"Expected 20 child actresses, got {data['count']}"
        
        print(f"✓ Child actress category returns {data['count']} child actresses")
    
    def test_get_young_child_actors_category(self):
        """GET /api/casting/avatars/category/young_child_actor - Should return 15 young child actors"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars/category/young_child_actor")
        assert response.status_code == 200
        
        data = response.json()
        assert data["category"] == "young_child_actor"
        assert data["count"] == 15, f"Expected 15 young child actors, got {data['count']}"
        
        print(f"✓ Young child actor category returns {data['count']} young child actors")
    
    def test_get_young_child_actresses_category(self):
        """GET /api/casting/avatars/category/young_child_actress - Should return 15 young child actresses"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars/category/young_child_actress")
        assert response.status_code == 200
        
        data = response.json()
        assert data["category"] == "young_child_actress"
        assert data["count"] == 15, f"Expected 15 young child actresses, got {data['count']}"
        
        print(f"✓ Young child actress category returns {data['count']} young child actresses")
    
    def test_invalid_category(self):
        """GET /api/casting/avatars/category/invalid - Should return 400"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars/category/invalid_category")
        assert response.status_code == 400
        print("✓ Invalid category returns 400")


class TestCastingOperations:
    """Test casting operations - matching, analysis, and full pipeline"""
    
    def test_cast_project_action_script(self):
        """POST /api/casting/cast-project - Full casting pipeline with action script"""
        payload = {
            "script_text": "The hero fights the villain in an epic battle. Explosions everywhere. The sidekick provides comic relief.",
            "project_id": "TEST_ACTION_PROJECT_001",
            "budget_tier": "high"
        }
        
        response = requests.post(f"{BASE_URL}/api/casting/cast-project", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert "cast_id" in data
        assert data["project_id"] == "TEST_ACTION_PROJECT_001"
        assert data["budget_tier"] == "high"
        
        # Should have leads and/or supporting cast
        assert "leads" in data
        assert "supporting" in data
        assert "crowd_groups" in data
        assert "total_cast_size" in data
        
        # Verify cast structure
        if data["leads"]:
            lead = data["leads"][0]
            assert "character" in lead
            assert "avatar_id" in lead
            assert "avatar_name" in lead
            assert "score" in lead
        
        print(f"✓ Cast project created with {len(data['leads'])} leads, {len(data['supporting'])} supporting, total size: {data['total_cast_size']}")
    
    def test_cast_project_with_custom_characters(self):
        """POST /api/casting/cast-project - With custom character requirements"""
        payload = {
            "script_text": "A romantic drama about love and loss.",
            "project_id": "TEST_ROMANCE_PROJECT_001",
            "budget_tier": "mid",
            "custom_characters": [
                {
                    "name": "Sarah",
                    "role_type": "lead",
                    "archetype": "love_interest",
                    "traits": ["romantic", "emotional"],
                    "age_range": "adult",
                    "gender": "female"
                },
                {
                    "name": "Michael",
                    "role_type": "lead",
                    "archetype": "hero",
                    "traits": ["brave", "passionate"],
                    "age_range": "adult",
                    "gender": "male"
                }
            ]
        }
        
        response = requests.post(f"{BASE_URL}/api/casting/cast-project", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert len(data["leads"]) == 2
        
        # Verify custom characters were cast
        character_names = [lead["character"] for lead in data["leads"]]
        assert "Sarah" in character_names
        assert "Michael" in character_names
        
        print(f"✓ Custom characters cast: {character_names}")
    
    def test_match_character_hero(self):
        """POST /api/casting/match-character - Find matches for hero character"""
        payload = {
            "name": "John Hero",
            "role_type": "lead",
            "archetype": "hero",
            "traits": ["brave", "determined", "athletic"],
            "age_range": "adult",
            "gender": "male"
        }
        
        response = requests.post(f"{BASE_URL}/api/casting/match-character", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["character"] == "John Hero"
        assert "matches" in data
        assert len(data["matches"]) <= 5  # Top 5 matches
        
        # Verify match structure
        if data["matches"]:
            match = data["matches"][0]
            assert match["rank"] == 1
            assert "avatar_id" in match
            assert "avatar_name" in match
            assert "total_score" in match
            assert "scores" in match
            
            # Verify score breakdown
            scores = match["scores"]
            assert "archetype" in scores
            assert "personality" in scores
            assert "visual" in scores
            assert "evolution" in scores
            
            # Total score should be weighted average
            assert 0 <= match["total_score"] <= 1
        
        print(f"✓ Found {len(data['matches'])} matches for hero character")
    
    def test_match_character_villain(self):
        """POST /api/casting/match-character - Find matches for villain character"""
        payload = {
            "name": "Dark Lord",
            "role_type": "lead",
            "archetype": "villain",
            "traits": ["cunning", "mysterious", "intimidating"],
            "age_range": "adult",
            "gender": "male"
        }
        
        response = requests.post(f"{BASE_URL}/api/casting/match-character", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert len(data["matches"]) > 0
        
        # Top match should have villain or anti_hero archetype
        top_match = data["matches"][0]
        assert top_match["total_score"] > 0
        
        print(f"✓ Top villain match: {top_match['avatar_name']} (score: {top_match['total_score']})")
    
    def test_analyze_script_action(self):
        """POST /api/casting/analyze-script - Analyze action script"""
        response = requests.post(
            f"{BASE_URL}/api/casting/analyze-script",
            params={"script_text": "The hero fights the villain. Explosions and chase scenes. The army marches into battle.", "budget_tier": "high"}
        )
        assert response.status_code == 200
        
        data = response.json()
        assert "analysis_id" in data
        assert data["genre"] == "action"
        assert data["tone"] == "intense"
        assert "characters" in data
        assert "scene_count" in data
        assert "crowd_scenes" in data
        
        # Should detect army crowd scene
        crowd_types = [cs["type"] for cs in data["crowd_scenes"]]
        assert "CROWD002" in crowd_types  # Army template
        
        print(f"✓ Script analyzed: genre={data['genre']}, {len(data['characters'])} characters, {len(data['crowd_scenes'])} crowd scenes")
    
    def test_analyze_script_romance(self):
        """POST /api/casting/analyze-script - Analyze romance script"""
        response = requests.post(
            f"{BASE_URL}/api/casting/analyze-script",
            params={"script_text": "They fell in love under the stars. A kiss that changed everything. Their relationship blossomed.", "budget_tier": "lower"}
        )
        assert response.status_code == 200
        
        data = response.json()
        assert data["genre"] == "romance"
        assert data["tone"] == "emotional"
        
        print(f"✓ Romance script analyzed: genre={data['genre']}, tone={data['tone']}")
    
    def test_analyze_script_fantasy(self):
        """POST /api/casting/analyze-script - Analyze fantasy script"""
        response = requests.post(
            f"{BASE_URL}/api/casting/analyze-script",
            params={"script_text": "The wizard cast a spell. Dragons flew over the kingdom. Magic filled the air.", "budget_tier": "ultra"}
        )
        assert response.status_code == 200
        
        data = response.json()
        assert data["genre"] == "fantasy"
        assert data["tone"] == "epic"
        
        print(f"✓ Fantasy script analyzed: genre={data['genre']}, tone={data['tone']}")


class TestCrowdSystem:
    """Test crowd system endpoints"""
    
    def test_get_crowd_templates(self):
        """GET /api/casting/crowds/templates - Get all 6 crowd templates"""
        response = requests.get(f"{BASE_URL}/api/casting/crowds/templates")
        assert response.status_code == 200
        
        data = response.json()
        assert "templates" in data
        assert "scaling" in data
        
        # Verify 6 templates
        templates = data["templates"]
        assert len(templates) == 6, f"Expected 6 templates, got {len(templates)}"
        
        # Verify template IDs
        expected_templates = ["CROWD001", "CROWD002", "CROWD003", "CROWD004", "CROWD005", "CROWD006"]
        for template_id in expected_templates:
            assert template_id in templates, f"Missing template: {template_id}"
        
        # Verify template structure
        assert templates["CROWD001"]["name"] == "Civilians"
        assert templates["CROWD002"]["name"] == "Army"
        assert templates["CROWD003"]["name"] == "Riot"
        assert templates["CROWD004"]["name"] == "Fantasy Kingdom"
        assert templates["CROWD005"]["name"] == "Sci-Fi Colony"
        assert templates["CROWD006"]["name"] == "Audience/Event"
        
        # Verify scaling
        scaling = data["scaling"]
        assert scaling["lower"]["min"] == 50
        assert scaling["lower"]["max"] == 200
        assert scaling["mid"]["min"] == 200
        assert scaling["mid"]["max"] == 1000
        assert scaling["high"]["min"] == 1000
        assert scaling["high"]["max"] == 10000
        assert scaling["ultra"]["min"] == 10000
        assert scaling["ultra"]["max"] == 100000
        
        print(f"✓ All 6 crowd templates retrieved with correct scaling")
    
    def test_generate_crowd_lower_budget(self):
        """POST /api/casting/crowds/generate - Generate crowd with lower budget"""
        payload = {
            "crowd_type": "CROWD001",
            "budget_tier": "lower"
        }
        
        response = requests.post(f"{BASE_URL}/api/casting/crowds/generate", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert "group_id" in data
        assert data["name"] == "Civilians"
        assert 50 <= data["size"] <= 200, f"Lower budget crowd size should be 50-200, got {data['size']}"
        
        print(f"✓ Lower budget crowd generated: {data['name']} with {data['size']} members")
    
    def test_generate_crowd_mid_budget(self):
        """POST /api/casting/crowds/generate - Generate crowd with mid budget"""
        payload = {
            "crowd_type": "CROWD002",
            "budget_tier": "mid"
        }
        
        response = requests.post(f"{BASE_URL}/api/casting/crowds/generate", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == "Army"
        assert 200 <= data["size"] <= 1000, f"Mid budget crowd size should be 200-1000, got {data['size']}"
        
        print(f"✓ Mid budget crowd generated: {data['name']} with {data['size']} members")
    
    def test_generate_crowd_high_budget(self):
        """POST /api/casting/crowds/generate - Generate crowd with high budget"""
        payload = {
            "crowd_type": "CROWD003",
            "budget_tier": "high"
        }
        
        response = requests.post(f"{BASE_URL}/api/casting/crowds/generate", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == "Riot"
        assert 1000 <= data["size"] <= 10000, f"High budget crowd size should be 1000-10000, got {data['size']}"
        
        print(f"✓ High budget crowd generated: {data['name']} with {data['size']} members")
    
    def test_generate_crowd_ultra_budget(self):
        """POST /api/casting/crowds/generate - Generate crowd with ultra budget"""
        payload = {
            "crowd_type": "CROWD006",
            "budget_tier": "ultra"
        }
        
        response = requests.post(f"{BASE_URL}/api/casting/crowds/generate", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == "Audience/Event"
        assert 10000 <= data["size"] <= 100000, f"Ultra budget crowd size should be 10000-100000, got {data['size']}"
        
        print(f"✓ Ultra budget crowd generated: {data['name']} with {data['size']} members")


class TestArchetypesAndEnums:
    """Test archetype and enum endpoints"""
    
    def test_get_archetypes(self):
        """GET /api/casting/archetypes - List all archetypes"""
        response = requests.get(f"{BASE_URL}/api/casting/archetypes")
        assert response.status_code == 200
        
        data = response.json()
        assert "archetypes" in data
        
        # Verify 20 archetypes
        archetypes = data["archetypes"]
        assert len(archetypes) == 20, f"Expected 20 archetypes, got {len(archetypes)}"
        
        # Verify key archetypes exist
        archetype_ids = [a["id"] for a in archetypes]
        expected = ["hero", "villain", "mentor", "sidekick", "love_interest", "comic_relief", "anti_hero", "warrior", "sage", "trickster"]
        for arch in expected:
            assert arch in archetype_ids, f"Missing archetype: {arch}"
        
        print(f"✓ All {len(archetypes)} archetypes retrieved")
    
    def test_get_categories(self):
        """GET /api/casting/categories - List all avatar categories"""
        response = requests.get(f"{BASE_URL}/api/casting/categories")
        assert response.status_code == 200
        
        data = response.json()
        assert "categories" in data
        
        # Verify 8 categories
        categories = data["categories"]
        assert len(categories) == 8, f"Expected 8 categories, got {len(categories)}"
        
        category_ids = [c["id"] for c in categories]
        expected = ["actor", "actress", "teen_actor", "teen_actress", "child_actor", "child_actress", "young_child_actor", "young_child_actress"]
        for cat in expected:
            assert cat in category_ids, f"Missing category: {cat}"
        
        print(f"✓ All {len(categories)} categories retrieved")
    
    def test_get_budget_tiers(self):
        """GET /api/casting/budget-tiers - Budget tier information"""
        response = requests.get(f"{BASE_URL}/api/casting/budget-tiers")
        assert response.status_code == 200
        
        data = response.json()
        assert "tiers" in data
        
        tiers = data["tiers"]
        assert "lower" in tiers
        assert "mid" in tiers
        assert "high" in tiers
        assert "ultra" in tiers
        
        # Verify tier info
        assert tiers["lower"]["range"] == "$5M - $30M"
        assert tiers["lower"]["crowd_scale"] == "50-200"
        assert tiers["mid"]["range"] == "$30M - $100M"
        assert tiers["mid"]["crowd_scale"] == "200-1,000"
        assert tiers["high"]["range"] == "$100M - $250M"
        assert tiers["high"]["crowd_scale"] == "1,000-10,000"
        assert tiers["ultra"]["range"] == "$250M - $650M"
        assert tiers["ultra"]["crowd_scale"] == "10,000-100,000+"
        
        print(f"✓ All 4 budget tiers retrieved with correct info")


class TestEvolutionMemory:
    """Test evolution memory (GenSim) endpoints"""
    
    def test_get_evolution_for_avatar(self):
        """GET /api/casting/evolution/ACTOR001 - Get avatar evolution history"""
        response = requests.get(f"{BASE_URL}/api/casting/evolution/ACTOR001")
        assert response.status_code == 200
        
        data = response.json()
        assert data["avatar_id"] == "ACTOR001"
        assert data["avatar_name"] == "Caleb Hart"
        
        evolution = data["evolution"]
        assert "total_roles" in evolution
        assert "casting_weight" in evolution
        assert "archetype_mastery" in evolution
        assert "performance_scores" in evolution
        
        print(f"✓ Evolution data retrieved for ACTOR001: {evolution['total_roles']} roles, weight={evolution['casting_weight']}")
    
    def test_update_evolution(self):
        """POST /api/casting/evolution/update - Update avatar evolution"""
        payload = {
            "avatar_id": "ACTOR001",
            "role_id": "TEST_ROLE_001",
            "performance_score": 8.5,
            "archetype_used": "intellectual"
        }
        
        response = requests.post(f"{BASE_URL}/api/casting/evolution/update", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["success"] == True
        
        # Verify evolution was updated
        evo_response = requests.get(f"{BASE_URL}/api/casting/evolution/ACTOR001")
        evo_data = evo_response.json()
        assert evo_data["evolution"]["total_roles"] >= 1
        
        print(f"✓ Evolution updated for ACTOR001")
    
    def test_update_evolution_invalid_archetype(self):
        """POST /api/casting/evolution/update - Invalid archetype should return 400"""
        payload = {
            "avatar_id": "ACTOR001",
            "role_id": "TEST_ROLE_002",
            "performance_score": 7.0,
            "archetype_used": "invalid_archetype"
        }
        
        response = requests.post(f"{BASE_URL}/api/casting/evolution/update", json=payload)
        assert response.status_code == 400
        print("✓ Invalid archetype returns 400")


class TestMatchScoreFormula:
    """Test that match scores follow the correct formula"""
    
    def test_match_score_weights(self):
        """Verify match scores use correct weights: Archetype 40%, Personality 25%, Visual 20%, Evolution 15%"""
        payload = {
            "name": "Test Character",
            "role_type": "lead",
            "archetype": "hero",
            "traits": ["brave", "athletic"],
            "age_range": "adult",
            "gender": "male"
        }
        
        response = requests.post(f"{BASE_URL}/api/casting/match-character", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        
        for match in data["matches"]:
            scores = match["scores"]
            
            # Calculate expected total using formula
            expected_total = (
                scores["archetype"] * 0.40 +
                scores["personality"] * 0.25 +
                scores["visual"] * 0.20 +
                scores["evolution"] * 0.15
            )
            
            # Allow small floating point tolerance
            assert abs(match["total_score"] - expected_total) < 0.01, \
                f"Score mismatch: expected {expected_total:.3f}, got {match['total_score']}"
        
        print(f"✓ Match score formula verified: 40% archetype + 25% personality + 20% visual + 15% evolution")


class TestAvatarFiltering:
    """Test avatar filtering by various criteria"""
    
    def test_filter_by_archetype(self):
        """GET /api/casting/avatars?archetype=hero - Filter by archetype"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars?archetype=hero")
        assert response.status_code == 200
        
        data = response.json()
        assert data["total"] > 0
        
        # All returned avatars should have hero as primary archetype
        for avatar in data["avatars"]:
            assert avatar["primary_archetype"] == "hero"
        
        print(f"✓ Filtered {data['total']} avatars with hero archetype")
    
    def test_filter_by_ethnicity(self):
        """GET /api/casting/avatars?ethnicity=black - Filter by ethnicity"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars?ethnicity=black")
        assert response.status_code == 200
        
        data = response.json()
        assert data["total"] > 0
        
        for avatar in data["avatars"]:
            assert avatar["ethnicity"] == "black"
        
        print(f"✓ Filtered {data['total']} avatars with black ethnicity")
    
    def test_filter_by_category_and_archetype(self):
        """GET /api/casting/avatars?category=actor&archetype=villain - Combined filter"""
        response = requests.get(f"{BASE_URL}/api/casting/avatars?category=actor&archetype=villain")
        assert response.status_code == 200
        
        data = response.json()
        
        for avatar in data["avatars"]:
            assert avatar["category"] == "actor"
            assert avatar["primary_archetype"] == "villain"
        
        print(f"✓ Combined filter returned {data['total']} actor villains")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
