"""
Real tests for multiroom screen limits (services/stream_sessions_service.py) against a real
MongoDB (MONGO_URL), and for the billing integrity rules (services/billing_integrity_service.py).
Run:  MONGO_URL=mongodb://host:27017 python tests/test_multiroom_billing.py
"""
import asyncio, os, sys, uuid
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor.motor_asyncio import AsyncIOMotorClient
import services.stream_sessions_service as sss
from services.stream_sessions_service import StreamSessionService, TooManyScreens, screens_for_user
from services.billing_integrity_service import check_records

results = []
def check(name, ok, detail=""):
    results.append(ok); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {detail}"))

async def multiroom():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])["test_multiroom_" + uuid.uuid4().hex[:6]]
    svc = StreamSessionService(db); await svc.ensure_indexes()
    await db.users.insert_many([
        {"id": "u-plus", "email": "a@x.io", "subscription_tier": "plus"},
        {"id": "u-stripe", "email": "b@x.io", "subscription": {"plan_id": "viewer_premium", "status": "active"}},
        {"id": "u-susp", "email": "c@x.io", "subscription_tier": "premium", "billing_status": "suspended"},
    ])
    check("plus tier allows 4 screens", screens_for_user({"subscription_tier": "plus"}) == 4)
    check("Stripe viewer_premium allows 8 screens", screens_for_user({"subscription": {"plan_id": "viewer_premium", "status": "active"}}) == 8)
    check("Stripe viewer_plus allows 4 screens", screens_for_user({"subscription": {"plan_id": "viewer_plus", "status": "active"}}) == 4)
    check("Stripe viewer_basic allows 2 screens", screens_for_user({"subscription": {"plan_id": "viewer_basic", "status": "active"}}) == 2)
    s = [await svc.start("u-plus", f"tv{i}", "film-1") for i in range(4)]
    check("4 rooms play at once on a 4-screen plan", (await svc.status("u-plus"))["in_use"] == 4)
    try:
        await svc.start("u-plus", "tv5"); check("5th screen refused", False, "was allowed")
    except TooManyScreens as e:
        check("5th screen refused with the list of playing screens", e.limit == 4 and len(e.active) == 4)
    again = await svc.start("u-plus", "tv2", "film-2")
    check("same TV switching title keeps its screen", again["session_id"] == s[2]["session_id"] and again["in_use"] == 4)
    await svc.stop("u-plus", s[0]["session_id"])
    check("stopping one frees a screen", (await svc.start("u-plus", "tv5"))["in_use"] == 4)
    # stale session stops counting
    await db.stream_sessions.update_one({"session_id": s[1]["session_id"]},
                                        {"$set": {"last_seen": datetime.now(timezone.utc) - timedelta(seconds=sss.STALE_SECONDS + 5)}})
    check("TV that stopped sending heartbeats stops counting", (await svc.status("u-plus"))["in_use"] == 3)
    check("heartbeat on a live session works", await svc.heartbeat("u-plus", s[3]["session_id"]))
    check("another account can't touch my session", not await svc.heartbeat("u-stripe", s[3]["session_id"]))
    try:
        await svc.start("u-susp", "tv1"); check("suspended account refused", False)
    except PermissionError:
        check("suspended account refused", True)
    await db.client.drop_database(db.name)

