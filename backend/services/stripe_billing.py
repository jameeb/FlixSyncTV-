"""Subscriptions and creator tips on Stripe's official library. TEST MODE ONLY.

  * Card details are typed on Stripe's own page and never reach this server. Only Stripe's ids, amounts and results are stored.
  * TEST_MODE_LOCK: a live key, or an event marked live, is refused. Going live is a deliberate code change by the owner.
  * Settings come from the environment only: STRIPE_SECRET_KEY (sk_test_... or rk_test_...), STRIPE_WEBHOOK_SECRET (whsec_...),
    PUBLIC_SITE_URL (the site's address). They are never logged and never sent to a page.
  * A payment counts only when Stripe says it is paid. The webhook and the "thank you" page both lead to the same functions,
    which read the current state from Stripe and can run any number of times, in any order, with the same result.

Collections: payment_transactions (every checkout and renewal), subscriptions (one per account and product), creator_ledger (tips
credited to creators, refunds taken back), checkout_attempts (stops a double click from opening two checkouts), stripe_events
(webhooks already handled), plan_invites.
"""
import asyncio
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import stripe
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError, OperationFailure

from services.plan_catalog import ALL_PLANS, CURRENCY, FREE_TIER, PAID_PLANS

logger = logging.getLogger(__name__)

TEST_MODE_LOCK = True
GRACE_DAYS = 14                                   # models/subscription_plans.py GRACE_PERIOD_DAYS, and the creator plans' own
TIP_MIN, TIP_MAX = 100, 50000                     # cents: $1 to $500, as before
TIP_PRESETS = [200, 500, 1000, 2000]
CREATOR_TIP_PERCENT = 70                          # the site's existing split: 70% to the creator, 30% to the platform
CHECKOUT_MINUTES = 35                             # Stripe needs at least 30
LIVE_STATES = ("active", "trialing", "past_due", "unpaid")


class BillingError(Exception):
    def __init__(self, status, message, code=None):
        super().__init__(message)
        self.status, self.message, self.code = status, message, code


def now():
    return datetime.now(timezone.utc)


def _iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat() if ts else None


# ---------------- Stripe client ----------------
def _key():
    k = os.environ.get("STRIPE_SECRET_KEY", "").strip()
    if not k:
        raise BillingError(503, "Payments are not set up yet.", "not_configured")
    if TEST_MODE_LOCK and not k.startswith(("sk_test_", "rk_test_")):
        logger.error("Stripe key refused: this build accepts test-mode keys only")
        raise BillingError(503, "Payments are locked to test mode.", "test_mode_only")
    return k


_client = {}


def client():
    k = _key()
    base = os.environ.get("STRIPE_API_BASE", "").strip()          # automated tests point this at a stand-in on the same machine
    if base and urlsplit(base).hostname not in ("127.0.0.1", "localhost", "fake-stripe"):
        raise BillingError(503, "Payments are not set up correctly.", "bad_api_base")
    if _client.get("for") != (k, base):
        _client.update({"for": (k, base), "prices": {}, "client": stripe.StripeClient(k, max_network_retries=2, **({"base_addresses": {"api": base}} if base else {}))})
    return _client["client"].v1


async def call(fn, *a, idem=None, **params):
    """One Stripe request off the event loop. Stripe's own error text can hold part of a key, so only its type and code are logged."""
    kw = {"options": {"idempotency_key": idem}} if idem else {}
    if params:
        kw["params"] = params
    try:
        r = await asyncio.to_thread(fn, *a, **kw)
    except stripe.AuthenticationError:
        logger.error("Stripe refused the key")
        raise BillingError(503, "Payments are not set up correctly.", "bad_key") from None
    except stripe.InvalidRequestError as e:
        logger.warning("Stripe request refused: %s %s", e.code, e.param)
        err = BillingError(400, "The payment service refused this request.", e.code or "invalid_request")
        raise err from None
    except stripe.StripeError as e:
        logger.error("Stripe request failed: %s %s", type(e).__name__, e.code)
        raise BillingError(502, "The payment service did not answer. No payment was taken by this step. Please try again.", "stripe_unavailable") from None
    if TEST_MODE_LOCK and getattr(r, "livemode", False):
        raise BillingError(503, "Payments are locked to test mode.", "test_mode_only")
    return r


def mode():
    try:
        client()
        return {"ready": bool(os.environ.get("STRIPE_WEBHOOK_SECRET")), "test_mode": True, "reason": None if os.environ.get("STRIPE_WEBHOOK_SECRET") else "webhook_secret_missing"}
    except BillingError as e:
        return {"ready": False, "test_mode": True, "reason": e.code}


