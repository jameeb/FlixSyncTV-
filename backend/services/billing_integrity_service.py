"""
Billing integrity checks for FlixSyncTV (added Dec 21 2026).

Rule ideas come from SubscriptPro's "revenue leak" checks (Bhavana-220378/Subscription_Management_System:
duplicate invoice, total mismatch, missing expected invoice, invoice after closure). That repo has no
licence file, so no code was copied: these rules are written fresh against FlixSyncTV's own records
(payment_transactions from Stripe checkout, users.subscription, and the two plan catalogs).

Every alert is a POSSIBLE problem with its evidence. Nothing here changes a record or moves money.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional


def _dt(v) -> Optional[datetime]:
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    if isinstance(v, str):
        try:
            d = datetime.fromisoformat(v.replace("Z", "+00:00"))
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def _alert(kind, severity, amount, ref, evidence, action):
    return {"type": kind, "severity": severity, "amount": round(float(amount or 0), 2),
            "reference": ref, "evidence": evidence, "suggested_action": action}


def check_records(transactions: List[Dict], users: List[Dict], stripe_plans: Dict[str, Dict],
                  tier_plans: Optional[Dict[str, Dict]] = None, now: Optional[datetime] = None) -> List[Dict]:
    now = now or datetime.now(timezone.utc)
    alerts: List[Dict] = []
    users_by_email = {u.get("email", "").lower(): u for u in users if u.get("email")}
    subs = [t for t in transactions if t.get("type") == "subscription"]
    paid = [t for t in subs if t.get("payment_status") == "paid"]

    # 1. Possible double charge: same account + plan paid more than once in one month.
    groups = defaultdict(list)
    for t in paid:
        d = _dt(t.get("created_at"))
        groups[((t.get("user_email") or "").lower(), t.get("plan_id"), d.strftime("%Y-%m") if d else "?")].append(t)
    for (email, plan, month), ts in groups.items():
        if len(ts) > 1:
            extra = sum(float(t.get("amount") or 0) for t in ts[1:])
            alerts.append(_alert("Possible double charge", "High", extra, ",".join(t.get("session_id", "?") for t in ts),
                                 f"{len(ts)} paid {plan} payments for {email} in {month}.",
                                 "Check in Stripe and refund the extra payment if it is a duplicate."))

    # 2. Paid amount differs from the plan price on the server.
    for t in paid:
        plan = stripe_plans.get(t.get("plan_id"))
        if plan and abs(float(t.get("amount") or 0) - float(plan["amount"])) > 0.01:
            alerts.append(_alert("Amount differs from plan price", "High", abs(float(t["amount"]) - float(plan["amount"])),
                                 t.get("session_id"), f"Paid {t['amount']} for {t['plan_id']}, plan price is {plan['amount']}.",
                                 "Check the checkout session and the plan price."))

    # 3. Payment with no account to receive it.
    for t in paid:
        if (t.get("user_email") or "").lower() not in users_by_email:
            alerts.append(_alert("Paid, but no matching account", "High", t.get("amount"), t.get("session_id"),
                                 f"Payment from {t.get('user_email') or 'unknown email'} has no FlixSyncTV account.",
                                 "Find the viewer's account or refund."))

    # 4. Account shows an active paid plan with no paid payment in the last 35 days.
    last_paid = defaultdict(lambda: None)
    for t in paid:
        e, d = (t.get("user_email") or "").lower(), _dt(t.get("created_at"))
        if d and (last_paid[e] is None or d > last_paid[e]):
            last_paid[e] = d
    for u in users:
        sub = u.get("subscription") or {}
        if sub.get("status") == "active" and sub.get("plan_id") in stripe_plans:
            lp = last_paid[(u.get("email") or "").lower()]
            if lp is None or now - lp > timedelta(days=35):
                alerts.append(_alert("Active plan without a recent payment", "Medium", stripe_plans[sub["plan_id"]]["amount"],
                                     u.get("id"), f"{u.get('email')} is active on {sub['plan_id']}; last paid: {lp.date() if lp else 'never'}.",
                                     "Check the renewal in Stripe; set the account to grace period if it failed."))

    # 5. Suspended account still marked active on a plan.
    for u in users:
        if u.get("billing_status") == "suspended" and (u.get("subscription") or {}).get("status") == "active":
            alerts.append(_alert("Suspended account still active", "Medium", 0, u.get("id"),
                                 f"{u.get('email')} is suspended but its subscription says active.", "Pick one state and fix the other."))

    # 6. Checkouts started but never finished (over 24 h). Information only.
    stale = [t for t in subs if t.get("payment_status") == "pending" and (_dt(t.get("created_at")) or now) < now - timedelta(hours=24)]
    if stale:
        alerts.append(_alert("Unfinished checkouts", "Low", sum(float(t.get("amount") or 0) for t in stale),
                             f"{len(stale)} sessions", f"{len(stale)} checkouts pending for over a day.",
                             "Normal drop-off; follow up only if the number grows."))

    # 7. The two plan catalogs disagree (models/subscription_plans.py vs routes/stripe_routes.py).
    if tier_plans:
        pairs = [("basic", "viewer_basic"), ("premium", "viewer_premium")]
        for tier, sp in pairs:
            a, b = tier_plans.get(tier), stripe_plans.get(sp)
            if a and b and abs(float(a["price"]) - float(b["amount"])) > 0.01:
                alerts.append(_alert("Plan price differs between catalogs", "Medium", abs(float(a["price"]) - float(b["amount"])),
                                     f"{tier} / {sp}", f"Plans page shows {tier} at {a['price']}, checkout charges {sp} at {b['amount']}.",
                                     "Set one price for this plan in both places."))
    return alerts


async def run_checks(db) -> Dict:
    from services.plan_catalog import PAID_PLANS as STRIPE_PLANS
    from models.subscription_plans import SUBSCRIPTION_PLANS as TIER_PLANS
    tx = [t async for t in db.payment_transactions.find({}, {"_id": 0})]
    users = [u async for u in db.users.find({}, {"_id": 0, "password": 0, "hashed_password": 0})]
    tiers = {k.value: v.model_dump() for k, v in TIER_PLANS.items()}
    alerts = check_records(tx, users, STRIPE_PLANS, tiers)
    async for a in db.billing_alerts.find({}):
        alerts.append(_alert(a["type"], "High", a.get("amount"), a.get("stopped"), f"Kept {a.get('kept')}, stopped {a.get('stopped')}.", a.get("action")))
    return {"alerts": alerts, "open": len(alerts),
            "possible_exposure": round(sum(a["amount"] for a in alerts if a["severity"] != "Low"), 2),
            "note": "Possible problems from the records, not confirmed losses. Nothing was changed."}
