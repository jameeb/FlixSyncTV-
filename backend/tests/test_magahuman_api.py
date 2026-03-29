"""
MagaHuman API Tests - Human Synthesis Layer for CreatorOne Pipeline

Tests for:
- GET /api/magahuman/capabilities - Service info with hard rules
- GET /api/magahuman/pipeline-info - Pipeline position and triggers
- POST /api/magahuman/generate - Human asset generation with identity seed
- POST /api/magahuman/validate-pipeline - WAN conflict detection
- POST /api/magahuman/should-trigger - Activation detection
- GET /api/magahuman/characters - Cached characters
- GET /api/magahuman/options/* - Configuration options
- CreatorOne integration with MagaHuman
"""

import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')


class TestMagaHumanCapabilities:
    """Test MagaHuman capabilities endpoint"""
    
    def test_get_capabilities_returns_service_info(self):
        """GET /api/magahuman/capabilities returns service info"""
        response = requests.get(f"{BASE_URL}/api/magahuman/capabilities")
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == "deVinic MagaHuman"
        assert data["layer"] == "Human Synthesis Layer"
        assert data["role"] == "Human Asset Generator"
        print("✓ Capabilities endpoint returns correct service info")
    
    def test_capabilities_includes_hard_rules(self):
        """Capabilities include all 5 hard rules"""
        response = requests.get(f"{BASE_URL}/api/magahuman/capabilities")
        assert response.status_code == 200
        
        data = response.json()
        hard_rules = data.get("hard_rules", [])
        
        # Verify all 5 hard rules are present
        assert len(hard_rules) >= 5
        assert any("BEFORE UniAnimate" in rule for rule in hard_rules)
        assert any("Never runs after animation" in rule or "never runs after" in rule.lower() for rule in hard_rules)
        assert any("authoritative identity" in rule.lower() for rule in hard_rules)
        assert any("Lynx" in rule for rule in hard_rules)
        assert any("WAN" in rule for rule in hard_rules)
        print("✓ All 5 hard rules are present in capabilities")
    
    def test_capabilities_includes_ownership_domains(self):
        """Capabilities include owns and never_owns domains"""
        response = requests.get(f"{BASE_URL}/api/magahuman/capabilities")
        assert response.status_code == 200
        
        data = response.json()
        
        # Check owns
        owns = data.get("owns", [])
        assert "Facial structure" in owns
        assert "Skin detail" in owns or any("skin" in o.lower() for o in owns)
        assert "Base body mesh" in owns
        
        # Check never_owns
        never_owns = data.get("never_owns", [])
        assert "Motion (UniAnimate)" in never_owns or "Motion" in never_owns
        assert "Animation (UniAnimate)" in never_owns or "Animation" in never_owns
        print("✓ Ownership domains correctly defined")
    
    def test_capabilities_includes_integrations(self):
        """Capabilities include integration info"""
        response = requests.get(f"{BASE_URL}/api/magahuman/capabilities")
        assert response.status_code == 200
        
        data = response.json()
        integrations = data.get("integrations", {})
        
        assert "UniAnimate" in integrations
        assert "Lynx" in integrations
        assert "Blender" in integrations
        print("✓ Integration info present")


class TestMagaHumanPipelineInfo:
    """Test MagaHuman pipeline info endpoint"""
    
    def test_get_pipeline_info(self):
        """GET /api/magahuman/pipeline-info returns pipeline position"""
        response = requests.get(f"{BASE_URL}/api/magahuman/pipeline-info")
        assert response.status_code == 200
        
        data = response.json()
        assert data["layer"] == "V-B. Human Synthesis Layer"
        assert data["name"] == "deVinic MagaHuman"
        assert data["role"] == "Human Asset Generator"
        print("✓ Pipeline info returns correct layer info")
    
    def test_pipeline_info_includes_flows(self):
        """Pipeline info includes both flow variants"""
        response = requests.get(f"{BASE_URL}/api/magahuman/pipeline-info")
        assert response.status_code == 200
        
        data = response.json()
        flows = data.get("pipeline_flows", {})
        
        assert "with_blender" in flows
        assert "without_blender" in flows
        assert "MagaHuman" in flows["with_blender"]
        assert "MagaHuman" in flows["without_blender"]
        print("✓ Pipeline flows correctly defined")
    
    def test_pipeline_info_includes_triggers(self):
        """Pipeline info includes trigger conditions"""
        response = requests.get(f"{BASE_URL}/api/magahuman/pipeline-info")
        assert response.status_code == 200
        
        data = response.json()
        triggers = data.get("triggers", [])
        
        assert len(triggers) >= 5
        assert any("human_present" in t for t in triggers)
        assert any("close-up" in t.lower() or "close_up" in t for t in triggers)
        assert any("dialogue" in t.lower() for t in triggers)
        print("✓ Trigger conditions present")