# ---------------- setup ----------------
async def ensure_indexes(db):
    only = lambda f: {"unique": True, "partialFilterExpression": {f: {"$type": "string"}}}
    for coll, field in ((db.payment_transactions, "session_id"), (db.payment_transactions, "invoice_id"), (db.payment_transactions, "tip_key"), (db.payment_transactions, "id")):
        try:
            await coll.create_index(field, **only(field))
        except OperationFailure as e:                              # older rows may already repeat: never block startup over it
            logger.error("Billing index on %s not created: %s", field, e.code)
    await db.creator_ledger.create_index([("creator_id", 1), ("created_at", -1)])


async def price_for(plan):
    """The Stripe price for a plan, made once. Its lookup key holds the amount, so a price can never be mixed up with another."""
    c = client()
    key = f"{plan['id']}_{plan['amount_cents']}_{plan['currency']}_month"
    if key in _client["prices"]:
        return _client["prices"][key]
    found = (await call(c.prices.list, lookup_keys=[key], active=True, limit=1)).data
    p = found[0] if found else await call(c.prices.create, idem=f"price:{key}", currency=plan["currency"], unit_amount=plan["amount_cents"], recurring={"interval": "month"},
                                          lookup_key=key, metadata={"plan_id": plan["id"]}, product_data={"name": f"{'FlixSyncTV' if plan['product'] == 'viewer' else 'CreatorOneAiStudio'} {plan['name']}", "metadata": {"plan_id": plan["id"]}})
    if p.unit_amount != plan["amount_cents"] or p.currency != plan["currency"] or p.recurring.interval != "month":
        raise BillingError(503, "This plan's price does not match. No payment was taken.", "price_mismatch")
    _client["prices"][key] = p.id
    return p.id


def plan_of(price):
    pid = (price.metadata or {}).get("plan_id") if price.metadata else None
    return PAID_PLANS.get(pid)


async def customer_for(db, user):
    c = client()
    doc = await db.users.find_one({"id": user.id}, {"_id": 0, "stripe_customer_id": 1}) or {}
    cid, again = doc.get("stripe_customer_id"), ""
    if cid:
        try:
            have = await call(c.customers.retrieve, cid)
            if not getattr(have, "deleted", False):
                return cid
        except BillingError as e:
            if e.code != "resource_missing":
                raise
        again = ":" + cid                                          # the stored one is gone: make a new one, not a replay of the old
    made = await call(c.customers.create, idem=f"customer:{user.id}{again}", email=user.email, metadata={"user_id": user.id})
    await db.users.update_one({"id": user.id}, {"$set": {"stripe_customer_id": made.id}})
    return made.id


def site_url(origin, host):
    """Where Stripe sends the person back to. Only this site's own address is accepted."""
    allowed = [u.strip().rstrip("/") for v in ("PUBLIC_SITE_URL", "CORS_ORIGINS") for u in os.environ.get(v, "").split(",") if u.strip().startswith(("http://", "https://"))]
    o = urlsplit((origin or "").strip())
    if o.scheme in ("http", "https") and o.hostname:
        clean = f"{o.scheme}://{o.netloc}"
        if clean in allowed or (not allowed and o.hostname == (urlsplit("//" + (host or "")).hostname or "")):
            return clean
    if allowed and not origin:
        return allowed[0]
    raise BillingError(400, "Open this page from the site's own address and try again.", "bad_origin")


# ---------------- subscriptions ----------------
async def start_subscription(db, user, plan_id, site):
    plan = PAID_PLANS.get(plan_id)
    if not plan:
        raise BillingError(400, "This plan cannot be bought.", "unknown_plan")
    await _may_buy(db, user, plan)
    sub = await db.subscriptions.find_one({"_id": f"{user.id}:{plan['product']}"})
    if sub and sub.get("status") in LIVE_STATES:
        same = sub.get("plan_id") == plan_id and not sub.get("pending_plan_id")
        raise BillingError(409, "You already have this plan." if same else "You already have a subscription. Change it instead of buying a second one.", "already_subscribed" if same else "change_plan")
    c, aid = client(), f"{user.id}:{plan['product']}"
    price, customer = await price_for(plan), await customer_for(db, user)
    for _ in range(4):
        old = await db.checkout_attempts.find_one({"_id": aid})
        if old and old.get("session_id"):
            try:
                s = await call(c.checkout.sessions.retrieve, old["session_id"])
            except BillingError as e:
                if e.code != "resource_missing":
                    raise
                s = None                                           # from another Stripe account: start afresh
            if s is None:
                pass
            elif s.status == "complete":
                await fulfil(db, s.id)
                if ((await db.subscriptions.find_one({"_id": aid})) or {}).get("status") in LIVE_STATES:
                    raise BillingError(409, "Your last payment went through. You already have a subscription.", "already_subscribed")
            elif s.status == "open":
                if old["plan_id"] == plan_id and old["site"] == site:
                    return {"checkout_url": s.url, "session_id": s.id, "reference": old["tx_id"]}
                await _expire(db, s.id, "replaced")                # two open checkouts could both be paid
        elif old and old["plan_id"] == plan_id and old["site"] == site and old["expires_at"] > now().timestamp() + 120:
            return await _open_subscription(db, user, plan, price, customer, old)        # a twin request is making it right now: same key, same checkout
        new = {"plan_id": plan_id, "site": site, "session_id": None, "tx_id": uuid.uuid4().hex, "n": (old or {}).get("n", 0) + 1, "expires_at": int((now() + timedelta(minutes=CHECKOUT_MINUTES)).timestamp())}
        try:
            if old:
                if not (await db.checkout_attempts.update_one({"_id": aid, "n": old["n"]}, {"$set": new})).modified_count:
                    continue
            else:
                await db.checkout_attempts.insert_one(dict(new, _id=aid))
        except DuplicateKeyError:
            continue
        return await _open_subscription(db, user, plan, price, customer, new)
    raise BillingError(409, "Another checkout is being opened. Please try again in a moment.", "busy")