def billing():
    now = datetime(2026, 12, 21, tzinfo=timezone.utc)
    plans = {"viewer_basic": {"amount": 4.99}, "viewer_premium": {"amount": 9.99}}
    tiers = {"basic": {"price": 5.99}, "premium": {"price": 14.99}}
    tx = [
        {"type": "subscription", "session_id": "s1", "plan_id": "viewer_basic", "amount": 4.99, "user_email": "a@x.io", "payment_status": "paid", "created_at": "2026-12-02T10:00:00+00:00"},
        {"type": "subscription", "session_id": "s2", "plan_id": "viewer_basic", "amount": 4.99, "user_email": "A@x.io", "payment_status": "paid", "created_at": "2026-12-02T10:05:00+00:00"},
        {"type": "subscription", "session_id": "s3", "plan_id": "viewer_premium", "amount": 4.99, "user_email": "b@x.io", "payment_status": "paid", "created_at": "2026-12-10T10:00:00+00:00"},
        {"type": "subscription", "session_id": "s4", "plan_id": "viewer_basic", "amount": 4.99, "user_email": "ghost@x.io", "payment_status": "paid", "created_at": "2026-12-11T10:00:00+00:00"},
        {"type": "subscription", "session_id": "s5", "plan_id": "viewer_basic", "amount": 4.99, "user_email": "c@x.io", "payment_status": "pending", "created_at": "2026-12-01T10:00:00+00:00"},
        {"type": "donation", "session_id": "d1", "amount": 50, "payment_status": "paid", "created_at": "2026-12-01T10:00:00+00:00"},
    ]
    users = [{"id": "ua", "email": "a@x.io", "subscription": {"plan_id": "viewer_basic", "status": "active"}},
             {"id": "ub", "email": "b@x.io"},
             {"id": "uc", "email": "c@x.io", "billing_status": "suspended", "subscription": {"plan_id": "viewer_premium", "status": "active"}}]
    a = check_records(tx, users, plans, tiers, now)
    kinds = [x["type"] for x in a]
    check("double charge found (case-insensitive email)", kinds.count("Possible double charge") == 1 and any(x["amount"] == 4.99 for x in a if x["type"] == "Possible double charge"))
    check("wrong amount found", any(x["type"] == "Amount differs from plan price" and x["reference"] == "s3" for x in a))
    check("payment without account found", any(x["type"] == "Paid, but no matching account" and x["reference"] == "s4" for x in a))
    check("active plan with no payment found", any(x["type"] == "Active plan without a recent payment" and x["reference"] == "uc" for x in a))
    check("recently paid active plan NOT flagged", not any(x["type"] == "Active plan without a recent payment" and x["reference"] == "ua" for x in a))
    check("suspended-but-active found", any(x["type"] == "Suspended account still active" for x in a))
    check("unfinished checkout reported as Low", any(x["type"] == "Unfinished checkouts" and x["severity"] == "Low" for x in a))
    check("catalog price mismatch found (basic 5.99 vs 4.99)", sum(x["type"] == "Plan price differs between catalogs" for x in a) == 2)
    check("donations ignored", not any("d1" in str(x["reference"]) for x in a))
    check("clean records give no alerts", check_records([tx[0]], [users[0]], plans, None, now) == [])
    # The real catalogs: checkout (routes/stripe_routes.py) and plans page (models/subscription_plans.py)
    from routes.stripe_routes import SUBSCRIPTION_PLANS as STRIPE_PLANS
    from models.subscription_plans import SUBSCRIPTION_PLANS as TIER_PLANS
    real_tiers = {k.value: v.model_dump() for k, v in TIER_PLANS.items()}
    check("checkout charges FlixSyncTV Basic / Plus / Premium at 5.99 / 9.99 / 14.99",
          [STRIPE_PLANS[k]["amount"] for k in ("viewer_basic", "viewer_plus", "viewer_premium")] == [5.99, 9.99, 14.99])
    check("plans page shows Basic / Plus / Premium at 5.99 / 9.99 / 14.99",
          [real_tiers[k]["price"] for k in ("basic", "plus", "premium")] == [5.99, 9.99, 14.99])
    check("real checkout and plans page agree (no catalog alert)",
          not any(x["type"] == "Plan price differs between catalogs" for x in check_records([], [], STRIPE_PLANS, real_tiers, now)))
    check("CreatorOne Studios checkout: Pro 14.99, Premium 39.99 / 479.88 a year, Ultimate 99.99 / 1199.88 a year",
          [STRIPE_PLANS[k]["amount"] for k in ("creator_pro", "creator_premium", "creator_premium_annual",
                                                "creator_ultimate", "creator_ultimate_annual")] == [14.99, 39.99, 479.88, 99.99, 1199.88])

asyncio.run(multiroom()); billing()
print(f"\n{sum(results)}/{len(results)} passed"); sys.exit(0 if all(results) else 1)
