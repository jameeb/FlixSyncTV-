"""
Test suite for CreatorOne Perfect Architecture API
Tests all layers: Authority, Memory, Performance, Refinement, Output, and Pipeline
"""

import pytest
import requests
import os
import uuid

# Base URL from environment
BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')

# Skip all tests if BASE_URL not set
if not BASE_URL:
    pytest.skip("BASE_URL not configured", allow_module_level=True)


class TestArchitectureEndpoint:
    """Test /api/creatorone/architecture endpoint"""
    
    def test_get_architecture_success(self):
        """GET /api/creatorone/architecture - Returns full architecture documentation"""
        response = requests.get(f"{BASE_URL}/api/creatorone/architecture")
        
        assert response.status_code == 200
        
        data = response.json()
        # Verify structure
        assert "name" in data
        assert data["name"] == "CreatorOne — Perfect Architecture"
        assert "layers" in data
        assert len(data["layers"]) == 6  # 6 layers in architecture
        
        # Verify hard laws
        assert "hard_laws" in data
        assert len(data["hard_laws"]) == 7  # 7 hard laws
        
        # Verify pipeline flow
        assert "pipeline_flow" in data
        assert "CreatorOne" in data["pipeline_flow"]
        assert "FramePack" in data["pipeline_flow"]
        assert "Blender" in data["pipeline_flow"]
        
        print(f"✓ Architecture endpoint returns valid documentation with {len(data['layers'])} layers")