async def _may_buy(db, user, plan):
    if plan["product"] == "creator" and user.role not in ("creator", "admin"):
        raise BillingError(403, "Creator plans need a creator account.", "creator_only")
    if plan["invite_only"] and not await db.plan_invites.find_one({"_id": f"{user.email.lower()}:{plan['id']}"}):
        raise BillingError(403, f"{plan['name']} is by invitation only.", "invite_only")


async def _open_subscription(db, user, plan, price, customer, a):
    meta = {"type": "subscription", "plan_id": plan["id"], "user_id": user.id, "tx_id": a["tx_id"]}
    s = await call(client().checkout.sessions.create, idem=f"checkout:{a['tx_id']}", mode="subscription", customer=customer, client_reference_id=user.id, line_items=[{"price": price, "quantity": 1}],
                   success_url=a["site"] + "/payment/success?session_id={CHECKOUT_SESSION_ID}", cancel_url=f"{a['site']}/payment/cancel?reference={a['tx_id']}", expires_at=a["expires_at"],
                   metadata=meta, subscription_data={"metadata": meta})
    await _new_transaction(db, a["tx_id"], s.id, {"type": "subscription", "plan_id": plan["id"], "plan_name": plan["name"], "amount": plan["amount"], "amount_cents": plan["amount_cents"],
                                                  "user_id": user.id, "user_email": user.email})
    await db.checkout_attempts.update_one({"_id": f"{user.id}:{plan['product']}", "tx_id": a["tx_id"]}, {"$set": {"session_id": s.id}})
    return {"checkout_url": s.url, "session_id": s.id, "reference": a["tx_id"]}


async def _new_transaction(db, tx_id, session_id, fields):
    row = dict(fields, id=tx_id, session_id=session_id, currency=CURRENCY, payment_status="pending", status="initiated", test_mode=True, created_at=now().isoformat())
    try:
        await db.payment_transactions.update_one({"id": tx_id}, {"$setOnInsert": row}, upsert=True)
    except DuplicateKeyError:
        pass


async def _expire(db, session_id, why):
    try:
        await call(client().checkout.sessions.expire, session_id)
    except BillingError as e:
        if e.status == 400:                                        # it was paid or had already ended: find out which
            await fulfil(db, session_id)
            return
        raise
    await db.payment_transactions.update_one({"session_id": session_id, "payment_status": {"$ne": "paid"}}, {"$set": {"status": why, "payment_status": "unpaid", "updated_at": now().isoformat()}})


async def _paid_plan(invoice):
    """The plan a paid invoice was for, and None when nothing in it is one of ours."""
    best = None
    for ln in invoice.lines.data:
        pr = ln.pricing.price_details.price if ln.pricing and ln.pricing.price_details else None
        if pr and ln.amount >= 0:
            plan = plan_of(await call(client().prices.retrieve, pr))
            if plan and (best is None or ln.period.end >= best[0]):
                best = (ln.period.end, plan)
    return best[1] if best else None