class TestMagaHumanOptions:
    """Test MagaHuman configuration options endpoints"""
    
    def test_get_gender_options(self):
        """GET /api/magahuman/options/genders returns 4 genders"""
        response = requests.get(f"{BASE_URL}/api/magahuman/options/genders")
        assert response.status_code == 200
        
        data = response.json()
        genders = data.get("genders", [])
        
        assert len(genders) == 4
        assert "male" in genders
        assert "female" in genders
        assert "androgynous" in genders
        assert "non_binary" in genders
        print("✓ 4 gender options returned")
    
    def test_get_age_group_options(self):
        """GET /api/magahuman/options/age-groups returns 6 age groups"""
        response = requests.get(f"{BASE_URL}/api/magahuman/options/age-groups")
        assert response.status_code == 200
        
        data = response.json()
        age_groups = data.get("age_groups", [])
        
        assert len(age_groups) == 6
        assert "child" in age_groups
        assert "teen" in age_groups
        assert "young_adult" in age_groups
        assert "adult" in age_groups
        assert "mature" in age_groups
        assert "elderly" in age_groups
        print("✓ 6 age group options returned")
    
    def test_get_ethnicity_options(self):
        """GET /api/magahuman/options/ethnicities returns 11+ ethnicities"""
        response = requests.get(f"{BASE_URL}/api/magahuman/options/ethnicities")
        assert response.status_code == 200
        
        data = response.json()
        ethnicities = data.get("ethnicities", [])
        
        # Should have at least 11 ethnicities (12 including fantasy)
        assert len(ethnicities) >= 11
        assert "east_asian" in ethnicities
        assert "african" in ethnicities
        assert "european" in ethnicities
        assert "latin" in ethnicities
        print(f"✓ {len(ethnicities)} ethnicity options returned")
    
    def test_get_build_type_options(self):
        """GET /api/magahuman/options/build-types returns 6 build types"""
        response = requests.get(f"{BASE_URL}/api/magahuman/options/build-types")
        assert response.status_code == 200
        
        data = response.json()
        build_types = data.get("build_types", [])
        
        assert len(build_types) == 6
        assert "slim" in build_types
        assert "athletic" in build_types
        assert "average" in build_types
        assert "muscular" in build_types
        print("✓ 6 build type options returned")
    
    def test_get_realism_options(self):
        """GET /api/magahuman/options/realism-levels returns 5 realism levels"""
        response = requests.get(f"{BASE_URL}/api/magahuman/options/realism-levels")
        assert response.status_code == 200
        
        data = response.json()
        realism_levels = data.get("realism_levels", [])
        
        assert len(realism_levels) == 5
        assert "photoreal" in realism_levels
        assert "cinematic" in realism_levels
        assert "stylized" in realism_levels
        assert "semi_real" in realism_levels
        assert "anime" in realism_levels
        print("✓ 5 realism level options returned")