class TestAuthorityLayer:
    """Test Authority Layer (CreatorOne) endpoints"""
    
    def test_make_decision_action_intent(self):
        """POST /api/creatorone/authority/decide - Action scene triggers WAN engine"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/authority/decide",
            json={
                "user_input": "A massive explosion destroys the building as the hero escapes",
                "duration_seconds": 15.0,
                "requirements": {"physics": True}
            }
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert "decision_id" in data
        assert "interpreted_intent" in data
        assert data["interpreted_intent"] == "action"  # Should interpret as action
        
        # Action scenes should use WAN engine
        assert "engines_to_activate" in data
        assert "wan" in data["engines_to_activate"]
        
        # Physics requirement should include Blender
        assert "blender" in data["engines_to_activate"]
        
        assert "shot_sequence" in data
        assert data["shot_count"] > 0
        
        print(f"✓ Action intent correctly routed: {' → '.join(data['engines_to_activate'])}")
    
    def test_make_decision_dialogue_intent(self):
        """POST /api/creatorone/authority/decide - Dialogue scene triggers UniAnimate"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/authority/decide",
            json={
                "user_input": "Sarah says to John: I can't believe you lied to me",
                "duration_seconds": 8.0,
                "requirements": {}
            }
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["interpreted_intent"] == "dialogue"
        
        # Dialogue scenes should use UniAnimate
        assert "unianimate" in data["engines_to_activate"]
        
        print(f"✓ Dialogue intent correctly routed: {' → '.join(data['engines_to_activate'])}")
    
    def test_make_decision_emotional_intent(self):
        """POST /api/creatorone/authority/decide - Emotional scene"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/authority/decide",
            json={
                "user_input": "She feels a deep sadness as tears roll down her face",
                "duration_seconds": 10.0,
                "requirements": {}
            }
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["interpreted_intent"] == "emotional"
        assert "unianimate" in data["engines_to_activate"]
        
        print(f"✓ Emotional intent correctly interpreted")
    
    def test_make_decision_establishing_intent(self):
        """POST /api/creatorone/authority/decide - Establishing shot"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/authority/decide",
            json={
                "user_input": "Exterior shot of the city skyline at sunset",
                "duration_seconds": 5.0,
                "requirements": {}
            }
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["interpreted_intent"] == "establishing"
        
        print(f"✓ Establishing shot intent correctly interpreted")
    
    def test_make_decision_vfx_intent(self):
        """POST /api/creatorone/authority/decide - VFX heavy scene"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/authority/decide",
            json={
                "user_input": "Magic transforms the character into a dragon",
                "duration_seconds": 12.0,
                "requirements": {}
            }
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["interpreted_intent"] == "vfx"
        
        print(f"✓ VFX intent correctly interpreted")
    
    def test_make_decision_transition_intent(self):
        """POST /api/creatorone/authority/decide - Transition"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/authority/decide",
            json={
                "user_input": "Fade to black and dissolve into the next scene",
                "duration_seconds": 3.0,
                "requirements": {}
            }
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["interpreted_intent"] == "transition"
        
        print(f"✓ Transition intent correctly interpreted")
    
    def test_make_decision_physics_routing(self):
        """POST /api/creatorone/authority/decide - Physics requirement activates Blender"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/authority/decide",
            json={
                "user_input": "A car crash with debris flying everywhere",
                "duration_seconds": 8.0,
                "requirements": {"physics": True, "3d_environment": True}
            }
        )
        
        assert response.status_code == 200
        
        data = response.json()
        
        # Physics requirement should include Blender
        assert "blender" in data["engines_to_activate"]
        assert data["constraints"]["physics_required"] == True
        
        print(f"✓ Physics requirement correctly activates Blender")
    
    def test_get_intent_types(self):
        """GET /api/creatorone/authority/intents - Returns all intent types"""
        response = requests.get(f"{BASE_URL}/api/creatorone/authority/intents")
        
        assert response.status_code == 200
        
        data = response.json()
        assert "intents" in data
        
        # Verify all intent types are present
        intent_ids = [i["id"] for i in data["intents"]]
        expected_intents = ["narrative", "action", "dialogue", "establishing", "emotional", "transition", "vfx"]
        
        for intent in expected_intents:
            assert intent in intent_ids, f"Missing intent: {intent}"
        
        print(f"✓ All {len(data['intents'])} intent types returned")


class TestMemoryLayer:
    """Test Memory Layer (FramePack) endpoints"""
    
    def test_create_world_state(self):
        """POST /api/creatorone/memory/create-state - Creates world state in FramePack"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/memory/create-state",
            json={
                "scene_graph": {
                    "location": "city_street",
                    "time_of_day": "night",
                    "weather": "rainy"
                },
                "characters": {
                    "hero": {"position": [0, 0, 0], "state": "walking"},
                    "villain": {"position": [10, 0, 5], "state": "waiting"}
                },
                "assets": ["car_001", "building_facade_003", "streetlight_002"]
            }
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert "state_id" in data
        assert "timestamp" in data
        assert "is_locked" in data
        assert data["is_locked"] == False  # Should not be locked initially
        
        # Store state_id for other tests
        self.state_id = data["state_id"]
        
        print(f"✓ World state created with ID: {data['state_id']}")
        return data["state_id"]
    
    def test_lock_state_for_rendering(self):
        """POST /api/creatorone/memory/lock/{state_id} - Locks state for rendering"""
        # First create a state
        create_response = requests.post(
            f"{BASE_URL}/api/creatorone/memory/create-state",
            json={"scene_graph": {"test": "lock_test"}}
        )
        state_id = create_response.json()["state_id"]
        
        # Lock the state
        response = requests.post(f"{BASE_URL}/api/creatorone/memory/lock/{state_id}")
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["state_id"] == state_id
        assert data["locked"] == True
        
        print(f"✓ State {state_id} locked for rendering")
        return state_id
    
    def test_get_world_state(self):
        """GET /api/creatorone/memory/state/{state_id} - Retrieves world state"""
        # First create a state
        create_response = requests.post(
            f"{BASE_URL}/api/creatorone/memory/create-state",
            json={
                "scene_graph": {"location": "test_location"},
                "characters": {"test_char": {"state": "idle"}},
                "assets": ["test_asset_001"]
            }
        )
        state_id = create_response.json()["state_id"]
        
        # Retrieve the state
        response = requests.get(f"{BASE_URL}/api/creatorone/memory/state/{state_id}")
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["state_id"] == state_id
        assert "scene_graph" in data
        assert data["scene_graph"]["location"] == "test_location"
        assert "characters" in data
        assert "test_char" in data["characters"]
        assert "assets" in data
        assert "test_asset_001" in data["assets"]
        
        print(f"✓ World state retrieved successfully")
    
    def test_get_nonexistent_state(self):
        """GET /api/creatorone/memory/state/{state_id} - Returns 404 for non-existent state"""
        fake_id = str(uuid.uuid4())
        response = requests.get(f"{BASE_URL}/api/creatorone/memory/state/{fake_id}")
        
        assert response.status_code == 404
        
        print(f"✓ Non-existent state correctly returns 404")
    
    def test_lock_nonexistent_state(self):
        """POST /api/creatorone/memory/lock/{state_id} - Returns 404 for non-existent state"""
        fake_id = str(uuid.uuid4())
        response = requests.post(f"{BASE_URL}/api/creatorone/memory/lock/{fake_id}")
        
        assert response.status_code == 404
        
        print(f"✓ Lock non-existent state correctly returns 404")
    
    def test_state_persistence_after_lock(self):
        """Verify state data persists correctly after locking"""
        # Create state
        create_response = requests.post(
            f"{BASE_URL}/api/creatorone/memory/create-state",
            json={
                "scene_graph": {"persistence_test": True},
                "characters": {"char1": {"position": [1, 2, 3]}}
            }
        )
        state_id = create_response.json()["state_id"]
        
        # Lock state
        requests.post(f"{BASE_URL}/api/creatorone/memory/lock/{state_id}")
        
        # Verify state is locked
        get_response = requests.get(f"{BASE_URL}/api/creatorone/memory/state/{state_id}")
        
        assert get_response.status_code == 200
        data = get_response.json()
        assert data["is_locked"] == True
        assert data["scene_graph"]["persistence_test"] == True
        
        print(f"✓ State data persists correctly after locking")