async def sync_subscription(db, sub_id):
    """Bring one account in line with what Stripe says now. The plan a person gets is the plan of the last invoice they PAID, so an
    unpaid renewal or a plan change that starts next month never changes access early."""
    c = client()
    s = await call(c.subscriptions.retrieve, sub_id, expand=["latest_invoice"])
    uid, asked = (s.metadata or {}).get("user_id"), PAID_PLANS.get((s.metadata or {}).get("plan_id"))
    user = await db.users.find_one({"id": uid}, {"_id": 0}) if uid else None
    if not user or not asked:
        logger.warning("Subscription %s is not one of ours", sub_id)
        return None
    item, product = s["items"].data[0], asked["product"]
    key, wanted = f"{uid}:{product}", plan_of(item.price) or asked
    doc = await db.subscriptions.find_one({"_id": key}) or {}
    other = doc.get("stripe_subscription_id")
    if other and other != s.id:
        if s.status not in LIVE_STATES:
            return doc                                             # late news about an old, ended subscription
        if doc.get("status") in LIVE_STATES and doc.get("created", 0) <= s.created:
            await call(c.subscriptions.cancel, s.id)               # a second one for the same product must never keep charging
            await db.billing_alerts.update_one({"_id": f"duplicate:{s.id}"}, {"$setOnInsert": {"type": "Second subscription stopped", "user_id": uid, "kept": other, "stopped": s.id, "amount": wanted["amount"],
                                                                                              "action": "Refund the extra payment in Stripe.", "created_at": now().isoformat()}}, upsert=True)
            logger.error("Second subscription %s stopped; refund needed", s.id)
            return doc
        doc = {}
    inv = s.latest_invoice if not isinstance(s.latest_invoice, str) else None
    paid = await _paid_plan(inv) if inv and inv.status == "paid" else None
    plan = paid or PAID_PLANS.get(doc.get("plan_id"))               # nothing ever paid: no plan, so no access
    new = {"user_id": uid, "product": product, "stripe_subscription_id": s.id, "status": s.status, "plan_id": plan["id"] if plan else None, "created": s.created,
           "pending_plan_id": wanted["id"] if plan and wanted["id"] != plan["id"] and s.status in LIVE_STATES else None,
           "current_period_end": _iso(item.current_period_end), "cancel_at_period_end": bool(s.cancel_at_period_end), "updated_at": now().isoformat()}
    if s.status == "past_due":
        new["grace_started"] = doc.get("grace_started") or now().isoformat()
    else:
        new["grace_started"] = doc.get("grace_started") if s.status == "unpaid" else None
    new["started_at"] = doc.get("started_at") or now().isoformat()
    await db.subscriptions.update_one({"_id": key}, {"$set": new}, upsert=True)
    if inv and inv.status == "paid" and inv.billing_reason != "subscription_create" and plan:
        await _record_renewal(db, user, plan, inv, s.id)
    return await _apply(db, uid, product)


async def _record_renewal(db, user, plan, inv, sub_id):
    row = {"id": uuid.uuid4().hex, "type": "subscription", "renewal": True, "invoice_id": inv.id, "stripe_subscription_id": sub_id, "plan_id": plan["id"], "plan_name": plan["name"], "amount": inv.amount_paid / 100,
           "amount_cents": inv.amount_paid, "currency": inv.currency, "user_id": user["id"], "user_email": user["email"], "payment_status": "paid", "status": "complete", "processed": True, "test_mode": True,
           "created_at": _iso(inv.created), "paid_at": now().isoformat()}
    try:
        await db.payment_transactions.update_one({"invoice_id": inv.id}, {"$setOnInsert": row}, upsert=True)
    except DuplicateKeyError:
        pass


def _state(sub):
    """What the account should have, from the stored subscription: (tier or None, billing status)."""
    if sub["status"] in ("active", "trialing"):
        return sub.get("plan_id"), "active"
    if sub["status"] in ("past_due", "unpaid"):
        started = datetime.fromisoformat(sub["grace_started"]) if sub.get("grace_started") else now()
        return sub.get("plan_id"), "suspended" if sub["status"] == "unpaid" or now() - started >= timedelta(days=GRACE_DAYS) else "grace_period"
    return None, "active"


async def _apply(db, uid, product):
    sub = await db.subscriptions.find_one({"_id": f"{uid}:{product}"})
    plan_id, billing = _state(sub)
    tier = ALL_PLANS[plan_id]["tier"] if plan_id else FREE_TIER[product]
    shown = {"plan_id": plan_id, "status": sub["status"] if plan_id else "none" if sub["status"] in LIVE_STATES else "canceled", "started_at": sub.get("started_at"), "current_period_end": sub.get("current_period_end"), "cancel_at_period_end": sub.get("cancel_at_period_end")}
    live = sub["stripe_subscription_id"] if sub["status"] in LIVE_STATES else None
    if product == "viewer":
        f = {"subscription_tier": tier, "billing_status": billing, "grace_period_start": sub.get("grace_started"), "stripe_subscription_id": live, "subscription": shown}
    else:
        f = {"creator_tier": tier, "creator_billing_status": billing, "creator_grace_period_start": sub.get("grace_started"), "creator_subscription": shown}
    await db.users.update_one({"id": uid}, {"$set": f})
    return sub


async def _live_subscription(db, user, product):
    sub = await db.subscriptions.find_one({"_id": f"{user.id}:{product}"})
    if product not in FREE_TIER or not sub or sub["status"] not in LIVE_STATES:
        raise BillingError(404, "There is no active subscription to change.", "no_subscription")
    return sub


