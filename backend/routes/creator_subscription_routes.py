"""
Creator One Cinema Studios Subscription Plans API Routes
"""

from fastapi import APIRouter
import logging

from models.creator_subscription_plans import (
    get_all_creator_plans, 
    CREATOR_GRACE_PERIOD_DAYS,
    SUSPENSION_AFTER_GRACE
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/creator-plans", tags=["Creator Subscriptions"])


@router.get("/")
async def get_creator_plans():
    """
    Get all Creator One Cinema Studios subscription plans
    
    Returns pricing, features, and limits for all creator tiers
    """
    try:
        plans = get_all_creator_plans()
        
        return {
            "success": True,
            "plans": plans,
            "access_requirement": "Sign-up & verification required",
            "grace_period": {
                "days": CREATOR_GRACE_PERIOD_DAYS,
                "suspension_policy": "Account suspended after missed payment" if SUSPENSION_AFTER_GRACE else "Account remains active",
                "description": f"{CREATOR_GRACE_PERIOD_DAYS} days grace period, then account suspended"
            }
        }
    except Exception as e:
        logger.error(f"Error getting creator plans: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/compare")
async def compare_creator_plans():
    """
    Get feature comparison table for all creator plans
    """
    plans = get_all_creator_plans()
    
    comparison = {
        "features": [
            "Price",
            "Monthly Uploads",
            "Storage",
            "Max Video Length",
            "Video Quality",
            "Revenue Share",
            "AI Tools",
            "Analytics",
            "Custom Branding",
            "Schedule Posts",
            "Max Channels",
            "Subtitle Editor",
            "Storytelling AI",
            "Priority Support"
        ],
        "plans": {}
    }
    
    for tier, plan in plans.items():
        comparison["plans"][tier] = {
            "name": plan["name"],
            "values": [
                f"${plan['price']}/mo" if plan['price'] > 0 else "Free",
                "Unlimited" if plan["max_uploads_per_month"] == -1 else f"{plan['max_uploads_per_month']} videos",
                "Unlimited" if plan["storage_gb"] == -1 else f"{plan['storage_gb']} GB",
                "Unlimited" if plan["max_video_length_minutes"] == -1 else f"{plan['max_video_length_minutes']} min",
                plan["max_video_quality"],
                f"{plan['revenue_share_percent']}%",
                "Yes" if plan["ai_tools_access"] else "No",
                "Advanced" if plan["advanced_analytics"] else "Basic",
                "Yes" if plan["custom_branding"] else "No",
                "Yes" if plan["can_schedule_posts"] else "No",
                "Unlimited" if plan["max_channels"] == -1 else str(plan["max_channels"]),
                "Yes" if plan["subtitle_editor"] else "No",
                "Yes" if plan["storytelling_ai"] else "No",
                "Yes" if plan["priority_support"] else "No"
            ]
        }
    
    return comparison


@router.get("/revenue-calculator")
async def revenue_calculator(
    tier: str = "basic",
    monthly_views: int = 10000
):
    """
    Calculate estimated creator revenue based on tier and views
    
    Rough estimate: $2-5 CPM (cost per thousand views)
    """
    plans = get_all_creator_plans()
    
    if tier not in plans:
        return {"error": "Invalid tier"}
    
    plan = plans[tier]
    revenue_share = plan["revenue_share_percent"] / 100
    
    # Conservative CPM estimate
    cpm = 3.0  # $3 per 1000 views
    
    gross_revenue = (monthly_views / 1000) * cpm
    creator_revenue = gross_revenue * revenue_share
    platform_fee = gross_revenue - creator_revenue
    
    return {
        "tier": plan["name"],
        "monthly_views": monthly_views,
        "revenue_share": f"{plan['revenue_share_percent']}%",
        "estimated_gross": f"${gross_revenue:.2f}",
        "creator_earnings": f"${creator_revenue:.2f}",
        "platform_fee": f"${platform_fee:.2f}",
        "note": "Estimate based on $3 CPM, actual may vary"
    }


@router.get("/info")
async def get_creator_info():
    """Get information about Creator One Cinema Studios subscription system"""
    return {
        "service": "Creator One Cinema Studios Subscriptions",
        "description": "Subscription plans for content creators",
        "access": "Only after sign-up & verification",
        "tiers": [
            {
                "name": "Basic (Free)",
                "price": "$0/mo",
                "best_for": "New creators getting started",
                "limits": "10 uploads/month, 5GB storage, 15min videos"
            },
            {
                "name": "Pro",
                "price": "$14.99/mo",
                "best_for": "Serious creators building audience",
                "limits": "100 uploads/month, 50GB storage, 60min videos"
            },
            {
                "name": "Premium",
                "price": "$39.99/mo",
                "best_for": "Established creators with large following",
                "limits": "500 uploads/month, 250GB storage, 180min videos"
            },
            {
                "name": "Ultimate",
                "price": "$99.99/mo",
                "best_for": "Top creators and production studios",
                "limits": "Unlimited uploads, storage, and video length"
            }
        ],
        "key_benefits": [
            "Higher revenue share as you upgrade (50% → 90%)",
            "AI-powered tools (storytelling, subtitle editor)",
            "Advanced analytics and scheduling",
            "Custom branding and priority support"
        ],
        "grace_period": f"{CREATOR_GRACE_PERIOD_DAYS} days",
        "suspension_policy": "Account suspended after grace period if payment not made"
    }
