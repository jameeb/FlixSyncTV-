"""
FlixSyncTV Subscription Plans Model
Defines subscription tiers and their features
"""

from enum import Enum
from typing import Dict, List
from pydantic import BaseModel


class SubscriptionTier(str, Enum):
    FREE = "free"
    BASIC = "basic"
    PLUS = "plus"
    PREMIUM = "premium"


class PlanFeatures(BaseModel):
    """Features for each subscription plan"""
    name: str
    price: float
    description: str
    video_quality: str
    max_devices: int
    live_tv_channels: int
    ad_free: bool
    offline_downloads: bool
    early_access: bool
    hdr_support: bool


# FlixSyncTV Subscription Plans
SUBSCRIPTION_PLANS: Dict[SubscriptionTier, PlanFeatures] = {
    SubscriptionTier.FREE: PlanFeatures(
        name="Free Plan",
        price=0.00,
        description="Ad-supported streaming with basic features",
        video_quality="720p",
        max_devices=1,
        live_tv_channels=0,  # FlixSyncTV channels only, no premium live TV
        ad_free=False,
        offline_downloads=False,
        early_access=False,
        hdr_support=False
    ),
    SubscriptionTier.BASIC: PlanFeatures(
        name="Basic Plan",
        price=5.99,
        description="Ad-free viewing with 140 premium live TV channels",
        video_quality="1080p",
        max_devices=2,
        live_tv_channels=140,
        ad_free=True,
        offline_downloads=False,
        early_access=False,
        hdr_support=False
    ),
    SubscriptionTier.PLUS: PlanFeatures(
        name="Plus Plan",
        price=9.99,
        description="Full HD/4K with 200 live TV channels and offline downloads",
        video_quality="4K",
        max_devices=4,
        live_tv_channels=200,
        ad_free=True,
        offline_downloads=True,  # Phone/tablet only
        early_access=False,
        hdr_support=False
    ),
    SubscriptionTier.PREMIUM: PlanFeatures(
        name="Premium Plan",
        price=14.99,
        description="Ultimate experience with all 258 channels and 8 devices",
        video_quality="4K Ultra",
        max_devices=8,
        live_tv_channels=258,
        ad_free=True,
        offline_downloads=True,  # All devices
        early_access=True,
        hdr_support=True
    )
}

# Grace period configuration
GRACE_PERIOD_DAYS = 14
PARTIAL_RECOVERY_RATE = 0.45  # 40-50% (using 45% average)
MAX_GRACE_CYCLES = 2


def get_plan_features(tier: SubscriptionTier) -> PlanFeatures:
    """Get features for a subscription tier"""
    return SUBSCRIPTION_PLANS.get(tier, SUBSCRIPTION_PLANS[SubscriptionTier.FREE])


def get_all_plans() -> Dict[str, dict]:
    """Get all subscription plans as dict"""
    return {
        tier.value: plan.dict()
        for tier, plan in SUBSCRIPTION_PLANS.items()
    }


def can_access_live_tv(tier: SubscriptionTier, requested_channels: int) -> bool:
    """Check if user's tier allows access to requested number of channels"""
    plan = get_plan_features(tier)
    return requested_channels <= plan.live_tv_channels


def get_max_channels_for_tier(tier: SubscriptionTier) -> int:
    """Get maximum live TV channels for a tier"""
    plan = get_plan_features(tier)
    return plan.live_tv_channels
