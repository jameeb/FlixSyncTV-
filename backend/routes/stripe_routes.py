"""
Stripe Payment Routes for CreativeSync Monetization
Handles subscriptions, creator payouts, and platform payments
"""

from fastapi import APIRouter, HTTPException, Request, Header
from pydantic import BaseModel
from typing import Optional, Dict, List
import os
import logging
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/payments", tags=["Payments"])

# Get Stripe API Key (use live key)
STRIPE_API_KEY = os.environ.get('STRIPE_LIVE_KEY') or os.environ.get('STRIPE_SECRET_KEY')

# Subscription Plans - Fixed pricing defined on backend
SUBSCRIPTION_PLANS = {
    # FlixSyncTV viewer plans. Same prices, names and screens as the plans page
    # (models/subscription_plans.py and the site): Basic 5.99, Plus 9.99, Premium 14.99.
    "viewer_basic": {
        "name": "Basic",
        "amount": 5.99,
        "currency": "usd",
        "description": "Ad-free FlixSyncTV in Full HD",
        "features": ["Ad-free streaming", "HD 1080p", "2 devices", "Live TV included"]
    },
    "viewer_plus": {
        "name": "Plus",
        "amount": 9.99,
        "currency": "usd",
        "description": "4K for titles made in 4K, on more screens",
        "features": ["Ad-free streaming", "4K Ultra HD", "4 devices", "Live TV included", "Offline downloads (coming soon)"]
    },
    "viewer_premium": {
        "name": "Premium",
        "amount": 14.99,
        "currency": "usd",
        "description": "Everything, plus early access to FlixSyncTV Originals",
        "features": ["Ad-free streaming", "4K Ultra HD", "8 devices", "Live TV included", "Offline downloads (coming soon)", "Early access to FlixSyncTV Originals"]
    },
    # CreatorOne Studios plans (owner's sheet, Dec 24 2026). Basic is free (no checkout).
    # Ultimate is invite-only: monthly checkout needs an invite or the unlock; annual auto-unlocks.
    "creator_pro": {
        "name": "CreatorOne Studios Pro",
        "amount": 14.99,
        "currency": "usd",
        "interval": "month",
        "description": "255 credits a month (~4h 15m of final video)",
        "features": ["255 credits/month", "CreatorOne & Realtimeone", "EasyEdit & RealTimeEasyEdit",
                     "Unlimited images with PictureMe", "Filmhub + FlixSyncTV exports", "Season Maker / Movie Maker",
                     "OmniAnime / PanelVerse 60 min/week"]
    },
    "creator_premium": {
        "name": "CreatorOne Studios Premium",
        "amount": 39.99,
        "currency": "usd",
        "interval": "month",
        "description": "400 credits a month (~6h 40m of final video)",
        "features": ["400 credits/month", "CreatorOne & Realtimeone", "EasyEdit & RealTimeEasyEdit",
                     "Unlimited images with PictureMe", "Filmhub + FlixSyncTV exports",
                     "Public Mode / Season Maker / Movie Maker / Reality TV Show Maker / Pipeline Studio",
                     "OmniAnime / PanelVerse / CineVerse full access"]
    },
    "creator_premium_annual": {
        "name": "CreatorOne Studios Premium (annual)",
        "amount": 479.88,
        "currency": "usd",
        "interval": "year",
        "description": "Premium billed yearly",
        "features": ["Same as Premium, billed yearly"]
    },
    "creator_ultimate": {
        "name": "CreatorOne Studios Ultimate",
        "amount": 99.99,
        "currency": "usd",
        "interval": "month",
        "invite_only": True,
        "description": "480 credits a month (~8h of final video). Invite-only.",
        "features": ["480 credits/month", "Full AI Studio", "Max GPU priority", "Unlimited images with PictureMe",
                     "Filmhub + FlixSyncTV exports", "OmniAnime / PanelVerse / CineVerse full access", "SkyReel + LongLive"]
    },
    "creator_ultimate_annual": {
        "name": "CreatorOne Studios Ultimate (annual)",
        "amount": 1199.88,
        "currency": "usd",
        "interval": "year",
        "description": "Ultimate billed yearly (annual auto-unlocks Ultimate)",
        "features": ["Same as Ultimate, billed yearly", "Auto-unlocked"]
    }
}