async def cancel_subscription(db, user, product):
    """Access stays until the paid period ends. When the last payment failed there is no paid period left, so it ends at once."""
    sub = await _live_subscription(db, user, product)
    c = client()
    if sub["status"] in ("past_due", "unpaid"):
        await call(c.subscriptions.cancel, sub["stripe_subscription_id"])
    else:
        await call(c.subscriptions.update, sub["stripe_subscription_id"], cancel_at_period_end=True)
    await sync_subscription(db, sub["stripe_subscription_id"])
    return await account(db, user)


async def resume_subscription(db, user, product):
    sub = await _live_subscription(db, user, product)
    await call(client().subscriptions.update, sub["stripe_subscription_id"], cancel_at_period_end=False)
    await sync_subscription(db, sub["stripe_subscription_id"])
    return await account(db, user)


async def change_plan(db, user, plan_id):
    """Up or down, from the next billing date, as the plans page promises. Nothing is charged today."""
    plan = PAID_PLANS.get(plan_id)
    if not plan:
        raise BillingError(400, "This plan cannot be bought.", "unknown_plan")
    await _may_buy(db, user, plan)
    sub = await _live_subscription(db, user, plan["product"])
    if sub["status"] not in ("active", "trialing"):
        raise BillingError(409, "Pay the open bill first, then change the plan.", "payment_due")
    c = client()
    s = await call(c.subscriptions.retrieve, sub["stripe_subscription_id"])
    await call(c.subscriptions.update, s.id, items=[{"id": s["items"].data[0].id, "price": await price_for(plan)}], proration_behavior="none", cancel_at_period_end=False)
    await sync_subscription(db, s.id)
    return await account(db, user)


async def portal(db, user, site):
    """Stripe's own page to change the card, pay an open bill and see receipts."""
    c = client()
    cid = await customer_for(db, user)
    have = [x for x in (await call(c.billing_portal.configurations.list, active=True, limit=20)).data if (x.metadata or {}).get("site") == "flixsync"]
    conf = have[0] if have else await call(c.billing_portal.configurations.create, idem="portal:flixsync:1", metadata={"site": "flixsync"}, business_profile={"headline": "FlixSyncTV billing"},
                                           features={"payment_method_update": {"enabled": True}, "invoice_history": {"enabled": True}, "subscription_cancel": {"enabled": False}, "customer_update": {"enabled": False}})
    s = await call(c.billing_portal.sessions.create, customer=cid, configuration=conf.id, return_url=site + "/account")
    return {"portal_url": s.url}


async def account(db, user):
    """Subscription status as the account page shows it."""
    out = {}
    for product in FREE_TIER:
        sub = await db.subscriptions.find_one({"_id": f"{user.id}:{product}"})
        if sub:
            await _apply(db, user.id, product)                     # a grace period that has run out takes effect here too
            plan_id, billing = _state(sub)
            left = max(0, GRACE_DAYS - (now() - datetime.fromisoformat(sub["grace_started"])).days) if sub.get("grace_started") and billing == "grace_period" else 0
            out[product] = {"plan_id": plan_id, "tier": ALL_PLANS[plan_id]["tier"] if plan_id else FREE_TIER[product], "status": billing, "stripe_status": sub["status"], "grace_period_days_remaining": left,
                            "current_period_end": sub.get("current_period_end"), "cancel_at_period_end": bool(sub.get("cancel_at_period_end")) and sub["status"] in LIVE_STATES,
                            "pending_plan_id": sub.get("pending_plan_id"), "can_manage": sub["status"] in LIVE_STATES}
        else:
            doc = await db.users.find_one({"id": user.id}, {"_id": 0, "subscription_tier": 1, "billing_status": 1, "creator_tier": 1}) or {}
            tier = (doc.get("subscription_tier") if product == "viewer" else doc.get("creator_tier")) or FREE_TIER[product]
            pid = f"{product}_{tier}"
            out[product] = {"plan_id": pid if pid in PAID_PLANS else None, "tier": tier, "status": (doc.get("billing_status") if product == "viewer" else None) or "active", "stripe_status": None,
                            "grace_period_days_remaining": 0, "current_period_end": None, "cancel_at_period_end": False, "pending_plan_id": None, "can_manage": False}
    return out


async def sweep_grace(db):
    """Suspend accounts whose 14 days have run out, for people who never open the site."""
    n = 0
    async for sub in db.subscriptions.find({"status": "past_due"}):
        if _state(sub)[1] == "suspended":
            await _apply(db, sub["user_id"], sub["product"])
            n += 1
    return n


async def sweep_forever(db):
    while True:
        try:
            await sweep_grace(db)
        except Exception as e:  # noqa: BLE001 - a missed hour is caught by the next one
            logger.error("Grace period check failed: %s", type(e).__name__)
        await asyncio.sleep(3600)


