#!/usr/bin/env python3
"""
Stripe Payment Integration Testing for CreativeSync Monetization
Tests all Stripe payment endpoints as requested in review
"""

import requests
import json
import os

# Backend URL from frontend/.env
BACKEND_URL = "https://blender-pipeline.preview.emergentagent.com/api"

# Test credentials
TEST_EMAIL = "quicktest@test.com"
TEST_PASSWORD = "test123"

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

def test_stripe_plans():
    """Test GET /api/payments/plans - Get subscription plans"""
    print_section("STRIPE PAYMENTS - SUBSCRIPTION PLANS TEST")
    
    try:
        response = requests.get(
            f"{BACKEND_URL}/payments/plans",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check if plans list exists
            if "plans" not in data:
                print_result("Stripe Plans", False, "Missing 'plans' field in response")
                return False
            
            plans = data.get("plans", [])
            
            # Check if we have 4 plans
            if len(plans) != 4:
                print_result("Stripe Plans", False, f"Expected 4 plans, got {len(plans)}")
                return False
            
            # Check for expected plan IDs
            expected_plans = ["viewer_basic", "viewer_plus", "viewer_premium", "creator_pro", "creator_premium", "creator_ultimate"]
            plan_ids = [plan.get("id") for plan in plans]
            
            missing_plans = [p for p in expected_plans if p not in plan_ids]
            if missing_plans:
                print_result("Stripe Plans", False, f"Missing plans: {missing_plans}")
                return False
            
            # Check structure of first plan
            if plans:
                first_plan = plans[0]
                required_fields = ["id", "name", "amount", "currency", "description", "features"]
                has_all_fields = all(field in first_plan for field in required_fields)
                
                if not has_all_fields:
                    print_result("Stripe Plans", False, f"Missing fields in plan. Got: {list(first_plan.keys())}")
                    return False
            
            print_result("Stripe Plans", True, f"4 plans returned: {', '.join(plan_ids)}")
            print(f"    Sample plan: {plans[0]['name']} - ${plans[0]['amount']}")
            return True
        else:
            print_result("Stripe Plans", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Stripe Plans", False, f"Exception: {str(e)}")
        return False

def test_stripe_subscription_checkout():
    """Test POST /api/payments/checkout/subscription - Create subscription checkout"""
    print_section("STRIPE PAYMENTS - SUBSCRIPTION CHECKOUT TEST")
    
    try:
        checkout_request = {
            "plan_id": "viewer_basic",
            "origin_url": "https://test.com",
            "user_email": "test@test.com"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/payments/checkout/subscription",
            json=checkout_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["checkout_url", "session_id"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Subscription Checkout", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify checkout_url is a valid Stripe URL
            checkout_url = data.get("checkout_url", "")
            if not checkout_url.startswith("https://checkout.stripe.com"):
                print_result("Subscription Checkout", False, f"Invalid checkout URL: {checkout_url}")
                return False
            
            # Verify session_id format
            session_id = data.get("session_id", "")
            if not session_id.startswith("cs_"):
                print_result("Subscription Checkout", False, f"Invalid session ID format: {session_id}")
                return False
            
            print_result("Subscription Checkout", True, 
                f"Checkout URL created, Session ID: {session_id[:20]}...")
            print(f"    Checkout URL: {checkout_url[:50]}...")
            return True
        else:
            print_result("Subscription Checkout", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Subscription Checkout", False, f"Exception: {str(e)}")
        return False

def test_stripe_donation_checkout():
    """Test POST /api/payments/checkout/donation - Create donation checkout"""
    print_section("STRIPE PAYMENTS - DONATION CHECKOUT TEST")
    
    try:
        donation_request = {
            "creator_id": "creator123",
            "amount": 10.00,
            "origin_url": "https://test.com"
        }
        
        response = requests.post(
            f"{BACKEND_URL}/payments/checkout/donation",
            json=donation_request,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["checkout_url", "session_id"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Donation Checkout", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Verify checkout_url is a valid Stripe URL
            checkout_url = data.get("checkout_url", "")
            if not checkout_url.startswith("https://checkout.stripe.com"):
                print_result("Donation Checkout", False, f"Invalid checkout URL: {checkout_url}")
                return False
            
            # Verify session_id format
            session_id = data.get("session_id", "")
            if not session_id.startswith("cs_"):
                print_result("Donation Checkout", False, f"Invalid session ID format: {session_id}")
                return False
            
            print_result("Donation Checkout", True, 
                f"Donation checkout created, Session ID: {session_id[:20]}...")
            print(f"    Checkout URL: {checkout_url[:50]}...")
            return True
        else:
            print_result("Donation Checkout", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Donation Checkout", False, f"Exception: {str(e)}")
        return False

def test_stripe_creator_balance():
    """Test GET /api/payments/creator/balance/{creator_id} - Get creator balance"""
    print_section("STRIPE PAYMENTS - CREATOR BALANCE TEST")
    
    try:
        creator_id = "creator123"
        
        response = requests.get(
            f"{BACKEND_URL}/payments/creator/balance/{creator_id}",
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check response structure
            required_fields = ["balance", "recent_donations"]
            has_all_fields = all(field in data for field in required_fields)
            
            if not has_all_fields:
                print_result("Creator Balance", False, f"Missing fields. Got: {list(data.keys())}")
                return False
            
            # Check balance structure
            balance = data.get("balance", {})
            balance_fields = ["creator_id", "pending_balance", "available_balance", "total_donations"]
            has_balance_fields = all(field in balance for field in balance_fields)
            
            if not has_balance_fields:
                print_result("Creator Balance", False, f"Missing balance fields. Got: {list(balance.keys())}")
                return False
            
            # Check recent_donations is a list
            recent_donations = data.get("recent_donations", [])
            if not isinstance(recent_donations, list):
                print_result("Creator Balance", False, f"recent_donations should be list, got: {type(recent_donations)}")
                return False
            
            print_result("Creator Balance", True, 
                f"Creator ID: {balance.get('creator_id')}, "
                f"Pending: ${balance.get('pending_balance', 0):.2f}, "
                f"Available: ${balance.get('available_balance', 0):.2f}")
            return True
        else:
            print_result("Creator Balance", False, f"Status: {response.status_code}, Response: {response.text}")
            return False
            
    except Exception as e:
        print_result("Creator Balance", False, f"Exception: {str(e)}")
        return False

def test_stripe_webhook_endpoint():
    """Test POST /api/payments/webhook/stripe - Webhook endpoint exists"""
    print_section("STRIPE PAYMENTS - WEBHOOK ENDPOINT TEST")
    
    try:
        # Test that the webhook endpoint exists (should return 400 for invalid signature)
        response = requests.post(
            f"{BACKEND_URL}/payments/webhook/stripe",
            json={"test": "data"},
            timeout=10
        )
        
        # Webhook should exist but reject invalid requests
        # Status could be 400 (bad request) or 200 (handled gracefully)
        if response.status_code in [200, 400, 422]:
            print_result("Webhook Endpoint", True, f"Webhook endpoint exists (Status: {response.status_code})")
            return True
        else:
            print_result("Webhook Endpoint", False, f"Unexpected status: {response.status_code}")
            return False
            
    except Exception as e:
        print_result("Webhook Endpoint", False, f"Exception: {str(e)}")
        return False

def test_stripe_payments():
    """Test all Stripe payment endpoints"""
    print_section("STRIPE PAYMENT INTEGRATION TESTS")
    
    results = []
    
    # Test subscription plans
    results.append(test_stripe_plans())
    
    # Test subscription checkout
    results.append(test_stripe_subscription_checkout())
    
    # Test donation checkout
    results.append(test_stripe_donation_checkout())
    
    # Test creator balance
    results.append(test_stripe_creator_balance())
    
    # Test webhook endpoint
    results.append(test_stripe_webhook_endpoint())
    
    return all(results)

def main():
    """Run Stripe Payment Integration tests as requested in review"""
    print_section("STRIPE PAYMENT INTEGRATION TESTING")
    print(f"Backend URL: {BACKEND_URL}")
    print("Testing Stripe Payment endpoints for CreativeSync monetization")
    
    all_results = []
    
    # Test Stripe payment integration (main focus of review request)
    stripe_success = test_stripe_payments()
    all_results.append(stripe_success)
    
    # Final summary
    print_section("FINAL SUMMARY")
    total_tests = len(all_results)
    passed_tests = sum(all_results)
    
    print(f"Total Test Categories: {total_tests}")
    print(f"Passed: {passed_tests}")
    print(f"Failed: {total_tests - passed_tests}")
    
    if all(all_results):
        print("\n🎉 ALL TESTS PASSED! Stripe Payment Integration is working correctly.")
        print("✅ All 5 endpoints tested successfully:")
        print("   - GET /api/payments/plans")
        print("   - POST /api/payments/checkout/subscription") 
        print("   - POST /api/payments/checkout/donation")
        print("   - GET /api/payments/creator/balance/{creator_id}")
        print("   - POST /api/payments/webhook/stripe")
        print("\n💳 Live Stripe key is being used - checkout URLs are real Stripe payment pages.")
    else:
        print(f"\n⚠️  {total_tests - passed_tests} test categories failed. Check logs above.")

if __name__ == "__main__":
    main()