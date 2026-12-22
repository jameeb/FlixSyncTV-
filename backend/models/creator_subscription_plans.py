"""
CreatorOne Studios Subscription Plans Model
Defines creator subscription tiers and their features
"""

from enum import Enum
from typing import Dict
from pydantic import BaseModel


class CreatorTier(str, Enum):
    BASIC = "basic"
    PRO = "pro"
    PREMIUM = "premium"
    ULTIMATE = "ultimate"


class CreatorPlanFeatures(BaseModel):
    """Features for each creator subscription plan"""
    name: str
    price: float
    description: str
    
    # Upload & Storage
    max_uploads_per_month: int  # -1 for unlimited
    storage_gb: int  # -1 for unlimited
    max_video_length_minutes: int
    
    # Quality & Features
    max_video_quality: str
    ai_tools_access: bool
    advanced_analytics: bool
    custom_branding: bool
    
    # Monetization
    revenue_share_percent: float  # Creator's share
    priority_support: bool
    early_feature_access: bool
    
    # Content Distribution
    can_schedule_posts: bool
    max_channels: int  # -1 for unlimited
    subtitle_editor: bool
    storytelling_ai: bool


# CreatorOne Studios Subscription Plans
CREATOR_PLANS: Dict[CreatorTier, CreatorPlanFeatures] = {
    CreatorTier.BASIC: CreatorPlanFeatures(
        name="Basic (Free)",
        price=0.00,
        description="Free tier with limited features for new creators",
        
        max_uploads_per_month=10,
        storage_gb=5,
        max_video_length_minutes=15,
        
        max_video_quality="1080p",
        ai_tools_access=False,
        advanced_analytics=False,
        custom_branding=False,
        
        revenue_share_percent=50.0,  # 50% revenue share
        priority_support=False,
        early_feature_access=False,
        
        can_schedule_posts=False,
        max_channels=1,
        subtitle_editor=False,
        storytelling_ai=False
    ),
    
    CreatorTier.PRO: CreatorPlanFeatures(
        name="Pro",
        price=14.99,
        description="Professional tools for serious creators",
        
        max_uploads_per_month=100,
        storage_gb=50,
        max_video_length_minutes=60,
        
        max_video_quality="4K",
        ai_tools_access=True,
        advanced_analytics=True,
        custom_branding=False,
        
        revenue_share_percent=70.0,  # 70% revenue share
        priority_support=False,
        early_feature_access=False,
        
        can_schedule_posts=True,
        max_channels=3,
        subtitle_editor=True,
        storytelling_ai=True
    ),
    
    CreatorTier.PREMIUM: CreatorPlanFeatures(
        name="Premium",
        price=39.99,
        description="Premium features for established creators",
        
        max_uploads_per_month=500,
        storage_gb=250,
        max_video_length_minutes=180,
        
        max_video_quality="8K",
        ai_tools_access=True,
        advanced_analytics=True,
        custom_branding=True,
        
        revenue_share_percent=80.0,  # 80% revenue share
        priority_support=True,
        early_feature_access=True,
        
        can_schedule_posts=True,
        max_channels=10,
        subtitle_editor=True,
        storytelling_ai=True
    ),
    
    CreatorTier.ULTIMATE: CreatorPlanFeatures(
        name="Ultimate",
        price=99.99,
        description="Everything unlimited for top creators",
        
        max_uploads_per_month=-1,  # Unlimited
        storage_gb=-1,  # Unlimited
        max_video_length_minutes=-1,  # Unlimited
        
        max_video_quality="8K+",
        ai_tools_access=True,
        advanced_analytics=True,
        custom_branding=True,
        
        revenue_share_percent=90.0,  # 90% revenue share
        priority_support=True,
        early_feature_access=True,
        
        can_schedule_posts=True,
        max_channels=-1,  # Unlimited
        subtitle_editor=True,
        storytelling_ai=True
    )
}

# Grace period configuration for creators
CREATOR_GRACE_PERIOD_DAYS = 14
SUSPENSION_AFTER_GRACE = True  # Account suspended after missed payment


def get_creator_plan_features(tier: CreatorTier) -> CreatorPlanFeatures:
    """Get features for a creator subscription tier"""
    return CREATOR_PLANS.get(tier, CREATOR_PLANS[CreatorTier.BASIC])


def get_all_creator_plans() -> Dict[str, dict]:
    """Get all creator subscription plans as dict"""
    return {
        tier.value: plan.dict()
        for tier, plan in CREATOR_PLANS.items()
    }


def can_upload(tier: CreatorTier, current_uploads: int) -> bool:
    """Check if creator can upload more content this month"""
    plan = get_creator_plan_features(tier)
    if plan.max_uploads_per_month == -1:
        return True
    return current_uploads < plan.max_uploads_per_month


def get_storage_limit_gb(tier: CreatorTier) -> int:
    """Get storage limit in GB (-1 for unlimited)"""
    plan = get_creator_plan_features(tier)
    return plan.storage_gb


def get_revenue_share(tier: CreatorTier) -> float:
    """Get creator's revenue share percentage"""
    plan = get_creator_plan_features(tier)
    return plan.revenue_share_percent
