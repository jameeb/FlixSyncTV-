"""
Monetization Service
Handles subscriptions, export packs, and revenue sharing
"""

from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, List
import logging

from pymongo.errors import DuplicateKeyError

from services.credit_billing import (
    credits_hundredths_for_seconds,
    credits_to_hundredths,
    ensure_ledger_indexes,
    hundredths_to_credits,
    is_billable,
    normalize_engine,
)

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
    
    # ---- Export credits: 1 credit = 1 minute of final exported video ----
    # Stored as int hundredths so fractional charges never drift.
    #   users.export_credit_hundredths.{quality}         purchased pack credits
    #   users.monthly_credit_used_hundredths.{quality}   used from this period's allowance
    #   users.monthly_credit_period_start                start of the 30-day allowance period
    # Plan allowances are unchanged: free_exports_1080p 5 -> 5 credits/month, free_exports_4k 10 -> 10.

    @staticmethod
    def _allowance_key(quality: str) -> str:
        return "free_exports_4k" if quality.lower() == "4k" else "free_exports_1080p"

    async def _migrate_legacy_user_credits(self, user: Dict) -> Dict:
        """Old whole-export counts (users.export_credits.{q}) -> credits, once."""
        legacy = user.get("export_credits") or {}
        if legacy and "export_credit_hundredths" not in user:
            converted = {q: credits_to_hundredths(n) for q, n in legacy.items()}
            await self.db.users.update_one(
                {"user_id": user["user_id"], "export_credit_hundredths": {"$exists": False}},
                {"$set": {"export_credit_hundredths": converted, "export_credits_migrated": legacy}},
            )
            user = await self.db.users.find_one({"user_id": user["user_id"]})
        return user

    async def _current_period(self, user: Dict) -> Dict:
        """Start a new 30-day allowance period when the old one is over."""
        now = datetime.now(timezone.utc)
        start = user.get("monthly_credit_period_start")
        if isinstance(start, datetime) and start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        if not isinstance(start, datetime) or (now - start).days >= 30:
            await self.db.users.update_one(
                {"user_id": user["user_id"]},
                {"$set": {"monthly_credit_period_start": now, "monthly_credit_used_hundredths": {}}},
            )
            user = await self.db.users.find_one({"user_id": user["user_id"]})
        return user

    async def export_credit_balance_hundredths(self, user_id: str, quality: str) -> Dict[str, int]:
        features = await self.check_subscription_features(user_id)
        user = await self.db.users.find_one({"user_id": user_id})
        if not user:
            return {"allowance_left": 0, "packs": 0, "total": 0}
        user = await self._migrate_legacy_user_credits(user)
        user = await self._current_period(user)
        allowance = credits_to_hundredths(features.get(self._allowance_key(quality), 0))
        used = int((user.get("monthly_credit_used_hundredths") or {}).get(quality, 0))
        allowance_left = max(0, allowance - used)
        packs = int((user.get("export_credit_hundredths") or {}).get(quality, 0))
        return {"allowance_left": allowance_left, "packs": packs, "total": allowance_left + packs}

    async def check_export_credits(self, user_id: str, quality: str) -> float:
        """
        Credits left for this quality (monthly allowance + packs), 2 decimals.
        """
        bal = await self.export_credit_balance_hundredths(user_id, quality)
        return hundredths_to_credits(bal["total"])

    async def use_export_credit(self, user_id: str, quality: str, duration_seconds: float,
                                export_id: str, export_kind: str = "final",
                                engine: Optional[str] = None) -> Dict:
        """
        Charge a SUCCESSFUL export by its exact runtime: seconds / 60 credits, 2 decimals.
        Call only after the final file exists. Non-final kinds (trailer, preview,
        draft, ...) are free. The same export_id is never charged twice.
        Monthly allowance is used first, then purchased packs.
        """
        if not is_billable(export_kind):
            return {"charged": True, "credits": 0.0, "free": True}
        cost = credits_hundredths_for_seconds(duration_seconds)
        await ensure_ledger_indexes(self.db)
        try:
            await self.db.credit_ledger.insert_one({
                "export_id": export_id, "user_id": user_id, "resolution": quality,
                "engine": normalize_engine(engine), "hundredths": cost, "status": "charging",
                "created_at": datetime.now(timezone.utc).isoformat(),
            })
        except DuplicateKeyError:
            row = await self.db.credit_ledger.find_one({"export_id": export_id})
            ok = bool(row and row.get("status") == "charged")
            return {"charged": ok, "credits": hundredths_to_credits(row["hundredths"]) if ok else 0.0, "duplicate": True}

        bal = await self.export_credit_balance_hundredths(user_id, quality)
        if bal["total"] < cost:
            await self.db.credit_ledger.delete_one({"export_id": export_id})
            return {"charged": False, "credits": 0.0, "needed": hundredths_to_credits(cost),
                    "available": hundredths_to_credits(bal["total"])}

        from_allowance = min(cost, bal["allowance_left"])
        from_packs = cost - from_allowance
        features = await self.check_subscription_features(user_id)
        allowance = credits_to_hundredths(features.get(self._allowance_key(quality), 0))
        q = {"user_id": user_id}
        inc = {}
        if from_allowance:
            inc[f"monthly_credit_used_hundredths.{quality}"] = from_allowance
            # guard: don't go past the allowance if another export ran at the same time
            q["$or"] = [{f"monthly_credit_used_hundredths.{quality}": {"$lte": allowance - from_allowance}},
                        {f"monthly_credit_used_hundredths.{quality}": {"$exists": False}}]
        if from_packs:
            inc[f"export_credit_hundredths.{quality}"] = -from_packs
            q[f"export_credit_hundredths.{quality}"] = {"$gte": from_packs}
        r = await self.db.users.update_one(q, {"$inc": inc})
        if not r.modified_count:
            await self.db.credit_ledger.delete_one({"export_id": export_id})
            return {"charged": False, "credits": 0.0, "retry": True}
        await self.db.credit_ledger.update_one(
            {"export_id": export_id},
            {"$set": {"status": "charged", "from_allowance": from_allowance, "from_packs": from_packs}})
        return {"charged": True, "credits": hundredths_to_credits(cost),
                "from_allowance": hundredths_to_credits(from_allowance),
                "from_packs": hundredths_to_credits(from_packs)}

    async def add_export_credits(self, user_id: str, pack_id: str):
        """
        Add export credits from purchased pack (quantity N -> N credits = N minutes)
        """
        pack = EXPORT_PACKS.get(pack_id)
        if not pack:
            raise ValueError("Invalid pack ID")
        
        quality = pack["quality"]
        quantity = pack["quantity"]
        
        user = await self.db.users.find_one({"user_id": user_id})
        if user:
            await self._migrate_legacy_user_credits(user)
        await self.db.users.update_one(
            {"user_id": user_id},
            {"$inc": {f"export_credit_hundredths.{quality}": credits_to_hundredths(quantity)}}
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