class TestPerformanceLayer:
    """Test Performance Layer (WAN/UniAnimate) endpoints"""
    
    def test_synthesize_motion(self):
        """POST /api/creatorone/performance/synthesize - Motion synthesis endpoint
        
        Note: Due to FastAPI route design, character_ids is expected as direct JSON array body
        Other params can be passed as query params
        """
        # The API expects a list as the body directly (FastAPI behavior for List[str] first param)
        response = requests.post(
            f"{BASE_URL}/api/creatorone/performance/synthesize",
            params={
                "motion_type": "walk",
                "intensity": 0.7,
                "style_preset": "cinematic"
            },
            json=["char_001", "char_002"]  # character_ids as body
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert "request_id" in data
        assert "engine_used" in data
        assert "characters" in data
        assert "motion_curves" in data
        assert data["respects_world_constraints"] == True
        
        print(f"✓ Motion synthesis successful with engine: {data['engine_used']}")
    
    def test_synthesize_motion_with_blender_ref(self):
        """POST /api/creatorone/performance/synthesize - With Blender world reference"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/performance/synthesize",
            params={
                "motion_type": "run",
                "intensity": 0.9,
                "style_preset": "action",
                "blender_world_ref": "world_ref_001"
            },
            json=["hero"]  # character_ids as body
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["world_ref"] == "world_ref_001"
        
        print(f"✓ Motion synthesis with Blender world reference")
    
    def test_get_performance_engines(self):
        """GET /api/creatorone/performance/engines - Returns available animation engines"""
        response = requests.get(f"{BASE_URL}/api/creatorone/performance/engines")
        
        assert response.status_code == 200
        
        data = response.json()
        assert "engines" in data
        
        # Verify expected engines
        engine_ids = [e["id"] for e in data["engines"]]
        assert "wan" in engine_ids
        assert "unianimate" in engine_ids
        assert "wan_animate" in engine_ids
        
        # Verify engine info
        for engine in data["engines"]:
            assert "id" in engine
            assert "name" in engine
            assert "best_for" in engine
        
        print(f"✓ {len(data['engines'])} performance engines available")


class TestRefinementLayer:
    """Test Refinement Layer (LTX) endpoints"""
    
    def test_polish_frames(self):
        """POST /api/creatorone/refinement/polish - LTX refinement endpoint
        
        Note: Due to FastAPI route design, frame_refs is expected as direct JSON array body
        """
        response = requests.post(
            f"{BASE_URL}/api/creatorone/refinement/polish",
            params={
                "texture_enhancement": 0.6,
                "micro_expression_polish": True,
                "lighting_refinement": 0.4,
                "temporal_smoothing": 0.5,
                "emotion_amplification": 0.3
            },
            json=["frame_001", "frame_002", "frame_003"]  # frame_refs as body
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert "request_id" in data
        assert "frames_processed" in data
        assert data["frames_processed"] == 3
        
        # LTX should never modify composition or geometry
        assert data["composition_unchanged"] == True
        assert data["geometry_unchanged"] == True
        
        assert "enhancements_applied" in data
        assert "texture" in data["enhancements_applied"]
        
        print(f"✓ LTX refinement applied {len(data['enhancements_applied'])} enhancements")
    
    def test_polish_frames_minimal(self):
        """POST /api/creatorone/refinement/polish - Minimal refinement"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/refinement/polish",
            params={
                "texture_enhancement": 0.0,
                "micro_expression_polish": False,
                "lighting_refinement": 0.0,
                "temporal_smoothing": 0.0,
                "emotion_amplification": 0.0
            },
            json=["frame_001"]  # frame_refs as body
        )
        
        assert response.status_code == 200
        
        data = response.json()
        # Even with no enhancements, composition and geometry must remain unchanged
        assert data["composition_unchanged"] == True
        assert data["geometry_unchanged"] == True
        
        print(f"✓ Minimal refinement maintains architectural laws")


