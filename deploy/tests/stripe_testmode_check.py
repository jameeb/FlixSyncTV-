"""The same billing code against REAL Stripe, in test mode. Needs STRIPE_TEST_SECRET_KEY (sk_test_... or rk_test_...), given only as a
repository secret; anything else is refused. Uses Stripe's published test cards and a test clock: no real card, no real money.
Not covered here: typing a card on Stripe's hosted page (a person does that once with test card 4242 4242 4242 4242).
Usage: MONGO_URL=... python stripe_testmode_check.py <backend folder>"""
import asyncio, json, os, sys, time, types, uuid
key = os.environ.get("STRIPE_TEST_SECRET_KEY", "").strip()
if not key: print("NOT RUN: no STRIPE_TEST_SECRET_KEY secret"); sys.exit(0)
if not key.startswith(("sk_test_", "rk_test_")): print("REFUSED: not a test-mode key"); sys.exit(1)
os.environ.update(STRIPE_SECRET_KEY=key, STRIPE_WEBHOOK_SECRET="whsec_" + uuid.uuid4().hex, PUBLIC_SITE_URL="https://example.com"); os.environ.pop("STRIPE_API_BASE", None)
sys.path.insert(0, sys.argv[1])
import hashlib, hmac
from motor.motor_asyncio import AsyncIOMotorClient
from services import stripe_billing as B
from services.plan_catalog import PAID_PLANS
results = []
def check(name, ok, detail=""):
    results.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {str(detail)[:300]}"), flush=True)
def signed(p):
    t = int(time.time()); return f"t={t},v1=" + hmac.new(os.environ["STRIPE_WEBHOOK_SECRET"].encode(), f"{t}.{p}".encode(), hashlib.sha256).hexdigest()
async def main():
    conn = AsyncIOMotorClient(os.environ["MONGO_URL"]); db = conn["stripe_" + uuid.uuid4().hex[:8]]; c = B.client(); await B.ensure_indexes(db); began = int(time.time()) - 5
    async def user(role="viewer", **k):
        u = types.SimpleNamespace(id=uuid.uuid4().hex, email=f"test-{uuid.uuid4().hex[:8]}@example.com", role=role); await db.users.insert_one(dict(id=u.id, email=u.email, role=role, subscription_tier="free", billing_status="active", **k)); return u
    v, cr = await user("creator"), await user("creator", display_name="Test creator"); await db.plan_invites.insert_one({"_id": f"{v.email}:creator_ultimate"})
    for pid, plan in PAID_PLANS.items():
        u = v if plan["product"] == "creator" else await user(); r = await B.start_subscription(db, u, pid, "https://example.com"); s = await B.call(c.checkout.sessions.retrieve, r["session_id"])
        check(f"Stripe opens a test checkout for {pid} at ${plan['amount']}", s.amount_total == plan["amount_cents"] and s.mode == "subscription" and not s.livemode and s.url.startswith("https://checkout.stripe.com/"), s.amount_total); x = await B.cancelled(db, u, r["reference"]); check("  and closes it when cancelled", x["status"] == "cancelled", x)
    w = await user(); r, r2 = await asyncio.gather(B.start_tip(db, w, cr.id, 735, "hi", "request-1", "https://example.com"), B.start_tip(db, w, cr.id, 735, "hi", "request-1", "https://example.com")); check("a double click opens one tip checkout at Stripe", r["session_id"] == r2["session_id"]); await B.cancelled(db, w, r["reference"])
    # a subscription's life on a test clock
    u = await user(); clock = await B.call(c.test_helpers.test_clocks.create, frozen_time=int(time.time())); cus = await B.call(c.customers.create, email=u.email, test_clock=clock.id, metadata={"user_id": u.id}); await db.users.update_one({"id": u.id}, {"$set": {"stripe_customer_id": cus.id}})
    async def card(pm): m = await B.call(c.payment_methods.attach, pm, customer=cus.id); await B.call(c.customers.update, cus.id, invoice_settings={"default_payment_method": m.id})
    async def advance(days):
        nonlocal clock; await B.call(c.test_helpers.test_clocks.advance, clock.id, frozen_time=clock.frozen_time + days * 86400)
        for _ in range(60):
            clock = await B.call(c.test_helpers.test_clocks.retrieve, clock.id)
            if clock.status == "ready": break
            await asyncio.sleep(2)
        await asyncio.sleep(3)
    async def webhooks():
        n = 0
        for e in reversed((await B.call(c.events.list, created={"gte": began}, limit=100)).data):
            p = json.dumps(e.to_dict() if hasattr(e, "to_dict") else e, default=str)
            if cus.id in p and not await db.stripe_events.find_one({"_id": e.id}): await B.receive_webhook(db, p.encode(), signed(p)); n += 1
        return n
    plus = PAID_PLANS["viewer_plus"]; await card("pm_card_visa"); await B.call(c.subscriptions.create, customer=cus.id, items=[{"price": await B.price_for(plus)}], metadata={"user_id": u.id, "plan_id": "viewer_plus", "type": "subscription"}); await asyncio.sleep(3); n = await webhooks()
    a = (await B.account(db, u))["viewer"]; check("a paid test subscription makes the account Plus", n and a["tier"] == "plus" and a["status"] == "active", a)
    await advance(32); await webhooks(); check("the real renewal is recorded once, at $9.99", [t["amount"] for t in await db.payment_transactions.find({"user_id": u.id}).to_list(9)] == [9.99]); await webhooks()
    await card("pm_card_chargeCustomerFail"); await advance(31); await webhooks(); a = (await B.account(db, u))["viewer"]; check("a real declined renewal starts the grace period", a["status"] == "grace_period" and a["tier"] == "plus", a)
    await B.cancel_subscription(db, u, "viewer"); a = (await B.account(db, u))["viewer"]; check("cancelling returns the account to Free", a["tier"] == "free", a)
    p = await B.portal(db, u, "https://example.com"); check("the card and receipts page opens", p["portal_url"].startswith("https://billing.stripe.com/"))
    await B.call(c.test_helpers.test_clocks.delete, clock.id); await conn.drop_database(db.name)
asyncio.run(main()); print(f"\n{sum(results)}/{len(results)} passed, all in Stripe test mode"); sys.exit(0 if all(results) else 1)
