from fastapi import APIRouter, HTTPException, Depends, Header
from ecosystem.common import current_admin_id, current_user_id
from typing import List, Optional
from pydantic import BaseModel
import logging
import os
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/monetization", tags=["Monetization"])

# Owner Access Configuration
OWNER_EMAIL = "knightgatetv@gmail.com"
OWNER_ACCESS_KEY = "is atomic Monetization"

class OwnerAccessRequest(BaseModel):
    email: str
    access_key: str

def verify_owner_access(email: str, access_key: str) -> bool:
    """Verify owner access credentials"""
    return email == OWNER_EMAIL and access_key == OWNER_ACCESS_KEY

class RevenueStats(BaseModel):
    total_revenue: float
    current_month_revenue: float
    subscriber_count: int
    total_views: int
    revenue_share_eligible: bool
    eligibility_reason: str

class Payout(BaseModel):
    id: str
    amount: float
    status: str
    period: str
    created_at: str
    paid_at: Optional[str]

class SubscriberManagement(BaseModel):
    subscriber_id: str
    email: str
    subscribed_at: str
    tier: str
    status: str

@router.get("/revenue", response_model=RevenueStats)
async def get_revenue_stats(creator_id: str = Depends(current_user_id)):
    """
    Get creator revenue statistics
    Revenue sharing unlocks after:
    - 500 subscribers OR
    - 10 episodes with 1k+ views each
    """
    try:
        from db import db
        
        # Mock creator ID
        
        # Get subscriber count
        # TODO: Implement actual subscriber counting
        subscriber_count = 0
        
        # Get episode stats
        # TODO: Get episodes and their view counts
        episodes_with_1k_views = 0
        total_views = 0
        
        # Check eligibility
        eligible = subscriber_count >= 500 or episodes_with_1k_views >= 10
        
        if eligible:
            eligibility_reason = "Revenue sharing enabled"
        elif subscriber_count >= 500:
            eligibility_reason = f"Unlocked via subscribers ({subscriber_count}/500)"
        elif episodes_with_1k_views >= 10:
            eligibility_reason = f"Unlocked via episodes ({episodes_with_1k_views}/10 with 1k+ views)"
        else:
            eligibility_reason = f"Need {500 - subscriber_count} more subscribers OR {10 - episodes_with_1k_views} more episodes with 1k+ views"
        
        return RevenueStats(
            total_revenue=0.0,  # TODO: Calculate from actual earnings
            current_month_revenue=0.0,
            subscriber_count=subscriber_count,
            total_views=total_views,
            revenue_share_eligible=eligible,
            eligibility_reason=eligibility_reason
        )
        
    except Exception as e:
        logger.error(f"Failed to get revenue stats: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get revenue stats")

@router.get("/payouts", response_model=List[Payout])
async def get_payouts(creator_id: str = Depends(current_user_id)):
    """
    Get creator payout history
    """
    try:
        from db import db
        
        
        # TODO: Get actual payouts from database
        payouts = []
        
        return payouts
        
    except Exception as e:
        logger.error(f"Failed to get payouts: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get payouts")

@router.get("/subscribers", response_model=List[SubscriberManagement])
async def get_subscribers(creator_id: str = Depends(current_user_id)):
    """
    Get creator's subscribers
    Creators can manage (remove) subscribers
    """
    try:
        from db import db
        
        
        # TODO: Get actual subscribers
        subscribers = []
        
        return subscribers
        
    except Exception as e:
        logger.error(f"Failed to get subscribers: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get subscribers")

@router.delete("/subscribers/{subscriber_id}")
async def remove_subscriber(subscriber_id: str, _admin: str = Depends(current_admin_id)):
    """
    Remove a subscriber from creator's channel
    """
    try:
        # Removing a subscriber is not built yet; say so instead of reporting a removal that did not happen.
        raise HTTPException(status_code=501, detail="Removing subscribers is not available yet")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to remove subscriber: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to remove subscriber")

@router.get("/analytics")
async def get_analytics():
    """
    Get detailed analytics for creator
    """
    try:
        return {
            "views_by_episode": [],
            "revenue_by_month": [],
            "subscriber_growth": [],
            "watch_time_hours": 0,
            "average_view_duration": 0,
            "engagement_rate": 0.0
        }
        
    except Exception as e:
        logger.error(f"Failed to get analytics: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get analytics")


# ==================== OWNER ACCESS ENDPOINTS ====================