class TestOutputLayer:
    """Test Output Layer (Film/VR) endpoints"""
    
    def test_encode_film_output(self):
        """POST /api/creatorone/output/encode - Film encoding
        
        Note: format, fps, codec are query params; refined_frames, resolution are body params
        """
        response = requests.post(
            f"{BASE_URL}/api/creatorone/output/encode",
            params={
                "format": "film_encode",
                "fps": 24,
                "codec": "h264"
            },
            json={
                "refined_frames": ["refined_001", "refined_002"],
                "resolution": [1920, 1080]
            }
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert "request_id" in data
        assert data["format"] == "film"
        assert data["resolution"] == [1920, 1080]
        assert data["fps"] == 24
        assert data["codec"] == "h264"
        
        # LAW 5: Output layers cannot modify generation
        assert data["content_modified"] == False
        
        print(f"✓ Film encoding complete - content NOT modified (Law 5)")
    
    def test_encode_vr_output(self):
        """POST /api/creatorone/output/encode - VR projection
        
        Note: format and vr_runtime are query params, refined_frames and resolution are body params
        """
        response = requests.post(
            f"{BASE_URL}/api/creatorone/output/encode",
            params={
                "format": "vr_openxr",
                "vr_runtime": "monado"
            },
            json={
                "refined_frames": ["refined_001", "refined_002"],
                "resolution": [1920, 1080]
            }
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["format"] == "vr"
        assert data["runtime"] == "monado"
        
        # LAW 6: VR is display-only
        assert data["scene_modified"] == False
        assert data["camera_modified"] == False
        assert data["memory_touched"] == False
        
        print(f"✓ VR projection complete - display ONLY (Laws 5, 6, 7)")
    
    def test_get_output_formats(self):
        """GET /api/creatorone/output/formats - Returns output format options"""
        response = requests.get(f"{BASE_URL}/api/creatorone/output/formats")
        
        assert response.status_code == 200
        
        data = response.json()
        assert "formats" in data
        
        format_ids = [f["id"] for f in data["formats"]]
        assert "film_encode" in format_ids
        assert "vr_openxr" in format_ids
        
        # Verify VR rules are documented
        vr_format = next(f for f in data["formats"] if f["id"] == "vr_openxr")
        assert "vr_rules" in vr_format
        assert len(vr_format["vr_rules"]) > 0
        
        print(f"✓ Output formats returned with VR rules documented")


class TestPipelineExecution:
    """Test full pipeline execution"""
    
    def test_execute_full_pipeline_action(self):
        """POST /api/creatorone/pipeline/execute - Full action pipeline"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/pipeline/execute",
            json={
                "user_input": "Epic battle scene with explosions and debris",
                "duration_seconds": 20.0,
                "requirements": {"physics": True, "3d_environment": True},
                "output_format": "film_encode"
            }
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert "pipeline_id" in data
        assert "stages" in data
        assert "success" in data
        assert data["success"] == True
        
        # Verify pipeline stages are in correct order
        stage_layers = [s["layer"] for s in data["stages"]]
        
        # Authority should be first
        assert stage_layers[0] == "authority"
        
        # Memory should be second
        assert stage_layers[1] == "memory"
        
        # Output should be last
        assert stage_layers[-1] == "output"
        
        # With physics requirement, Blender should be included
        has_blender = any(s["engine"] == "blender" for s in data["stages"])
        assert has_blender, "Blender should be in pipeline for physics scene"
        
        print(f"✓ Full pipeline executed with {len(data['stages'])} stages")
    
    def test_execute_full_pipeline_dialogue(self):
        """POST /api/creatorone/pipeline/execute - Dialogue pipeline without physics"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/pipeline/execute",
            json={
                "user_input": "Two characters have a conversation about their past",
                "duration_seconds": 15.0,
                "requirements": {},
                "output_format": "film_encode"
            }
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["success"] == True
        
        # Verify correct intent interpretation
        authority_stage = next(s for s in data["stages"] if s["layer"] == "authority")
        assert authority_stage["result"]["intent"] == "dialogue"
        
        print(f"✓ Dialogue pipeline executed correctly")
    
    def test_execute_pipeline_vr_output(self):
        """POST /api/creatorone/pipeline/execute - VR output format"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/pipeline/execute",
            json={
                "user_input": "Immersive landscape scene",
                "duration_seconds": 10.0,
                "requirements": {},
                "output_format": "vr_openxr"
            }
        )
        
        assert response.status_code == 200
        
        data = response.json()
        assert data["success"] == True
        
        # Verify VR output stage
        output_stage = next(s for s in data["stages"] if s["layer"] == "output")
        assert output_stage["engine"] == "vr_openxr"
        
        print(f"✓ VR output pipeline executed")
    
    def test_get_pipeline_diagram(self):
        """GET /api/creatorone/pipeline/diagram - Pipeline visualization"""
        response = requests.get(f"{BASE_URL}/api/creatorone/pipeline/diagram")
        
        assert response.status_code == 200
        
        data = response.json()
        assert "diagram" in data
        assert "flow" in data
        
        # Verify flow order
        expected_flow = [
            "CreatorOne (Authority)",
            "FramePack (Memory)",
            "Blender (Physical Reality)",
            "WAN/UniAnimate (Performance)",
            "LTX (Refinement)",
            "Output (Film/VR)"
        ]
        
        assert data["flow"] == expected_flow
        
        print(f"✓ Pipeline diagram returned with correct flow")


class TestRoutingLogic:
    """Test routing logic for different intents and requirements"""
    
    def test_action_routes_to_wan(self):
        """Action intent should route to WAN engine"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/authority/decide",
            json={
                "user_input": "Chase scene with cars crashing",
                "duration_seconds": 10.0,
                "requirements": {}
            }
        )
        
        data = response.json()
        assert data["interpreted_intent"] == "action"
        assert "wan" in data["engines_to_activate"]
        
        print(f"✓ Action correctly routes to WAN")
    
    def test_dialogue_routes_to_unianimate(self):
        """Dialogue intent should route to UniAnimate engine"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/authority/decide",
            json={
                "user_input": "The character speaks to the camera",
                "duration_seconds": 10.0,
                "requirements": {}
            }
        )
        
        data = response.json()
        assert data["interpreted_intent"] == "dialogue"
        assert "unianimate" in data["engines_to_activate"]
        
        print(f"✓ Dialogue correctly routes to UniAnimate")
    
    def test_physics_activates_blender(self):
        """Physics requirement should activate Blender"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/authority/decide",
            json={
                "user_input": "Simple scene",
                "duration_seconds": 10.0,
                "requirements": {"physics": True}
            }
        )
        
        data = response.json()
        assert "blender" in data["engines_to_activate"]
        
        print(f"✓ Physics requirement activates Blender")
    
    def test_3d_environment_activates_blender(self):
        """3D environment requirement should activate Blender"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/authority/decide",
            json={
                "user_input": "Simple scene",
                "duration_seconds": 10.0,
                "requirements": {"3d_environment": True}
            }
        )
        
        data = response.json()
        assert "blender" in data["engines_to_activate"]
        
        print(f"✓ 3D environment requirement activates Blender")
    
    def test_complex_camera_activates_blender(self):
        """Complex camera requirement should activate Blender"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/authority/decide",
            json={
                "user_input": "Simple scene",
                "duration_seconds": 10.0,
                "requirements": {"complex_camera": True}
            }
        )
        
        data = response.json()
        assert "blender" in data["engines_to_activate"]
        
        print(f"✓ Complex camera requirement activates Blender")
    
    def test_ltx_always_in_pipeline(self):
        """LTX refinement should always be in the pipeline"""
        response = requests.post(
            f"{BASE_URL}/api/creatorone/authority/decide",
            json={
                "user_input": "Any scene description",
                "duration_seconds": 10.0,
                "requirements": {}
            }
        )
        
        data = response.json()
        assert "ltx" in data["engines_to_activate"]
        
        print(f"✓ LTX always included in pipeline")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