class TestMagaHumanGenerate:
    """Test MagaHuman human generation endpoint"""
    
    def test_generate_human_basic(self):
        """POST /api/magahuman/generate creates human asset"""
        payload = {
            "character_name": "TEST_Elena Rodriguez",
            "gender": "female",
            "age_group": "young_adult",
            "ethnicity": "latin",
            "build_type": "athletic",
            "realism_level": "cinematic",
            "lock_identity": True
        }
        
        response = requests.post(f"{BASE_URL}/api/magahuman/generate", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["success"] == True
        assert data["status"] == "completed"
        assert data["asset"] is not None
        
        asset = data["asset"]
        assert asset["character_name"] == "TEST_Elena Rodriguez"
        assert asset["gender"] == "female"
        assert asset["ethnicity"] == "latin"
        assert asset["build_type"] == "athletic"
        print("✓ Human asset generated successfully")
    
    def test_generate_human_includes_identity_seed(self):
        """Generated human includes identity seed for consistency"""
        payload = {
            "character_name": "TEST_John Smith",
            "gender": "male",
            "age_group": "adult",
            "lock_identity": True
        }
        
        response = requests.post(f"{BASE_URL}/api/magahuman/generate", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        asset = data["asset"]
        
        assert "identity_seed" in asset
        assert isinstance(asset["identity_seed"], int)
        assert "identity_anchor" in asset
        assert asset["identity_anchor"] is not None
        print("✓ Identity seed and anchor generated")
    
    def test_generate_human_includes_mesh_urls(self):
        """Generated human includes mesh and texture URLs"""
        payload = {
            "character_name": "TEST_Mesh Character",
            "output_mesh": True,
            "output_texture_maps": True
        }
        
        response = requests.post(f"{BASE_URL}/api/magahuman/generate", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        asset = data["asset"]
        
        assert asset["mesh_url"] is not None
        assert "mesh.fbx" in asset["mesh_url"]
        assert asset["texture_diffuse_url"] is not None
        assert asset["texture_normal_url"] is not None
        assert asset["texture_specular_url"] is not None
        print("✓ Mesh and texture URLs generated")
    
    def test_generate_human_wan_incompatible(self):
        """Generated human is NOT compatible with WAN (hard rule)"""
        payload = {
            "character_name": "TEST_WAN Check",
            "realism_level": "photoreal"
        }
        
        response = requests.post(f"{BASE_URL}/api/magahuman/generate", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        asset = data["asset"]
        
        # Hard rule: WAN-Animate cannot use MagaHuman outputs
        assert asset["wan_compatible"] == False
        assert asset["blender_compatible"] == True
        assert asset["unianimate_compatible"] == True
        print("✓ WAN incompatibility enforced (hard rule)")
    
    def test_generate_human_pipeline_next(self):
        """Generation result includes next pipeline step"""
        payload = {
            "character_name": "TEST_Pipeline Next",
            "output_mesh": True
        }
        
        response = requests.post(f"{BASE_URL}/api/magahuman/generate", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert "pipeline_next" in data
        assert data["pipeline_next"] in ["blender", "unianimate"]
        print("✓ Pipeline next step indicated")
    
    def test_generate_human_invalid_gender(self):
        """Invalid gender returns 400 error"""
        payload = {
            "character_name": "TEST_Invalid",
            "gender": "invalid_gender"
        }
        
        response = requests.post(f"{BASE_URL}/api/magahuman/generate", json=payload)
        assert response.status_code == 400
        print("✓ Invalid gender rejected with 400")


class TestMagaHumanValidatePipeline:
    """Test MagaHuman pipeline validation endpoint"""
    
    def test_validate_correct_pipeline(self):
        """Valid pipeline passes validation"""
        payload = {
            "pipeline": ["framepack", "magahuman", "blender", "unianimate", "ltx"]
        }
        
        response = requests.post(f"{BASE_URL}/api/magahuman/validate-pipeline", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["valid"] == True
        assert len(data["errors"]) == 0
        print("✓ Correct pipeline validated")
    
    def test_validate_catches_wan_conflict(self):
        """Pipeline with WAN after MagaHuman fails validation"""
        payload = {
            "pipeline": ["framepack", "magahuman", "wan", "ltx"]
        }
        
        response = requests.post(f"{BASE_URL}/api/magahuman/validate-pipeline", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["valid"] == False
        assert len(data["errors"]) > 0
        assert any("WAN" in error for error in data["errors"])
        print("✓ WAN conflict detected")
    
    def test_validate_catches_wrong_order(self):
        """MagaHuman after UniAnimate fails validation"""
        payload = {
            "pipeline": ["framepack", "unianimate", "magahuman", "ltx"]
        }
        
        response = requests.post(f"{BASE_URL}/api/magahuman/validate-pipeline", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["valid"] == False
        assert any("BEFORE UniAnimate" in error for error in data["errors"])
        print("✓ Wrong order detected")
    
    def test_validate_returns_recommended_order(self):
        """Validation returns recommended pipeline order"""
        payload = {
            "pipeline": ["framepack", "magahuman", "blender", "unianimate", "ltx"]
        }
        
        response = requests.post(f"{BASE_URL}/api/magahuman/validate-pipeline", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert "recommended_order" in data
        assert isinstance(data["recommended_order"], list)
        assert "magahuman" in data["recommended_order"]
        print("✓ Recommended order returned")


class TestMagaHumanShouldTrigger:
    """Test MagaHuman trigger detection endpoint"""
    
    def test_trigger_on_human_present(self):
        """Triggers when human_present=true"""
        payload = {"human_present": True}
        
        response = requests.post(f"{BASE_URL}/api/magahuman/should-trigger", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["should_trigger"] == True
        assert "human_present" in data["triggered_by"]
        print("✓ Triggers on human_present")
    
    def test_trigger_on_close_up(self):
        """Triggers when close_up=true"""
        payload = {"close_up": True}
        
        response = requests.post(f"{BASE_URL}/api/magahuman/should-trigger", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["should_trigger"] == True
        assert "close_up" in data["triggered_by"]
        print("✓ Triggers on close_up")
    
    def test_trigger_on_dialogue_scene(self):
        """Triggers when dialogue_scene=true"""
        payload = {"dialogue_scene": True}
        
        response = requests.post(f"{BASE_URL}/api/magahuman/should-trigger", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["should_trigger"] == True
        assert "dialogue_scene" in data["triggered_by"]
        print("✓ Triggers on dialogue_scene")
    
    def test_trigger_on_custom_character(self):
        """Triggers when custom_character=true"""
        payload = {"custom_character": True}
        
        response = requests.post(f"{BASE_URL}/api/magahuman/should-trigger", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["should_trigger"] == True
        assert "custom_character" in data["triggered_by"]
        print("✓ Triggers on custom_character")
    
    def test_no_trigger_when_no_flags(self):
        """Does not trigger when no flags set"""
        payload = {"some_other_flag": True}
        
        response = requests.post(f"{BASE_URL}/api/magahuman/should-trigger", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["should_trigger"] == False
        assert len(data["triggered_by"]) == 0
        print("✓ No trigger when no relevant flags")
    
    def test_trigger_returns_pipeline_position(self):
        """Trigger response includes pipeline position when triggered"""
        payload = {"human_present": True}
        
        response = requests.post(f"{BASE_URL}/api/magahuman/should-trigger", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        assert data["should_trigger"] == True
        assert data["pipeline_position"] is not None
        assert "magahuman" in data["pipeline_position"]
        print("✓ Pipeline position returned when triggered")


class TestMagaHumanCharacters:
    """Test MagaHuman character caching endpoints"""
    
    def test_get_cached_characters(self):
        """GET /api/magahuman/characters returns cached characters"""
        response = requests.get(f"{BASE_URL}/api/magahuman/characters")
        assert response.status_code == 200
        
        data = response.json()
        assert "characters" in data
        assert "count" in data
        assert isinstance(data["characters"], list)
        print(f"✓ Cached characters returned (count: {data['count']})")
    
    def test_generate_and_retrieve_character(self):
        """Generated character appears in cache"""
        # First generate a character
        unique_name = f"TEST_Cache_Check_{os.urandom(4).hex()}"
        payload = {
            "character_name": unique_name,
            "gender": "male",
            "age_group": "adult"
        }
        
        gen_response = requests.post(f"{BASE_URL}/api/magahuman/generate", json=payload)
        assert gen_response.status_code == 200
        
        # Now check cache
        cache_response = requests.get(f"{BASE_URL}/api/magahuman/characters")
        assert cache_response.status_code == 200
        
        data = cache_response.json()
        character_names = [c["name"] for c in data["characters"]]
        assert unique_name in character_names
        print("✓ Generated character found in cache")
    
    def test_get_specific_character(self):
        """GET /api/magahuman/characters/{name} returns specific character"""
        # First generate a character
        unique_name = f"TEST_Specific_{os.urandom(4).hex()}"
        payload = {
            "character_name": unique_name,
            "gender": "female",
            "age_group": "young_adult",
            "ethnicity": "east_asian"
        }
        
        gen_response = requests.post(f"{BASE_URL}/api/magahuman/generate", json=payload)
        assert gen_response.status_code == 200
        
        # Now get specific character
        char_response = requests.get(f"{BASE_URL}/api/magahuman/characters/{unique_name}")
        assert char_response.status_code == 200
        
        data = char_response.json()
        assert data["character_name"] == unique_name
        assert data["gender"] == "female"
        assert data["ethnicity"] == "east_asian"
        print("✓ Specific character retrieved")
    
    def test_get_nonexistent_character(self):
        """GET /api/magahuman/characters/{name} returns 404 for unknown"""
        response = requests.get(f"{BASE_URL}/api/magahuman/characters/NONEXISTENT_CHARACTER_12345")
        assert response.status_code == 404
        print("✓ 404 for nonexistent character")


class TestCreatorOneIntegration:
    """Test CreatorOne architecture integration with MagaHuman"""
    
    def test_architecture_includes_magahuman_layer(self):
        """CreatorOne architecture includes MagaHuman as layer"""
        response = requests.get(f"{BASE_URL}/api/creatorone/architecture")
        assert response.status_code == 200
        
        data = response.json()
        layers = data.get("layers", [])
        
        # Find MagaHuman layer
        magahuman_layer = None
        for layer in layers:
            if "MagaHuman" in layer.get("name", ""):
                magahuman_layer = layer
                break
        
        assert magahuman_layer is not None
        assert magahuman_layer["layer"] == "III-B. Human Synthesis Layer"
        assert "Human Asset Generator" in magahuman_layer["role"]
        print("✓ MagaHuman layer present in architecture")
    
    def test_architecture_has_8_layers(self):
        """CreatorOne architecture has 8 layers including MagaHuman"""
        response = requests.get(f"{BASE_URL}/api/creatorone/architecture")
        assert response.status_code == 200
        
        data = response.json()
        layers = data.get("layers", [])
        
        # Should have at least 8 layers (including MagaHuman and HeartMuLa)
        assert len(layers) >= 8
        print(f"✓ Architecture has {len(layers)} layers")
    
    def test_authority_routing_includes_magahuman(self):
        """Authority routing includes magahuman when human_present=true"""
        payload = {
            "user_input": "A close-up dialogue scene with the protagonist",
            "duration_seconds": 10.0,
            "requirements": {
                "human_present": True,
                "close_up": True,
                "dialogue_scene": True
            }
        }
        
        response = requests.post(f"{BASE_URL}/api/creatorone/authority/decide", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        engines = data.get("engines_to_activate", [])
        
        assert "magahuman" in engines
        print("✓ MagaHuman included in routing when human_present")
    
    def test_pipeline_execution_includes_human_synthesis(self):
        """Pipeline execution includes human_synthesis stage"""
        payload = {
            "user_input": "A character walks into the room and speaks",
            "duration_seconds": 5.0,
            "requirements": {
                "human_present": True,
                "dialogue_scene": True
            }
        }
        
        response = requests.post(f"{BASE_URL}/api/creatorone/pipeline/execute", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        stages = data.get("stages", [])
        
        # Find human_synthesis stage
        human_synthesis_stage = None
        for stage in stages:
            if stage.get("layer") == "human_synthesis" or stage.get("engine") == "magahuman":
                human_synthesis_stage = stage
                break
        
        assert human_synthesis_stage is not None
        assert human_synthesis_stage["result"]["wan_compatible"] == False
        print("✓ Human synthesis stage present in pipeline execution")
    
    def test_wan_not_used_with_magahuman(self):
        """WAN is NOT used when MagaHuman is in pipeline (style conflict rule)"""
        payload = {
            "user_input": "An action scene with the main character",
            "duration_seconds": 10.0,
            "requirements": {
                "human_present": True,
                "character_animation": True
            }
        }
        
        response = requests.post(f"{BASE_URL}/api/creatorone/authority/decide", json=payload)
        assert response.status_code == 200
        
        data = response.json()
        engines = data.get("engines_to_activate", [])
        
        # If magahuman is present, wan should NOT be present
        if "magahuman" in engines:
            assert "wan" not in engines
            assert "unianimate" in engines
            print("✓ WAN not used when MagaHuman is in pipeline")
        else:
            print("⚠ MagaHuman not triggered for this request")


class TestMagaHumanJobStatus:
    """Test MagaHuman job status endpoint"""
    
    def test_get_job_status(self):
        """GET /api/magahuman/status/{request_id} returns job status"""
        # First generate a human to get a request_id
        payload = {
            "character_name": "TEST_Status_Check",
            "gender": "male"
        }
        
        gen_response = requests.post(f"{BASE_URL}/api/magahuman/generate", json=payload)
        assert gen_response.status_code == 200
        
        request_id = gen_response.json()["request_id"]
        
        # Now check status
        status_response = requests.get(f"{BASE_URL}/api/magahuman/status/{request_id}")
        assert status_response.status_code == 200
        
        data = status_response.json()
        assert data["request_id"] == request_id
        assert data["status"] == "completed"
        print("✓ Job status retrieved")
    
    def test_get_nonexistent_job_status(self):
        """GET /api/magahuman/status/{request_id} returns 404 for unknown"""
        response = requests.get(f"{BASE_URL}/api/magahuman/status/nonexistent-job-id-12345")
        assert response.status_code == 404
        print("✓ 404 for nonexistent job")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
