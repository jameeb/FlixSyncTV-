"""
Monetization Service
Handles subscriptions, export packs, and revenue sharing
"""

from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, List
import logging

logger = logging.getLogger(__name__)

# Subscription Plans
VIEWER_PLANS = {
    "free": {
        "name": "Free",
        "price": 0.00,
        "features": ["Basic viewing", "Ad-supported content", "SD quality"],
        "ads_enabled": True,
        "max_quality": "720p"
    },
    "premium": {
        "name": "Premium",
        "price": 9.99,
        "stripe_price_id": "price_premium_viewer",
        "features": ["Ad-free viewing", "HD/4K quality", "Early access", "5 free exports/month"],
        "ads_enabled": False,
        "max_quality": "4k",
        "free_exports_1080p": 5,
        "trial_days": 14
    }
}

CREATOR_PLANS = {
    "free": {
        "name": "Free Creator",
        "price": 0.00,
        "features": ["5 AI generations/month", "1080p exports", "Basic analytics"],
        "ai_generations_per_month": 5,
        "max_export_quality": "1080p",
        "analytics": "basic"
    },
    "pro": {
        "name": "Pro Creator",
        "price": 19.99,
        "stripe_price_id": "price_pro_creator",
        "features": ["Unlimited AI generations", "4K exports", "Advanced analytics", "Priority processing", "10 free 4K exports/month"],
        "ai_generations_per_month": -1,  # Unlimited
        "max_export_quality": "4k",
        "analytics": "advanced",
        "priority_queue": True,
        "free_exports_4k": 10,
        "trial_days": 14
    }
}

# Export Packs
EXPORT_PACKS = {
    "pack_1080p_5": {
        "name": "5× 1080p Export Pack",
        "price": 14.99,
        "quantity": 5,
        "quality": "1080p",
        "description": "Export 5 videos in Full HD (1920×1080)"
    },
    "pack_4k_10": {
        "name": "10× 4K Export Pack",
        "price": 39.99,
        "quantity": 10,
        "quality": "4k",
        "description": "Export 10 videos in Ultra HD 4K (3840×2160)"
    }
}

# Revenue Share Configuration
REVENUE_SHARE_CONFIG = {
    "creator_percentage": 70,
    "platform_percentage": 30,
    "unlock_requirements": {
        "subscriber_count": 500,
        "or": {
            "episode_count": 10,
            "views_per_episode": 1000
        }
    },
    "payout_frequency": "monthly",
    "minimum_payout": 50.00,
    "payment_method": "stripe_connect"
}