class CheckoutRequest(BaseModel):
    plan_id: str
    origin_url: str
    user_email: Optional[str] = None
    metadata: Optional[Dict[str, str]] = None


class DonationRequest(BaseModel):
    creator_id: str
    amount: float
    origin_url: str
    donor_email: Optional[str] = None
    message: Optional[str] = None


@router.get("/plans")
async def get_subscription_plans():
    """Get all available subscription plans"""
    return {
        "plans": [
            {
                "id": plan_id,
                **plan_data
            }
            for plan_id, plan_data in SUBSCRIPTION_PLANS.items()
        ]
    }


@router.post("/checkout/subscription")
async def create_subscription_checkout(request: CheckoutRequest, http_request: Request):
    """Create a Stripe checkout session for subscription"""
    try:
        from emergentintegrations.payments.stripe.checkout import (
            StripeCheckout, CheckoutSessionRequest
        )
        from db import db
        
        # Validate plan exists
        if request.plan_id not in SUBSCRIPTION_PLANS:
            raise HTTPException(status_code=400, detail="Invalid subscription plan")
        
        plan = SUBSCRIPTION_PLANS[request.plan_id]

        # Ultimate (monthly) is invite-only: an invite or the one-time unlock is needed.
        # Annual billing auto-unlocks it.
        if request.plan_id == "creator_ultimate":
            from models.creator_subscription_plans import can_subscribe, CreatorTier
            buyer = await db.users.find_one({"email": request.user_email}, {"_id": 0, "password": 0}) if request.user_email else None
            if not can_subscribe(buyer, CreatorTier.ULTIMATE, "monthly"):
                raise HTTPException(status_code=403, detail="Ultimate is invite-only. It opens with an invite, the one-time unlock, or annual billing.")
        
        # Build URLs from provided origin
        success_url = f"{request.origin_url}/payment/success?session_id={{CHECKOUT_SESSION_ID}}"
        cancel_url = f"{request.origin_url}/payment/cancel"
        
        # Setup webhook URL
        host_url = str(http_request.base_url).rstrip('/')
        webhook_url = f"{host_url}/api/payments/webhook/stripe"
        
        # Initialize Stripe
        stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=webhook_url)
        
        # Create metadata
        metadata = {
            "plan_id": request.plan_id,
            "plan_name": plan["name"],
            "type": "subscription",
            **(request.metadata or {})
        }
        if request.user_email:
            metadata["user_email"] = request.user_email
        
        # Create checkout session
        checkout_request = CheckoutSessionRequest(
            amount=float(plan["amount"]),
            currency=plan["currency"],
            success_url=success_url,
            cancel_url=cancel_url,
            metadata=metadata
        )
        
        session = await stripe_checkout.create_checkout_session(checkout_request)
        
        # Create payment transaction record
        transaction = {
            "session_id": session.session_id,
            "type": "subscription",
            "plan_id": request.plan_id,
            "plan_name": plan["name"],
            "amount": plan["amount"],
            "currency": plan["currency"],
            "user_email": request.user_email,
            "payment_status": "pending",
            "status": "initiated",
            "metadata": metadata,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        
        await db.payment_transactions.insert_one(transaction)
        
        logger.info(f"Created checkout session {session.session_id} for plan {request.plan_id}")
        
        return {
            "checkout_url": session.url,
            "session_id": session.session_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create checkout: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Payment initialization failed: {str(e)}")


@router.post("/checkout/donation")
async def create_donation_checkout(request: DonationRequest, http_request: Request):
    """Create a Stripe checkout session for creator donation/tip"""
    try:
        from emergentintegrations.payments.stripe.checkout import (
            StripeCheckout, CheckoutSessionRequest
        )
        from db import db
        
        # Validate amount
        if request.amount < 1.00:
            raise HTTPException(status_code=400, detail="Minimum donation is $1.00")
        if request.amount > 500.00:
            raise HTTPException(status_code=400, detail="Maximum donation is $500.00")
        
        # Build URLs
        success_url = f"{request.origin_url}/payment/success?session_id={{CHECKOUT_SESSION_ID}}"
        cancel_url = f"{request.origin_url}/payment/cancel"
        
        # Setup webhook
        host_url = str(http_request.base_url).rstrip('/')
        webhook_url = f"{host_url}/api/payments/webhook/stripe"
        
        # Initialize Stripe
        stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=webhook_url)
        
        # Create metadata
        metadata = {
            "creator_id": request.creator_id,
            "type": "donation",
            "message": request.message or ""
        }
        if request.donor_email:
            metadata["donor_email"] = request.donor_email
        
        # Create checkout session
        checkout_request = CheckoutSessionRequest(
            amount=float(request.amount),
            currency="usd",
            success_url=success_url,
            cancel_url=cancel_url,
            metadata=metadata
        )
        
        session = await stripe_checkout.create_checkout_session(checkout_request)
        
        # Create transaction record
        transaction = {
            "session_id": session.session_id,
            "type": "donation",
            "creator_id": request.creator_id,
            "amount": request.amount,
            "currency": "usd",
            "donor_email": request.donor_email,
            "message": request.message,
            "payment_status": "pending",
            "status": "initiated",
            "metadata": metadata,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        
        await db.payment_transactions.insert_one(transaction)
        
        logger.info(f"Created donation checkout {session.session_id} for creator {request.creator_id}")
        
        return {
            "checkout_url": session.url,
            "session_id": session.session_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create donation checkout: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Payment initialization failed: {str(e)}")


@router.get("/status/{session_id}")
async def get_payment_status(session_id: str, http_request: Request):
    """Get the status of a payment session"""
    try:
        from emergentintegrations.payments.stripe.checkout import StripeCheckout
        from db import db
        
        host_url = str(http_request.base_url).rstrip('/')
        webhook_url = f"{host_url}/api/payments/webhook/stripe"
        
        stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=webhook_url)
        
        # Get status from Stripe
        status = await stripe_checkout.get_checkout_status(session_id)
        
        # Update transaction in database
        update_data = {
            "payment_status": status.payment_status,
            "status": status.status,
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        
        # If payment is complete, mark as processed
        if status.payment_status == "paid":
            # Check if already processed to prevent duplicate processing
            existing = await db.payment_transactions.find_one({
                "session_id": session_id,
                "processed": True
            })
            
            if not existing:
                update_data["processed"] = True
                update_data["paid_at"] = datetime.now(timezone.utc).isoformat()
                
                # Get transaction details for post-payment processing
                transaction = await db.payment_transactions.find_one({"session_id": session_id})
                
                if transaction:
                    # Handle subscription activation
                    if transaction.get("type") == "subscription":
                        await handle_subscription_activated(db, transaction)
                    
                    # Handle donation to creator
                    elif transaction.get("type") == "donation":
                        await handle_donation_received(db, transaction)
        
        await db.payment_transactions.update_one(
            {"session_id": session_id},
            {"$set": update_data}
        )
        
        return {
            "session_id": session_id,
            "status": status.status,
            "payment_status": status.payment_status,
            "amount": status.amount_total / 100,  # Convert from cents
            "currency": status.currency
        }
        
    except Exception as e:
        logger.error(f"Failed to get payment status: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get payment status: {str(e)}")


@router.post("/webhook/stripe")
async def stripe_webhook(request: Request):
    """Handle Stripe webhooks"""
    try:
        from emergentintegrations.payments.stripe.checkout import StripeCheckout
        from db import db
        
        body = await request.body()
        signature = request.headers.get("Stripe-Signature")
        
        host_url = str(request.base_url).rstrip('/')
        webhook_url = f"{host_url}/api/payments/webhook/stripe"
        
        stripe_checkout = StripeCheckout(api_key=STRIPE_API_KEY, webhook_url=webhook_url)
        
        webhook_response = await stripe_checkout.handle_webhook(body, signature)
        
        logger.info(f"Webhook received: {webhook_response.event_type} for session {webhook_response.session_id}")
        
        # Update transaction based on webhook
        if webhook_response.payment_status == "paid":
            await db.payment_transactions.update_one(
                {"session_id": webhook_response.session_id},
                {"$set": {
                    "payment_status": "paid",
                    "status": "complete",
                    "webhook_received_at": datetime.now(timezone.utc).isoformat()
                }}
            )
        
        return {"received": True}
        
    except Exception as e:
        logger.error(f"Webhook error: {str(e)}")
        return {"received": True, "error": str(e)}


async def handle_subscription_activated(db, transaction):
    """Handle post-payment subscription activation"""
    try:
        user_email = transaction.get("user_email")
        plan_id = transaction.get("plan_id")
        
        if user_email and plan_id:
            # Update user subscription status
            await db.users.update_one(
                {"email": user_email},
                {"$set": {
                    "subscription": {
                        "plan_id": plan_id,
                        "status": "active",
                        "started_at": datetime.now(timezone.utc).isoformat()
                    }
                }}
            )
            logger.info(f"Activated subscription {plan_id} for {user_email}")
            
    except Exception as e:
        logger.error(f"Failed to activate subscription: {str(e)}")


async def handle_donation_received(db, transaction):
    """Handle donation to creator"""
    try:
        creator_id = transaction.get("creator_id")
        amount = transaction.get("amount", 0)
        
        if creator_id and amount > 0:
            # Calculate creator share (70% to creator, 30% platform)
            creator_share = amount * 0.70
            
            # Add to creator's pending balance
            await db.creator_balances.update_one(
                {"creator_id": creator_id},
                {
                    "$inc": {"pending_balance": creator_share, "total_donations": amount},
                    "$setOnInsert": {"creator_id": creator_id, "available_balance": 0}
                },
                upsert=True
            )
            
            logger.info(f"Added ${creator_share:.2f} to creator {creator_id}'s balance")
            
    except Exception as e:
        logger.error(f"Failed to process donation: {str(e)}")


@router.get("/transactions")
async def get_user_transactions(user_email: str):
    """Get payment history for a user"""
    try:
        from db import db
        
        transactions = await db.payment_transactions.find(
            {"user_email": user_email},
            {"_id": 0}
        ).sort("created_at", -1).to_list(50)
        
        return {"transactions": transactions}
        
    except Exception as e:
        logger.error(f"Failed to get transactions: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get transactions")


@router.get("/creator/balance/{creator_id}")
async def get_creator_balance(creator_id: str):
    """Get creator's current balance and earnings"""
    try:
        from db import db
        
        balance = await db.creator_balances.find_one(
            {"creator_id": creator_id},
            {"_id": 0}
        )
        
        if not balance:
            balance = {
                "creator_id": creator_id,
                "pending_balance": 0,
                "available_balance": 0,
                "total_donations": 0
            }
        
        # Get recent donations
        donations = await db.payment_transactions.find(
            {"creator_id": creator_id, "type": "donation", "payment_status": "paid"},
            {"_id": 0}
        ).sort("created_at", -1).to_list(10)
        
        return {
            "balance": balance,
            "recent_donations": donations
        }
        
    except Exception as e:
        logger.error(f"Failed to get creator balance: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get creator balance")
