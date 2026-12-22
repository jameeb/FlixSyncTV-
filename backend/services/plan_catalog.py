"""The one list of plans that can be bought. Prices come only from models/subscription_plans.py (FlixSyncTV) and
models/creator_subscription_plans.py (CreatorOneAiStudio); nothing here sets a price of its own. No Stripe, no database."""
from models.creator_subscription_plans import CREATOR_PLANS, CreatorTier
from models.subscription_plans import SUBSCRIPTION_PLANS as VIEWER_PLANS, SubscriptionTier

CURRENCY = "usd"
FREE_TIER = {"viewer": "free", "creator": "basic"}
INVITE_ONLY = {"creator_ultimate"}


def _viewer_features(p):
    out = ["Ad-free streaming" if p.ad_free else "Ad-supported", f"{p.video_quality} quality", f"{p.max_devices} devices"]
    if p.live_tv_channels:
        out.append(f"{p.live_tv_channels} live TV channels")
    return out + [n for on, n in ((p.offline_downloads, "Offline downloads"), (p.hdr_support, "HDR"), (p.early_access, "Early access")) if on]


def _creator_features(p):
    amount = lambda n, unit: f"Unlimited {unit}" if n == -1 else f"{n} {unit}"
    out = [amount(p.max_uploads_per_month, "uploads a month"), "Unlimited storage" if p.storage_gb == -1 else f"{p.storage_gb} GB storage", f"Up to {p.max_video_quality} video",
           f"{p.revenue_share_percent:g}% revenue share"]
    return out + [n for on, n in ((p.ai_tools_access, "AI tools"), (p.advanced_analytics, "Advanced analytics"), (p.custom_branding, "Custom branding"),
                                  (p.priority_support, "Priority support")) if on]


def _build():
    out = {}
    for product, plans, features in (("viewer", VIEWER_PLANS, _viewer_features), ("creator", CREATOR_PLANS, _creator_features)):
        for tier, p in plans.items():
            pid = f"{product}_{tier.value}"
            out[pid] = {"id": pid, "product": product, "tier": tier.value, "name": p.name, "amount": p.price, "amount_cents": round(p.price * 100),
                        "currency": CURRENCY, "description": p.description, "features": features(p), "invite_only": pid in INVITE_ONLY}
    return out


ALL_PLANS = _build()
PAID_PLANS = {k: v for k, v in ALL_PLANS.items() if v["amount_cents"] > 0}


def listed():
    """What the plans page shows: the three FlixSyncTV plans and all four creator plans (Basic is free, Ultimate is by invitation)."""
    return [v for k, v in ALL_PLANS.items() if k != "viewer_free"]


assert set(SubscriptionTier) == set(VIEWER_PLANS) and set(CreatorTier) == set(CREATOR_PLANS)