# ---------------- tips ----------------
async def creator_name(db, doc):
    """Never the email address: a chosen name, else something they published."""
    for f in ("display_name", "channel_name", "name"):
        if doc.get(f):
            return str(doc[f])[:60]
    p = await db.projects.find_one({"creator_id": doc["id"], "status": "published"}, {"_id": 0, "title": 1})
    return f"Creator of {p['title'][:50]}" if p and p.get("title") else f"Creator {doc['id'][:6]}"


async def creators(db, q="", limit=50):
    pub = {}
    async for p in db.projects.find({"status": "published"}, {"_id": 0, "creator_id": 1, "title": 1, "thumbnail_url": 1}):
        pub.setdefault(p["creator_id"], []).append(p)
    out = []
    async for u in db.users.find({"id": {"$in": list(pub)}, "role": "creator"}, {"_id": 0, "id": 1, "display_name": 1, "channel_name": 1, "name": 1}):
        titles = [p["title"] for p in pub[u["id"]] if p.get("title")]
        row = {"id": u["id"], "name": await creator_name(db, u), "titles": titles[:3], "image": next((p["thumbnail_url"] for p in pub[u["id"]] if p.get("thumbnail_url")), None)}
        if not q or q.lower() in " ".join([row["name"]] + titles).lower():
            out.append(row)
    return sorted(out, key=lambda r: r["name"].lower())[:limit]


async def start_tip(db, user, creator_id, amount_cents, message, request_id, site):
    if not isinstance(amount_cents, int) or not TIP_MIN <= amount_cents <= TIP_MAX:
        raise BillingError(400, "Tips can be from $1.00 to $500.00.", "bad_amount")
    creator = await db.users.find_one({"id": creator_id, "role": "creator"}, {"_id": 0})
    if not creator:
        raise BillingError(404, "This creator was not found.", "no_creator")
    if creator_id == user.id:
        raise BillingError(400, "You cannot tip yourself.", "self_tip")
    c, tip_key, name = client(), f"{user.id}:{request_id}", await creator_name(db, creator)
    customer = await customer_for(db, user)
    row = {"id": uuid.uuid4().hex, "tip_key": tip_key, "type": "donation", "creator_id": creator_id, "creator_name": name, "user_id": user.id, "user_email": user.email, "donor_email": user.email, "amount": amount_cents / 100, "amount_cents": amount_cents,
           "currency": CURRENCY, "message": (message or "").strip()[:500] or None, "payment_status": "pending", "status": "initiated", "test_mode": True, "created_at": now().isoformat(), "site": site,
           "expires_at": int((now() + timedelta(minutes=CHECKOUT_MINUTES)).timestamp())}
    try:                                                          # the first request with this id wins; a double click finds its row
        tx = await db.payment_transactions.find_one_and_update({"tip_key": tip_key}, {"$setOnInsert": row}, upsert=True, return_document=ReturnDocument.AFTER)
    except DuplicateKeyError:
        tx = await db.payment_transactions.find_one({"tip_key": tip_key})
    if (tx["creator_id"], tx["amount_cents"]) != (creator_id, amount_cents):
        raise BillingError(409, "This tip was already started with other details. Please start again.", "changed")
    if tx["payment_status"] == "paid" or tx["status"] in ("cancelled", "expired"):
        raise BillingError(409, "This tip is already finished. Please start a new one.", "finished")
    meta = {"type": "donation", "tx_id": tx["id"], "creator_id": creator_id, "user_id": user.id}
    s = await call(c.checkout.sessions.create, idem=f"tip:{tx['id']}", mode="payment", customer=customer, client_reference_id=user.id, line_items=[{"quantity": 1, "price_data": {"currency": CURRENCY, "unit_amount": tx["amount_cents"], "product_data": {"name": f"Tip for {tx['creator_name']}"}}}],
                   success_url=tx["site"] + "/payment/success?session_id={CHECKOUT_SESSION_ID}", cancel_url=f"{tx['site']}/payment/cancel?reference={tx['id']}", expires_at=tx["expires_at"], metadata=meta, payment_intent_data={"metadata": meta})
    await db.payment_transactions.update_one({"id": tx["id"]}, {"$set": {"session_id": s.id}})
    return {"checkout_url": s.url, "session_id": s.id, "reference": tx["id"]}


def creator_share(cents):
    return (cents * CREATOR_TIP_PERCENT + 50) // 100


