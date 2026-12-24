"""
CreatorOne Studios Subscription Plans Model
Defines creator subscription tiers and their features
"""

from enum import Enum
from typing import Dict, List, Optional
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

    # Owner's plan sheet (Dec 24 2026). 1 credit = 1 minute of final exported video.
    annual_price: Optional[float] = None
    monthly_credits: int = 0
    credits_runtime: str = ""            # e.g. "~1h 27m"
    video_generators: List[str] = []
    editors: List[str] = []
    images: str = "Unlimited with PictureMe"
    exports: List[str] = []              # "Filmhub", "FlixSyncTV"
    flixsynctv_publishing: bool = False
    filmhub_export: bool = True
    season_maker: bool = False
    movie_maker: bool = False
    public_mode: bool = False
    reality_tv_show_maker: bool = False
    pipeline_studio: bool = False
    omnianime_panelverse_minutes_per_week: int = 0   # 0 = none, -1 = full access
    cineverse: bool = False
    skyreel_longlive: bool = False
    max_gpu_priority: bool = False
    access: str = "open"                 # "open" | "invite_only"
    unlock_options: List[str] = []
    creative_potential: List[str] = []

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


# CreatorOne Studios Subscription Plans (prices, credits, features and access
# exactly as the owner set them on Dec 24 2026; the older upload/storage/revenue
# fields below are unchanged).
CREATOR_PLANS: Dict[CreatorTier, CreatorPlanFeatures] = {
    CreatorTier.BASIC: CreatorPlanFeatures(
        name="Basic (Free)",
        price=0.00,
        description="Free tier with limited features for new creators",
        monthly_credits=87, credits_runtime="~1h 27m",
        video_generators=["CreatorOne"], editors=["EasyEdit"],
        exports=["Filmhub"], flixsynctv_publishing=False,
        omnianime_panelverse_minutes_per_week=0, cineverse=False,
        creative_potential=["1 full movie (87 min)", "1–2 long episodes (45–60 min)", "4 episodes (20 min)",
                            "10–15 micro episodes (10–15 min)", "Several short films"],
        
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
        monthly_credits=255, credits_runtime="~4h 15m",
        video_generators=["CreatorOne", "Realtimeone"], editors=["EasyEdit", "RealTimeEasyEdit"],
        exports=["Filmhub", "FlixSyncTV"], flixsynctv_publishing=True,
        season_maker=True, movie_maker=True,
        omnianime_panelverse_minutes_per_week=60, cineverse=False,
        creative_potential=["3–4 full movies", "4 long episodes (45–60 min)", "12 episodes (20 min)",
                            "~39 micro episodes (10–15 min)", "Multiple movies + lots of shorts"],
        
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
        annual_price=479.88,
        monthly_credits=400, credits_runtime="~6h 40m",
        video_generators=["CreatorOne", "Realtimeone"], editors=["EasyEdit", "RealTimeEasyEdit"],
        exports=["Filmhub", "FlixSyncTV"], flixsynctv_publishing=True,
        season_maker=True, movie_maker=True, public_mode=True, reality_tv_show_maker=True, pipeline_studio=True,
        omnianime_panelverse_minutes_per_week=-1, cineverse=True,
        access="open",
        creative_potential=["5–6 full movies", "6–7 long episodes (45–60 min)", "15–20 episodes (20 min)",
                            "~60 micro episodes (10–15 min)", "Several movies + large volume of shorts"],
        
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
        annual_price=1199.88,
        monthly_credits=480, credits_runtime="~8h",
        video_generators=["Full AI Studio"], editors=["Full AI Studio", "Max GPU priority"],
        exports=["Filmhub", "FlixSyncTV"], flixsynctv_publishing=True,
        season_maker=True, movie_maker=True, public_mode=True, reality_tv_show_maker=True, pipeline_studio=True,
        omnianime_panelverse_minutes_per_week=-1, cineverse=True, skyreel_longlive=True, max_gpu_priority=True,
        access="invite_only",
        unlock_options=["Invite-only (earned through activity / vetted creators)",
                        "$75–$100 one-time unlock fee",
                        "OR annual ($1199.88 → auto-unlocked)"],
        creative_potential=["7–8 full movies", "8 long episodes (45–60 min)", "24 episodes (20 min)",
                            "~80 micro episodes (10–15 min)", "Multiple films + high volume of shorts"],
        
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

# Ultimate is invite-only. A one-time unlock fee is a range the owner gave ($75–$100);
# the exact amount is not set yet, so no checkout charges it.
ULTIMATE_UNLOCK_FEE_RANGE = (75.00, 100.00)

# Feature name -> how to read it from a plan.
FEATURES = {
    "creatorone": lambda p: True,
    "realtimeone": lambda p: "Realtimeone" in p.video_generators or "Full AI Studio" in p.video_generators,
    "easyedit": lambda p: True,
    "realtime_easyedit": lambda p: "RealTimeEasyEdit" in p.editors or "Full AI Studio" in p.editors,
    "pictureme": lambda p: True,
    "filmhub_export": lambda p: p.filmhub_export,
    "flixsynctv_publishing": lambda p: p.flixsynctv_publishing,
    "season_maker": lambda p: p.season_maker,
    "movie_maker": lambda p: p.movie_maker,
    "public_mode": lambda p: p.public_mode,
    "reality_tv_show_maker": lambda p: p.reality_tv_show_maker,
    "pipeline_studio": lambda p: p.pipeline_studio,
    "omnianime": lambda p: p.omnianime_panelverse_minutes_per_week != 0,
    "panelverse": lambda p: p.omnianime_panelverse_minutes_per_week != 0,
    "cineverse": lambda p: p.cineverse,
    "skyreel": lambda p: p.skyreel_longlive,
    "longlive": lambda p: p.skyreel_longlive,
}

# Stripe/plan ids that mean a creator tier (older ids kept so existing records still map).
PLAN_ID_TO_TIER = {
    "creator_pro": CreatorTier.PRO, "creator_starter": CreatorTier.PRO,
    "creator_premium": CreatorTier.PREMIUM, "creator_premium_annual": CreatorTier.PREMIUM,
    "creator_ultimate": CreatorTier.ULTIMATE, "creator_ultimate_annual": CreatorTier.ULTIMATE,
}


def is_owner_or_admin(user: Optional[Dict]) -> bool:
    """Owner/admin accounts have unlimited credits internally."""
    u = user or {}
    return u.get("role") in ("admin", "owner") or bool(u.get("is_owner"))


def tier_for_user(user: Optional[Dict]) -> CreatorTier:
    """A creator's tier: explicit creator_tier, else an active creator subscription, else Basic."""
    u = user or {}
    t = u.get("creator_tier")
    if t:
        try:
            return CreatorTier(t)
        except ValueError:
            pass
    sub = u.get("subscription") or {}
    if sub.get("status") == "active" and sub.get("plan_id") in PLAN_ID_TO_TIER:
        return PLAN_ID_TO_TIER[sub["plan_id"]]
    return CreatorTier.BASIC


def can_use_feature(user: Optional[Dict], feature: str) -> bool:
    if is_owner_or_admin(user):
        return True
    check = FEATURES.get(feature)
    if check is None:
        raise ValueError(f"unknown feature {feature!r}")
    return bool(check(get_creator_plan_features(tier_for_user(user))))


def weekly_minutes_limit(user: Optional[Dict], tool: str) -> int:
    """OmniAnime / PanelVerse minutes a week: 0 none, 60 on Pro, -1 full access."""
    if tool not in ("omnianime", "panelverse"):
        raise ValueError("weekly limit applies to omnianime and panelverse only")
    if is_owner_or_admin(user):
        return -1
    return get_creator_plan_features(tier_for_user(user)).omnianime_panelverse_minutes_per_week


def can_subscribe(user: Optional[Dict], tier: CreatorTier, billing: str = "monthly") -> bool:
    """Ultimate is invite-only: open to an invited creator, one who paid the unlock fee,
    or anyone choosing annual billing (annual auto-unlocks). Other tiers are open to all."""
    if tier != CreatorTier.ULTIMATE or is_owner_or_admin(user):
        return True
    u = user or {}
    return billing == "annual" or bool(u.get("ultimate_invited")) or bool(u.get("ultimate_unlock_paid"))


def monthly_credit_hundredths(user: Optional[Dict]) -> Optional[int]:
    """Monthly allowance in hundredths of a credit; None = unlimited (owner/admin)."""
    if is_owner_or_admin(user):
        return None
    return get_creator_plan_features(tier_for_user(user)).monthly_credits * 100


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