class MonetizationService:
    """
    Manages all monetization operations
    """
    
    def __init__(self, db):
        self.db = db
    
    async def get_user_subscription(self, user_id: str) -> Optional[Dict]:
        """
        Get user's current subscription
        """
        subscription = await self.db.subscriptions.find_one({"user_id": user_id, "status": "active"})
        return subscription
    
    async def check_subscription_features(self, user_id: str) -> Dict:
        """
        Check what features user has access to
        """
        subscription = await self.get_user_subscription(user_id)
        
        if not subscription:
            # Free tier
            user = await self.db.users.find_one({"user_id": user_id})
            role = user.get("role", "viewer")
            
            if role == "creator":
                return CREATOR_PLANS["free"]
            else:
                return VIEWER_PLANS["free"]
        
        plan_type = subscription.get("plan_type")
        plan_tier = subscription.get("plan_tier")
        
        if plan_type == "creator":
            return CREATOR_PLANS.get(plan_tier, CREATOR_PLANS["free"])
        else:
            return VIEWER_PLANS.get(plan_tier, VIEWER_PLANS["free"])
    
    async def check_export_credits(self, user_id: str, quality: str) -> int:
        """
        Check how many export credits user has
        """
        # Check subscription free credits
        features = await self.check_subscription_features(user_id)
        
        # Get user's export pack credits
        user = await self.db.users.find_one({"user_id": user_id})
        export_credits = user.get("export_credits", {})
        
        total_credits = 0
        
        # Add subscription free credits
        if quality == "1080p" and "free_exports_1080p" in features:
            # Check if used this month
            last_reset = user.get("export_credits_reset", datetime(2000, 1, 1, tzinfo=timezone.utc))
            if (datetime.now(timezone.utc) - last_reset).days >= 30:
                total_credits += features["free_exports_1080p"]
        
        if quality == "4k" and "free_exports_4k" in features:
            last_reset = user.get("export_credits_reset", datetime(2000, 1, 1, tzinfo=timezone.utc))
            if (datetime.now(timezone.utc) - last_reset).days >= 30:
                total_credits += features["free_exports_4k"]
        
        # Add purchased pack credits
        total_credits += export_credits.get(quality, 0)
        
        return total_credits
    
    async def use_export_credit(self, user_id: str, quality: str) -> bool:
        """
        Use one export credit
        """
        credits = await self.check_export_credits(user_id, quality)
        
        if credits <= 0:
            return False
        
        # Deduct credit
        await self.db.users.update_one(
            {"user_id": user_id},
            {"$inc": {f"export_credits.{quality}": -1}}
        )
        
        return True
    
    async def add_export_credits(self, user_id: str, pack_id: str):
        """
        Add export credits from purchased pack
        """
        pack = EXPORT_PACKS.get(pack_id)
        if not pack:
            raise ValueError("Invalid pack ID")
        
        quality = pack["quality"]
        quantity = pack["quantity"]
        
        await self.db.users.update_one(
            {"user_id": user_id},
            {"$inc": {f"export_credits.{quality}": quantity}}
        )
    
    async def check_revenue_share_eligibility(self, creator_id: str) -> Dict:
        """
        Check if creator is eligible for revenue sharing
        """
        # Get creator stats
        creator = await self.db.users.find_one({"user_id": creator_id})
        
        if not creator or creator.get("role") != "creator":
            return {"eligible": False, "reason": "Not a creator"}
        
        # Check subscriber count
        subscriber_count = creator.get("subscriber_count", 0)
        
        if subscriber_count >= REVENUE_SHARE_CONFIG["unlock_requirements"]["subscriber_count"]:
            return {
                "eligible": True,
                "reason": "subscriber_count",
                "value": subscriber_count
            }
        
        # Check episode views
        episodes = await self.db.episodes.find({"creator_id": creator_id}).to_list(length=None)
        
        episodes_with_1k_views = sum(1 for ep in episodes if ep.get("views", 0) >= 1000)
        
        required_episodes = REVENUE_SHARE_CONFIG["unlock_requirements"]["or"]["episode_count"]
        
        if episodes_with_1k_views >= required_episodes:
            return {
                "eligible": True,
                "reason": "episode_views",
                "value": episodes_with_1k_views
            }
        
        return {
            "eligible": False,
            "reason": "requirements_not_met",
            "progress": {
                "subscribers": f"{subscriber_count}/{REVENUE_SHARE_CONFIG['unlock_requirements']['subscriber_count']}",
                "episodes_1k_views": f"{episodes_with_1k_views}/{required_episodes}"
            }
        }
    
    async def calculate_creator_revenue(self, creator_id: str, period_start: datetime, period_end: datetime) -> Dict:
        """
        Calculate creator's revenue for a period
        """
        # Get all revenue-generating events in period
        # (subscription views, ad revenue, etc.)
        
        # This is a simplified calculation
        # In production, track individual view events, ad impressions, etc.
        
        total_platform_revenue = 0.0
        
        # Example: Revenue from viewer subscriptions watching creator's content
        # (In real implementation, track viewing time, engagement, etc.)
        
        creator_share = total_platform_revenue * (REVENUE_SHARE_CONFIG["creator_percentage"] / 100)
        platform_share = total_platform_revenue * (REVENUE_SHARE_CONFIG["platform_percentage"] / 100)
        
        return {
            "creator_id": creator_id,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "total_revenue": total_platform_revenue,
            "creator_share": creator_share,
            "platform_share": platform_share,
            "percentage_split": f"{REVENUE_SHARE_CONFIG['creator_percentage']}/{REVENUE_SHARE_CONFIG['platform_percentage']}",
            "payout_eligible": creator_share >= REVENUE_SHARE_CONFIG["minimum_payout"]
        }


def get_monetization_service(db):
    """Get monetization service instance"""
    return MonetizationService(db)