async def _tip_paid(db, s):
    tx = await db.payment_transactions.find_one({"id": (s.metadata or {}).get("tx_id")})
    if not tx:
        raise BillingError(500, "Tip record missing", "missing_record")
    if s.amount_total != tx["amount_cents"] or s.currency != tx["currency"]:
        await db.payment_transactions.update_one({"id": tx["id"]}, {"$set": {"status": "needs_review", "payment_status": "paid"}})
        logger.error("Tip %s: paid amount differs from the record", tx["id"])
        return
    try:                                                          # one line per checkout, whatever number of times this runs
        await db.creator_ledger.insert_one({"_id": f"tip:{s.id}", "kind": "tip", "creator_id": tx["creator_id"], "transaction_id": tx["id"], "tip_cents": tx["amount_cents"], "creator_cents": creator_share(tx["amount_cents"]),
                                            "platform_cents": tx["amount_cents"] - creator_share(tx["amount_cents"]), "currency": tx["currency"], "message": tx.get("message"), "test_mode": True, "created_at": now().isoformat()})
    except DuplicateKeyError:
        pass
    await db.payment_transactions.update_one({"id": tx["id"], "payment_status": {"$nin": ["paid", "refunded", "partially_refunded"]}},
                                             {"$set": {"payment_status": "paid", "status": "complete", "processed": True, "payment_intent": s.payment_intent, "session_id": s.id, "paid_at": now().isoformat()}, "$unset": {"last_error": ""}})


async def creator_statement(db, creator_id, limit=100):
    """What a creator has been given, line by line. Totals are always added up from the lines."""
    rows = [r async for r in db.creator_ledger.find({"creator_id": creator_id}).sort("created_at", -1)]
    old = await db.creator_balances.find_one({"creator_id": creator_id}, {"_id": 0}) or {}      # from before this ledger existed; kept, never changed
    total = lambda f: sum(r.get(f, 0) for r in rows) / 100
    clean = [{"id": r["_id"], "kind": r["kind"], "date": r["created_at"], "tip": r["tip_cents"] / 100, "creator_amount": r["creator_cents"] / 100, "platform_fee": r["platform_cents"] / 100, "message": r.get("message"), "currency": r["currency"]} for r in rows]
    return {"balance": {"creator_id": creator_id, "pending_balance": round(total("creator_cents") + float(old.get("pending_balance") or 0), 2), "available_balance": float(old.get("available_balance") or 0),
                        "total_donations": round(total("tip_cents") + float(old.get("total_donations") or 0), 2), "earlier_balance": float(old.get("pending_balance") or 0)},
            "creator_percent": CREATOR_TIP_PERCENT, "transactions": clean[:limit], "count": len(clean)}


# ---------------- results from Stripe ----------------
async def fulfil(db, session_id):
    """Read a checkout from Stripe and record its result. Safe to repeat."""
    s = await call(client().checkout.sessions.retrieve, session_id)
    kind = (s.metadata or {}).get("type")
    if kind not in ("subscription", "donation"):
        return s
    if s.payment_status == "paid" and s.status == "complete":
        if kind == "donation":
            await _tip_paid(db, s)
        else:
            await sync_subscription(db, s.subscription)
            await db.payment_transactions.update_one({"session_id": s.id, "payment_status": {"$nin": ["paid", "refunded", "partially_refunded"]}},
                                                     {"$set": {"payment_status": "paid", "status": "complete", "processed": True, "invoice_id": s.invoice, "stripe_subscription_id": s.subscription, "paid_at": now().isoformat()}, "$unset": {"last_error": ""}})
    elif s.status == "expired":
        await db.payment_transactions.update_one({"session_id": s.id, "payment_status": {"$ne": "paid"}, "status": "initiated"}, {"$set": {"status": "expired", "payment_status": "unpaid", "updated_at": now().isoformat()}})
    return s


async def cancelled(db, user, reference):
    """The person came back without paying: close the checkout so it cannot be paid later by mistake."""
    tx = await db.payment_transactions.find_one({"id": reference, "user_id": user.id})
    if not tx:
        raise BillingError(404, "This payment was not found.", "not_found")
    if tx["payment_status"] in ("pending", "failed") and tx.get("session_id"):
        await _expire(db, tx["session_id"], "cancelled")
        tx = await db.payment_transactions.find_one({"id": reference})
    return public_transaction(tx)


async def status(db, user, session_id):
    tx = await db.payment_transactions.find_one({"session_id": session_id, "user_id": user.id})
    if not tx:
        raise BillingError(404, "This payment was not found.", "not_found")
    if tx["payment_status"] in ("pending", "failed"):
        await fulfil(db, session_id)
        tx = await db.payment_transactions.find_one({"session_id": session_id})
    return public_transaction(tx)


def public_transaction(t):
    keep = ("id", "type", "plan_id", "plan_name", "creator_id", "creator_name", "amount", "currency", "message", "payment_status", "status", "created_at", "paid_at", "refunded", "renewal", "last_error", "session_id")
    return {k: t[k] for k in keep if t.get(k) is not None}