@router.post("/owner/verify")
async def verify_owner(request: OwnerAccessRequest):
    """
    Verify owner access credentials for monetization dashboard
    """
    if verify_owner_access(request.email, request.access_key):
        logger.info(f"Owner access verified for {request.email}")
        return {
            "verified": True,
            "message": "Owner access granted",
            "access_level": "owner",
            "permissions": [
                "view_all_creators",
                "view_platform_revenue",
                "manage_payouts",
                "configure_revenue_share",
                "view_analytics",
                "manage_subscriptions"
            ]
        }
    else:
        logger.warning(f"Invalid owner access attempt: {request.email}")
        raise HTTPException(status_code=401, detail="Invalid owner credentials")


@router.get("/owner/platform-stats")
async def get_platform_stats(owner_email: str = Header(None, alias="X-Owner-Email"), 
                              owner_key: str = Header(None, alias="X-Owner-Key")):
    """
    Get platform-wide monetization statistics (Owner only)
    """
    if not verify_owner_access(owner_email, owner_key):
        raise HTTPException(status_code=401, detail="Owner access required")
    
    try:
        from db import db
        
        # Get all creators count
        creators_count = await db.users.count_documents({"role": "creator"})
        
        # Get all content count
        content_count = await db.content.count_documents({})
        
        return {
            "platform_revenue": {
                "total": 0.0,
                "current_month": 0.0,
                "pending_payouts": 0.0
            },
            "creators": {
                "total": creators_count,
                "eligible_for_revenue": 0,
                "pending_approval": 0
            },
            "content": {
                "total": content_count,
                "monetized": 0,
                "total_views": 0
            },
            "subscriptions": {
                "active": 0,
                "churned_this_month": 0,
                "mrr": 0.0
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get platform stats: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get platform stats")


@router.get("/owner/creators")
async def get_all_creators(owner_email: str = Header(None, alias="X-Owner-Email"),
                           owner_key: str = Header(None, alias="X-Owner-Key")):
    """
    Get all creators with their monetization status (Owner only)
    """
    if not verify_owner_access(owner_email, owner_key):
        raise HTTPException(status_code=401, detail="Owner access required")
    
    try:
        from db import db
        
        creators = await db.users.find(
            {"role": "creator"},
            {"_id": 0, "password": 0}
        ).to_list(1000)
        
        return {
            "creators": creators,
            "total": len(creators)
        }
        
    except Exception as e:
        logger.error(f"Failed to get creators: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get creators")


class RevenueShareConfig(BaseModel):
    creator_share_percent: float = 70.0
    platform_share_percent: float = 30.0
    min_payout_amount: float = 50.0
    payout_frequency: str = "monthly"


@router.post("/owner/configure-revenue-share")
async def configure_revenue_share(config: RevenueShareConfig,
                                   owner_email: str = Header(None, alias="X-Owner-Email"),
                                   owner_key: str = Header(None, alias="X-Owner-Key")):
    """
    Configure platform revenue sharing settings (Owner only)
    """
    if not verify_owner_access(owner_email, owner_key):
        raise HTTPException(status_code=401, detail="Owner access required")
    
    try:
        from db import db
        
        # Validate percentages
        if config.creator_share_percent + config.platform_share_percent != 100:
            raise HTTPException(status_code=400, detail="Revenue shares must total 100%")
        
        # Save configuration
        await db.platform_config.update_one(
            {"type": "revenue_share"},
            {"$set": {
                "type": "revenue_share",
                "creator_share_percent": config.creator_share_percent,
                "platform_share_percent": config.platform_share_percent,
                "min_payout_amount": config.min_payout_amount,
                "payout_frequency": config.payout_frequency,
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "updated_by": owner_email
            }},
            upsert=True
        )
        
        logger.info(f"Revenue share configured by owner: {config}")
        
        return {
            "message": "Revenue share configuration updated",
            "config": config.dict()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to configure revenue share: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to configure revenue share")


@router.get("/owner/revenue-config")
async def get_revenue_config(owner_email: str = Header(None, alias="X-Owner-Email"),
                              owner_key: str = Header(None, alias="X-Owner-Key")):
    """
    Get current revenue sharing configuration (Owner only)
    """
    if not verify_owner_access(owner_email, owner_key):
        raise HTTPException(status_code=401, detail="Owner access required")
    
    try:
        from db import db
        
        config = await db.platform_config.find_one(
            {"type": "revenue_share"},
            {"_id": 0}
        )
        
        if not config:
            # Return default config
            config = {
                "type": "revenue_share",
                "creator_share_percent": 70.0,
                "platform_share_percent": 30.0,
                "min_payout_amount": 50.0,
                "payout_frequency": "monthly"
            }
        
        return config
        
    except Exception as e:
        logger.error(f"Failed to get revenue config: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get revenue config")
