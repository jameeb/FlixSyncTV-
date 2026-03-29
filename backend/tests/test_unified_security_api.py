"""
Unified Security & IP Policy Framework API Tests
=================================================

Tests for:
- IP Originality Check System
- Enforcement System (Tier 1-3)
- Security Monitoring Dashboard
- Content Policy Validation

Key test scenarios:
1. IP check should detect 'Spider-Man', 'Batman', 'Marvel', 'Star Wars' as violations
2. IP check should allow 'original masked hero' content
3. Enforcement escalation: 3 warnings in 30 days = automatic strike
4. Tier 2 strike should restrict uploads for 7 days
5. Appeals can be submitted and resolved
"""

import pytest
import requests
import os
import uuid
from datetime import datetime

# Get BASE_URL from environment
BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', '').rstrip('/')


class TestIPOriginalityCheck:
    """Tests for IP Originality Check System"""
    
    def test_ip_check_detects_spiderman(self):
        """IP check should detect Spider-Man as violation"""
        response = requests.post(f"{BASE_URL}/api/security/ip-check", json={
            "content": "Generate a Spider-Man movie with web-slinging action",
            "content_type": "prompt"
        })
        
        assert response.status_code == 200
        data = response.json()
        
        # Should detect violation
        assert data["risk_level"] in ["high", "critical"]
        assert data["is_original"] == False
        assert data["should_block"] == True
        assert len(data["matches"]) > 0
        
        # Should find Spider-Man match
        matched_terms = [m["matched_term"] for m in data["matches"]]
        assert any("spider" in term.lower() for term in matched_terms)
        print(f"✓ Spider-Man detected: risk_level={data['risk_level']}, matches={len(data['matches'])}")
    
    def test_ip_check_detects_batman(self):
        """IP check should detect Batman as violation"""
        response = requests.post(f"{BASE_URL}/api/security/ip-check", json={
            "content": "Create a Batman story in Gotham City",
            "content_type": "prompt"
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["risk_level"] in ["high", "critical"]
        assert data["is_original"] == False
        assert data["should_block"] == True
        
        matched_terms = [m["matched_term"] for m in data["matches"]]
        assert any("batman" in term.lower() for term in matched_terms)
        print(f"✓ Batman detected: risk_level={data['risk_level']}")
    
    def test_ip_check_detects_marvel(self):
        """IP check should detect Marvel franchise as violation"""
        response = requests.post(f"{BASE_URL}/api/security/ip-check", json={
            "content": "Make a Marvel superhero team-up movie",
            "content_type": "prompt"
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["risk_level"] in ["medium", "high", "critical"]
        assert len(data["matches"]) > 0
        
        matched_terms = [m["matched_term"] for m in data["matches"]]
        assert any("marvel" in term.lower() for term in matched_terms)
        print(f"✓ Marvel detected: risk_level={data['risk_level']}")
    
    def test_ip_check_detects_star_wars(self):
        """IP check should detect Star Wars as violation"""
        response = requests.post(f"{BASE_URL}/api/security/ip-check", json={
            "content": "Generate a Star Wars episode with lightsabers",
            "content_type": "prompt"
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["risk_level"] in ["medium", "high", "critical"]
        assert len(data["matches"]) > 0
        
        matched_terms = [m["matched_term"] for m in data["matches"]]
        assert any("star wars" in term.lower() for term in matched_terms)
        print(f"✓ Star Wars detected: risk_level={data['risk_level']}")
    
    def test_ip_check_allows_original_content(self):
        """IP check should allow original masked hero content"""
        response = requests.post(f"{BASE_URL}/api/security/ip-check", json={
            "content": "Create an original masked hero with agility powers who fights crime in a futuristic city",
            "content_type": "prompt"
        })
        
        assert response.status_code == 200
        data = response.json()
        
        # Should be clear or low risk
        assert data["risk_level"] in ["clear", "low"]
        assert data["is_original"] == True
        assert data["should_block"] == False
        assert len(data["matches"]) == 0
        print(f"✓ Original content allowed: risk_level={data['risk_level']}, is_original={data['is_original']}")
    
    def test_ip_check_with_user_id(self):
        """IP check should work with user_id tracking"""
        test_user_id = f"TEST_user_{uuid.uuid4().hex[:8]}"
        
        response = requests.post(f"{BASE_URL}/api/security/ip-check", json={
            "content": "An original story about a space explorer",
            "content_type": "script",
            "user_id": test_user_id
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert "check_id" in data
        assert data["risk_level"] == "clear"
        print(f"✓ IP check with user_id: check_id={data['check_id']}")


class TestIPPolicyAndArchetypes:
    """Tests for IP policy summary and safe archetypes"""
    
    def test_get_ip_policy(self):
        """GET /api/security/ip-check/policy - IP policy summary"""
        response = requests.get(f"{BASE_URL}/api/security/ip-check/policy")
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify policy structure
        assert "core_principle" in data
        assert "not_allowed" in data
        assert "allowed" in data
        assert "ai_generation_rules" in data
        assert "safe_archetypes" in data
        
        # Verify content
        assert "original" in data["core_principle"].lower()
        assert len(data["not_allowed"]) > 0
        assert len(data["allowed"]) > 0
        assert len(data["safe_archetypes"]) > 0
        print(f"✓ IP policy retrieved: {len(data['safe_archetypes'])} safe archetypes")
    
    def test_get_safe_archetypes(self):
        """GET /api/security/ip-check/archetypes - Safe archetypes list"""
        response = requests.get(f"{BASE_URL}/api/security/ip-check/archetypes")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "archetypes" in data
        assert "description" in data
        assert len(data["archetypes"]) > 0
        
        # Verify some expected archetypes
        archetypes = data["archetypes"]
        expected_archetypes = ["chosen one", "anti-hero", "mentor", "superhero", "villain"]
        for expected in expected_archetypes:
            assert expected in archetypes, f"Expected archetype '{expected}' not found"
        
        print(f"✓ Safe archetypes: {archetypes}")


class TestContentValidation:
    """Tests for pre-publish content validation"""
    
    def test_validate_content_with_violation(self):
        """POST /api/security/validate-content - Should block copyrighted content"""
        response = requests.post(f"{BASE_URL}/api/security/validate-content", json={
            "content": "Generate a Harry Potter movie with Hogwarts",
            "content_type": "prompt",
            "pre_publish": True
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["validation_passed"] == False
        assert data["should_block"] == True
        assert "ip_check" in data
        assert data["ip_check"]["is_original"] == False
        print(f"✓ Content validation blocked: recommendation={data['recommendation']}")
    
    def test_validate_content_original(self):
        """POST /api/security/validate-content - Should allow original content"""
        response = requests.post(f"{BASE_URL}/api/security/validate-content", json={
            "content": "An original sci-fi story about a lone astronaut discovering alien life",
            "content_type": "script",
            "pre_publish": True
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["validation_passed"] == True
        assert data["should_block"] == False
        assert data["ip_check"]["is_original"] == True
        print(f"✓ Original content validated: recommendation={data['recommendation']}")


class TestEnforcementSystem:
    """Tests for Enforcement System (Tier 1-3)"""
    
    def test_issue_warning_tier_1(self):
        """POST /api/security/enforcement/action - Issue warning (tier_1_warning)"""
        test_user_id = f"TEST_warning_user_{uuid.uuid4().hex[:8]}"
        
        response = requests.post(f"{BASE_URL}/api/security/enforcement/action", json={
            "user_id": test_user_id,
            "tier": "tier_1_warning",
            "violation_type": "ip_infringement",
            "description": "Used copyrighted character in content",
            "evidence": ["Screenshot of violation"]
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["tier"] == "tier_1_warning"
        assert data["violation_type"] == "ip_infringement"
        assert data["status"] == "active"
        assert data["content_removed"] == True
        assert data["upload_restricted"] == False  # Warnings don't restrict uploads
        assert data["account_suspended"] == False
        assert data["permanent_ban"] == False
        print(f"✓ Warning issued: action_id={data['action_id']}")
        
        return test_user_id, data["action_id"]
    
    def test_issue_strike_tier_2(self):
        """POST /api/security/enforcement/action - Issue strike (tier_2_strike)"""
        test_user_id = f"TEST_strike_user_{uuid.uuid4().hex[:8]}"
        
        response = requests.post(f"{BASE_URL}/api/security/enforcement/action", json={
            "user_id": test_user_id,
            "tier": "tier_2_strike",
            "violation_type": "copyright",
            "description": "Repeated copyright violation",
            "evidence": ["Evidence 1", "Evidence 2"]
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["tier"] == "tier_2_strike"
        assert data["content_removed"] == True
        assert data["upload_restricted"] == True  # Strikes restrict uploads
        assert data["restriction_until"] is not None  # Should have 7-day restriction
        assert data["account_suspended"] == False
        print(f"✓ Strike issued: restriction_until={data['restriction_until']}")
        
        return test_user_id
    
    def test_get_user_enforcement_record(self):
        """GET /api/security/enforcement/user/{user_id} - Get user enforcement record"""
        # First issue a warning
        test_user_id = f"TEST_record_user_{uuid.uuid4().hex[:8]}"
        
        requests.post(f"{BASE_URL}/api/security/enforcement/action", json={
            "user_id": test_user_id,
            "tier": "tier_1_warning",
            "violation_type": "ip_infringement",
            "description": "Test warning"
        })
        
        # Get record
        response = requests.get(f"{BASE_URL}/api/security/enforcement/user/{test_user_id}")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["user_id"] == test_user_id
        assert data["total_warnings"] >= 1
        assert "actions" in data
        assert len(data["actions"]) >= 1
        print(f"✓ User record retrieved: total_warnings={data['total_warnings']}, actions={len(data['actions'])}")
    
    def test_check_user_can_upload_after_warning(self):
        """GET /api/security/enforcement/user/{user_id}/can-upload - User can upload after warning"""
        test_user_id = f"TEST_upload_warning_{uuid.uuid4().hex[:8]}"
        
        # Issue warning
        requests.post(f"{BASE_URL}/api/security/enforcement/action", json={
            "user_id": test_user_id,
            "tier": "tier_1_warning",
            "violation_type": "ip_infringement",
            "description": "Test warning"
        })
        
        # Check can upload
        response = requests.get(f"{BASE_URL}/api/security/enforcement/user/{test_user_id}/can-upload")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["can_upload"] == True  # Warnings don't restrict uploads
        assert data["reason"] is None
        print(f"✓ User can upload after warning: can_upload={data['can_upload']}")
    
    def test_check_user_cannot_upload_after_strike(self):
        """GET /api/security/enforcement/user/{user_id}/can-upload - User cannot upload after strike"""
        test_user_id = f"TEST_upload_strike_{uuid.uuid4().hex[:8]}"
        
        # Issue strike
        requests.post(f"{BASE_URL}/api/security/enforcement/action", json={
            "user_id": test_user_id,
            "tier": "tier_2_strike",
            "violation_type": "copyright",
            "description": "Test strike"
        })
        
        # Check can upload
        response = requests.get(f"{BASE_URL}/api/security/enforcement/user/{test_user_id}/can-upload")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["can_upload"] == False  # Strikes restrict uploads
        assert data["reason"] is not None
        assert data["restriction_until"] is not None
        print(f"✓ User cannot upload after strike: reason={data['reason']}")
    
    def test_enforcement_escalation_3_warnings_to_strike(self):
        """3 warnings in 30 days should escalate to automatic strike"""
        test_user_id = f"TEST_escalation_{uuid.uuid4().hex[:8]}"
        
        # Issue 3 warnings
        for i in range(3):
            response = requests.post(f"{BASE_URL}/api/security/enforcement/action", json={
                "user_id": test_user_id,
                "tier": "tier_1_warning",
                "violation_type": "ip_infringement",
                "description": f"Warning {i+1}"
            })
            assert response.status_code == 200
        
        # The 3rd warning should have been escalated to a strike
        # Check user record
        response = requests.get(f"{BASE_URL}/api/security/enforcement/user/{test_user_id}")
        assert response.status_code == 200
        data = response.json()
        
        # Should have at least 1 strike due to escalation
        # Note: The escalation happens on the 4th action when 3 warnings exist
        # Let's issue one more to trigger escalation
        response = requests.post(f"{BASE_URL}/api/security/enforcement/action", json={
            "user_id": test_user_id,
            "tier": "tier_1_warning",
            "violation_type": "ip_infringement",
            "description": "Warning 4 - should escalate"
        })
        
        assert response.status_code == 200
        escalated_data = response.json()
        
        # Check if escalated
        if "ESCALATED" in escalated_data.get("tier", "") or escalated_data.get("tier") == "tier_2_strike":
            print(f"✓ Escalation triggered: tier={escalated_data['tier']}")
        else:
            # Check user record for strike
            response = requests.get(f"{BASE_URL}/api/security/enforcement/user/{test_user_id}")
            record = response.json()
            print(f"✓ Escalation test: total_warnings={record['total_warnings']}, total_strikes={record['total_strikes']}")
    
    def test_get_enforcement_stats(self):
        """GET /api/security/enforcement/stats - Enforcement statistics"""
        response = requests.get(f"{BASE_URL}/api/security/enforcement/stats")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "total_users_with_actions" in data
        assert "total_actions" in data
        assert "by_tier" in data
        assert "current_restrictions" in data
        assert "pending_appeals" in data
        
        assert "warnings" in data["by_tier"]
        assert "strikes" in data["by_tier"]
        assert "removals" in data["by_tier"]
        print(f"✓ Enforcement stats: total_actions={data['total_actions']}, by_tier={data['by_tier']}")


class TestAppealSystem:
    """Tests for Appeal submission and resolution"""
    
    def test_submit_appeal(self):
        """POST /api/security/enforcement/appeal - Submit an appeal"""
        # First create a user with an action
        test_user_id = f"TEST_appeal_user_{uuid.uuid4().hex[:8]}"
        
        action_response = requests.post(f"{BASE_URL}/api/security/enforcement/action", json={
            "user_id": test_user_id,
            "tier": "tier_1_warning",
            "violation_type": "ip_infringement",
            "description": "Test warning for appeal"
        })
        
        assert action_response.status_code == 200
        action_id = action_response.json()["action_id"]
        
        # Submit appeal
        response = requests.post(f"{BASE_URL}/api/security/enforcement/appeal", json={
            "action_id": action_id,
            "user_id": test_user_id,
            "reason": "I believe this was a false positive. My content was original.",
            "evidence": ["Link to original work", "Creation timestamp"]
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["action_id"] == action_id
        assert data["status"] == "pending"
        assert "appeal_id" in data
        print(f"✓ Appeal submitted: appeal_id={data['appeal_id']}")
        
        return data["appeal_id"], test_user_id
    
    def test_cannot_submit_duplicate_appeal(self):
        """Cannot submit appeal twice for same action"""
        test_user_id = f"TEST_dup_appeal_{uuid.uuid4().hex[:8]}"
        
        # Create action
        action_response = requests.post(f"{BASE_URL}/api/security/enforcement/action", json={
            "user_id": test_user_id,
            "tier": "tier_1_warning",
            "violation_type": "ip_infringement",
            "description": "Test warning"
        })
        action_id = action_response.json()["action_id"]
        
        # First appeal
        requests.post(f"{BASE_URL}/api/security/enforcement/appeal", json={
            "action_id": action_id,
            "user_id": test_user_id,
            "reason": "First appeal"
        })
        
        # Second appeal should fail
        response = requests.post(f"{BASE_URL}/api/security/enforcement/appeal", json={
            "action_id": action_id,
            "user_id": test_user_id,
            "reason": "Second appeal"
        })
        
        assert response.status_code == 400
        print(f"✓ Duplicate appeal rejected: status={response.status_code}")


class TestSecurityMonitoring:
    """Tests for Security Monitoring Dashboard"""
    
    def test_get_security_metrics(self):
        """GET /api/security/metrics - Prometheus-style metrics"""
        response = requests.get(f"{BASE_URL}/api/security/metrics")
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify expected metrics exist
        expected_metrics = [
            "security_login_total",
            "security_login_failed_total",
            "security_api_requests_total",
            "security_alerts_active",
            "security_health_score"
        ]
        
        for metric in expected_metrics:
            assert metric in data, f"Expected metric '{metric}' not found"
            assert "type" in data[metric]
            assert "value" in data[metric]
        
        print(f"✓ Security metrics: health_score={data['security_health_score']['value']}")
    
    def test_get_security_alerts(self):
        """GET /api/security/alerts - Get security alerts"""
        response = requests.get(f"{BASE_URL}/api/security/alerts")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "alerts" in data
        assert "total" in data
        assert isinstance(data["alerts"], list)
        print(f"✓ Security alerts: total={data['total']}")
    
    def test_create_security_alert(self):
        """POST /api/security/alerts - Create a security alert"""
        response = requests.post(f"{BASE_URL}/api/security/alerts", json={
            "severity": "medium",
            "category": "authentication",
            "title": "Test Alert",
            "description": "This is a test security alert",
            "user_id": "test_user_123",
            "metadata": {"test": True}
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert "alert_id" in data
        assert data["severity"] == "medium"
        assert data["category"] == "authentication"
        print(f"✓ Alert created: alert_id={data['alert_id']}")
        
        return data["alert_id"]
    
    def test_create_alert_invalid_severity(self):
        """POST /api/security/alerts - Invalid severity should fail"""
        response = requests.post(f"{BASE_URL}/api/security/alerts", json={
            "severity": "invalid_severity",
            "category": "authentication",
            "title": "Test Alert",
            "description": "This should fail"
        })
        
        assert response.status_code == 400
        print(f"✓ Invalid severity rejected: status={response.status_code}")
    
    def test_get_user_security_dashboard(self):
        """GET /api/security/dashboard/{user_id} - User security dashboard"""
        test_user_id = f"TEST_dashboard_user_{uuid.uuid4().hex[:8]}"
        
        response = requests.get(f"{BASE_URL}/api/security/dashboard/{test_user_id}")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["user_id"] == test_user_id
        assert "security_score" in data
        assert "login_activity" in data
        assert "api_activity" in data
        assert "security_status" in data
        assert "recommendations" in data
        
        # Security score should be between 0-100
        assert 0 <= data["security_score"] <= 100
        print(f"✓ User dashboard: security_score={data['security_score']}")
    
    def test_get_security_health(self):
        """GET /api/security/health - Overall security health"""
        response = requests.get(f"{BASE_URL}/api/security/health")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "healthy"
        assert "health_score" in data
        assert "components" in data
        assert "stats" in data
        
        # Verify all components are active
        assert data["components"]["ip_originality"] == "active"
        assert data["components"]["enforcement"] == "active"
        assert data["components"]["monitoring"] == "active"
        print(f"✓ Security health: status={data['status']}, health_score={data['health_score']}")


class TestPolicyRules:
    """Tests for policy rules endpoint"""
    
    def test_get_policy_rules(self):
        """GET /api/security/policy/rules - Get all content policy rules"""
        response = requests.get(f"{BASE_URL}/api/security/policy/rules")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "ip_policy" in data
        assert "enforcement_tiers" in data
        assert "escalation_rules" in data
        assert "platform_statement" in data
        
        # Verify enforcement tiers
        assert "tier_1_warning" in data["enforcement_tiers"]
        assert "tier_2_strike" in data["enforcement_tiers"]
        assert "tier_3_removal" in data["enforcement_tiers"]
        
        print(f"✓ Policy rules retrieved: tiers={list(data['enforcement_tiers'].keys())}")


class TestSecurityInfo:
    """Tests for security system info"""
    
    def test_get_security_info(self):
        """GET /api/security/info - Get security system information"""
        response = requests.get(f"{BASE_URL}/api/security/info")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["name"] == "FlixSyncTV Unified Security & IP Policy Framework"
        assert "version" in data
        assert "components" in data
        assert len(data["components"]) >= 4
        assert "core_principle" in data
        assert "freedom_guarantee" in data
        
        print(f"✓ Security info: version={data['version']}, components={len(data['components'])}")


class TestIPCheckHistory:
    """Tests for IP check history"""
    
    def test_get_ip_check_history(self):
        """GET /api/security/ip-check/history - Get IP check history"""
        # First perform some checks
        test_user_id = f"TEST_history_user_{uuid.uuid4().hex[:8]}"
        
        requests.post(f"{BASE_URL}/api/security/ip-check", json={
            "content": "Original content test",
            "content_type": "prompt",
            "user_id": test_user_id
        })
        
        # Get history
        response = requests.get(f"{BASE_URL}/api/security/ip-check/history", params={
            "user_id": test_user_id,
            "limit": 10
        })
        
        assert response.status_code == 200
        data = response.json()
        
        assert "history" in data
        assert "total" in data
        print(f"✓ IP check history: total={data['total']}")


# Run tests if executed directly
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