async def _refund(db, charge):
    c, meta = client(), charge.metadata or {}
    tx = await db.payment_transactions.find_one({"id": meta.get("tx_id")}) if meta.get("tx_id") else None
    if not tx and charge.payment_intent:
        links = (await call(c.invoice_payments.list, payment={"type": "payment_intent", "payment_intent": charge.payment_intent}, limit=1)).data
        tx = await db.payment_transactions.find_one({"invoice_id": links[0].invoice}) if links else None
    if not tx:
        return
    back = charge.amount_refunded
    await db.payment_transactions.update_one({"id": tx["id"]}, {"$set": {"refunded": back / 100, "payment_status": "refunded" if back >= charge.amount else "partially_refunded", "updated_at": now().isoformat()}})
    if tx["type"] == "donation":
        await _take_back(db, tx, f"refund:{charge.id}", "refund", back)


async def _take_back(db, tx, key, kind, cents):
    share = creator_share(cents)
    await db.creator_ledger.update_one({"_id": key}, {"$set": {"kind": kind, "creator_id": tx["creator_id"], "transaction_id": tx["id"], "tip_cents": -cents, "creator_cents": -share, "platform_cents": -(cents - share), "currency": tx["currency"], "test_mode": True},
                                                       "$setOnInsert": {"created_at": now().isoformat()}}, upsert=True)


async def handle_event(db, event):
    c, t, o = client(), event.type, event.data.object
    if t.startswith("checkout.session."):
        if t == "checkout.session.async_payment_failed":
            await db.payment_transactions.update_one({"session_id": o.id, "payment_status": {"$ne": "paid"}}, {"$set": {"payment_status": "failed", "status": "failed", "updated_at": now().isoformat()}})
        else:
            await fulfil(db, o.id)
    elif t.startswith("customer.subscription."):
        await sync_subscription(db, o.id)
    elif t in ("invoice.paid", "invoice.payment_failed"):
        d = o.parent.subscription_details if o.parent and o.parent.type == "subscription_details" else None
        if d and d.subscription:
            await sync_subscription(db, d.subscription if isinstance(d.subscription, str) else d.subscription.id)
    elif t == "payment_intent.payment_failed":
        err, tx_id = o.last_payment_error, (o.metadata or {}).get("tx_id")
        if tx_id:
            await db.payment_transactions.update_one({"id": tx_id, "payment_status": {"$in": ["pending", "failed"]}},
                                                     {"$set": {"payment_status": "failed", "last_error": (err.decline_code or err.code) if err else "declined", "updated_at": now().isoformat()}})
    elif t == "charge.refunded":
        await _refund(db, await call(c.charges.retrieve, o.id))
    elif t in ("charge.dispute.created", "charge.dispute.closed"):
        ch = await call(c.charges.retrieve, o.charge)
        tx = await db.payment_transactions.find_one({"id": (ch.metadata or {}).get("tx_id"), "type": "donation"})
        if tx:
            await _take_back(db, tx, f"dispute:{o.id}", "dispute", 0 if o.status == "won" else o.amount)


async def receive_webhook(db, payload, signature):
    secret = os.environ.get("STRIPE_WEBHOOK_SECRET", "").strip()
    if not secret:
        raise BillingError(503, "Webhooks are not set up.", "webhook_secret_missing")
    try:
        event = stripe.Webhook.construct_event(payload, signature or "", secret)
    except (ValueError, stripe.SignatureVerificationError):
        raise BillingError(400, "Invalid signature.", "bad_signature") from None
    if TEST_MODE_LOCK and event.livemode:
        logger.error("Live event refused: %s", event.id)
        raise BillingError(400, "Test mode only.", "test_mode_only")
    try:
        await db.stripe_events.insert_one({"_id": event.id, "type": event.type, "state": "working", "at": now().timestamp()})
    except DuplicateKeyError:
        seen = await db.stripe_events.find_one({"_id": event.id})
        if seen["state"] == "done":
            return {"received": True, "duplicate": True}
        took = await db.stripe_events.update_one({"_id": event.id, "at": seen["at"], "$or": [{"state": "failed"}, {"at": {"$lt": now().timestamp() - 120}}]}, {"$set": {"state": "working", "at": now().timestamp()}})
        if not took.modified_count:
            raise BillingError(409, "Already being handled.", "busy")   # Stripe sends it again later
    try:
        await handle_event(db, event)
    except Exception as e:
        await db.stripe_events.update_one({"_id": event.id}, {"$set": {"state": "failed", "error": type(e).__name__}})
        logger.error("Webhook %s (%s) failed: %s", event.id, event.type, type(e).__name__)
        raise BillingError(500, "Not recorded; send it again.", "retry") from None
    await db.stripe_events.update_one({"_id": event.id}, {"$set": {"state": "done"}})
    return {"received": True}
