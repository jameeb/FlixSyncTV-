"""
Subscription Plans API Routes
"""

from fastapi import APIRouter
import logging

from models.subscription_plans import get_all_plans, GRACE_PERIOD_DAYS, PARTIAL_RECOVERY_RATE, MAX_GRACE_CYCLES

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/subscription-plans", tags=["Subscription Plans"])


@router.get("/")
async def get_plans():
    """
    Get all FlixSyncTV subscription plans
    
    Returns pricing, features, and limits for all tiers
    """
    try:
        plans = get_all_plans()
        
        return {
            "success": True,
            "plans": plans,
            "grace_period": {
                "days": GRACE_PERIOD_DAYS,
                "recovery_rate": PARTIAL_RECOVERY_RATE,
                "max_cycles": MAX_GRACE_CYCLES,
                "description": f"{GRACE_PERIOD_DAYS} days grace period with {int(PARTIAL_RECOVERY_RATE * 100)}% partial recovery × {MAX_GRACE_CYCLES} cycles"
            }
        }
    except Exception as e:
        logger.error(f"Error getting subscription plans: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/compare")
async def compare_plans():
    """
    Get feature comparison table for all plans
    """
    plans = get_all_plans()
    
    comparison = {
        "features": [
            "Price",
            "Video Quality",
            "Ad-Free",
            "Live TV Channels",
            "Max Devices",
            "Offline Downloads",
            "HDR Support",
            "Early Access"
        ],
        "plans": {}
    }
    
    for tier, plan in plans.items():
        comparison["plans"][tier] = {
            "name": plan["name"],
            "values": [
                f"${plan['price']}/mo" if plan['price'] > 0 else "Free",
                plan["video_quality"],
                "Yes" if plan["ad_free"] else "No",
                f"{plan['live_tv_channels']} channels" if plan['live_tv_channels'] > 0 else "FlixSync only",
                f"{plan['max_devices']} devices",
                "Yes" if plan["offline_downloads"] else "No",
                "Yes" if plan["hdr_support"] else "No",
                "Yes" if plan["early_access"] else "No"
            ]
        }
    
    return comparison
