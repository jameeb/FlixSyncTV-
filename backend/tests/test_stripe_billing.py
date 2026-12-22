"""
Subscriptions and creator tips, through the site's own addresses and Stripe's official library, against a stand-in Stripe on this
machine (deploy/tests/fake_stripe.py). No Stripe account, no card and no money is involved. Database: MONGO_URL if one answers, else
an in-memory one. Run:  python tests/test_stripe_billing.py
"""
import asyncio, importlib.util, io, json, logging, os, re, sys, time, types, uuid
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
for extra in (os.environ.get("TEST_PYLIB"),): extra and sys.path.append(extra)
spec = importlib.util.spec_from_file_location("fake_stripe", next(p for p in (os.path.join(HERE, "../../deploy/tests/fake_stripe.py"), os.path.join(HERE, "../../_tools/deploy/tests/fake_stripe.py")) if os.path.exists(p)))
FS = importlib.util.module_from_spec(spec); spec.loader.exec_module(FS); srv = FS.serve(0); FS.CFG["deliver"] = False
SECRET, KEY = "whsec_" + uuid.uuid4().hex, "sk_test_" + uuid.uuid4().hex; FS.CFG["secret"] = SECRET
os.environ.update(STRIPE_SECRET_KEY=KEY, STRIPE_WEBHOOK_SECRET=SECRET, STRIPE_API_BASE=f"http://127.0.0.1:{srv.server_port}", PUBLIC_SITE_URL="https://site.test"); os.environ.pop("CORS_ORIGINS", None)
log = io.StringIO(); logging.basicConfig(level=logging.DEBUG, stream=log, force=True)
from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel
import httpx, stripe
results = []
def check(name, ok, detail=""):
    results.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {str(detail)[:600]}"), flush=True)

async def database():
    if os.environ.get("MONGO_URL"):
        from motor.motor_asyncio import AsyncIOMotorClient
        c = AsyncIOMotorClient(os.environ["MONGO_URL"], serverSelectionTimeoutMS=3000)
        try: await c.admin.command("ping"); return c["billing_" + uuid.uuid4().hex[:8]], "MongoDB"
        except Exception: pass
    from mongomock_motor import AsyncMongoMockClient
    return AsyncMongoMockClient()["t"], "in-memory database"

async def main():
    db, kind = await database(); print("database:", kind)
    class User(BaseModel): id: str; email: str; role: str = "viewer"
    async def me(authorization: str = Header(default="")):
        d = await db.users.find_one({"id": authorization.replace("Bearer ", "")}, {"_id": 0})
        if not d: raise HTTPException(401, "no")
        return User(**{k: d[k] for k in ("id", "email", "role")})
    sys.modules["auth"] = types.SimpleNamespace(User=User, get_current_user=me); sys.modules["db"] = types.SimpleNamespace(db=db)
    from routes import stripe_routes as R; from services import stripe_billing as B, billing_integrity_service as I; from services.stream_sessions_service import screens_for_user
    app = FastAPI(); app.include_router(R.router); await B.ensure_indexes(db)
    web = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://site.test", headers={"origin": "https://site.test"})
    async def user(role="viewer", **k):
        u = {"id": uuid.uuid4().hex, "email": f"{uuid.uuid4().hex[:8]}@x.io", "role": role, "subscription_tier": "free", "billing_status": "active", **k}; await db.users.insert_one(dict(u)); return u
    async def req(m, path, u=None, **k): return await web.request(m, "/api/payments" + path, headers={"authorization": "Bearer " + u["id"]} if u else {}, **k)
    async def doc(u): return await db.users.find_one({"id": u["id"]})
    sent = [0]
    async def hook(e, secret=SECRET, t=None, body=None):
        p = body or json.dumps(e); return await web.post("/api/payments/webhook/stripe", content=p, headers={"stripe-signature": FS.sign(p, secret, t)})
    async def flush(only=None, order=1):
        ev = FS.EVENTS[sent[0]:]; sent[0] = len(FS.EVENTS); return [(await hook(e)).status_code for e in ev[::order] if not only or e["type"] in only]
    async def buy(u, plan, pay=True, deliver=True):
        r = await req("POST", "/checkout/subscription", u, json={"plan_id": plan})
        if pay and r.status_code == 200:
            FS.control("pay", {"session": r.json()["session_id"]})
            if deliver: await flush()
        return r
    async def sub(u, product="viewer"): return FS.DB["sub"][(await db.subscriptions.find_one({"_id": f"{u['id']}:{product}"}))["stripe_subscription_id"]]
    tips = lambda u: req("GET", f"/creator/balance/{u['id']}", u)

    # --- prices ---
    pl = (await req("GET", "/plans")).json(); have = {p["id"]: p["amount"] for p in pl["plans"]}
    check("plans and prices are exactly the established ones", have == {"viewer_basic": 5.99, "viewer_plus": 9.99, "viewer_premium": 14.99, "creator_basic": 0.0, "creator_pro": 14.99, "creator_premium": 39.99, "creator_ultimate": 99.99} and [p["id"] for p in pl["plans"] if p["invite_only"]] == ["creator_ultimate"], have)
    # --- successful checkout ---
    a = await user(); check("buying needs a login", (await req("POST", "/checkout/subscription", json={"plan_id": "viewer_basic"})).status_code in (401, 403))
    r = await buy(a, "viewer_plus", pay=False); s = FS.DB["session"][r.json()["session_id"]]; p = FS.DB["price"][s["_line"]]
    check("checkout: Stripe is asked for exactly $9.99 a month, in dollars", (p["unit_amount"], p["currency"], p["recurring"]["interval"], s["mode"]) == (999, "usd", "month", "subscription") and r.json()["checkout_url"] == s["url"])
    check("nothing is unlocked before payment", (await doc(a))["subscription_tier"] == "free" and (await req("GET", f"/status/{s['id']}", a)).json()["payment_status"] == "pending")
    FS.control("pay", {"session": s["id"]}); codes = await flush(); d = await doc(a); st = (await req("GET", "/subscription", a)).json()["viewer"]
    check("paid: the account is Plus and active, and the payment is recorded", set(codes) == {200} and d["subscription_tier"] == "plus" and d["billing_status"] == "active" and st["plan_id"] == "viewer_plus" and st["status"] == "active" and st["can_manage"], (codes, st))
    tx = (await req("GET", "/transactions", a)).json()["transactions"]; check("one payment of $9.99 in the person's history", len(tx) == 1 and tx[0]["amount"] == 9.99 and tx[0]["payment_status"] == "paid", tx)
    check("Plus may play on 4 screens", screens_for_user(d) == 4, screens_for_user(d))
    b = await user(); r = await buy(b, "viewer_basic", deliver=False); sent[0] = len(FS.EVENTS); s = (await req("GET", f"/status/{r.json()['session_id']}", b)).json()
    check("the thank-you page alone activates the plan when the webhook is late", s["payment_status"] == "paid" and (await doc(b))["subscription_tier"] == "basic", s)
    for e in [x for x in FS.EVENTS if (x["data"]["object"].get("metadata") or {}).get("user_id") == b["id"]]: await hook(e)
    check("and the late webhooks change nothing", len((await req("GET", "/transactions", b)).json()["transactions"]) == 1)
    c = await user(); await buy(c, "viewer_premium", deliver=False); await flush(order=-1); d = await doc(c)
    check("webhooks in the wrong order give the same result", d["subscription_tier"] == "premium" and len((await req("GET", "/transactions", c)).json()["transactions"]) == 1, d)
    # --- failed payment ---
    f = await user(); r = await buy(f, "viewer_basic", pay=False); FS.control("decline", {"session": r.json()["session_id"]}); await flush(); s = (await req("GET", f"/status/{r.json()['session_id']}", f)).json()
    check("declined card: shown as failed with the reason, no plan", s["payment_status"] == "failed" and s["last_error"] == "insufficient_funds" and (await doc(f))["subscription_tier"] == "free", s)
    FS.control("pay", {"session": r.json()["session_id"]}); await flush(); s = (await req("GET", f"/status/{r.json()['session_id']}", f)).json(); check("a second card on the same page still works", s["payment_status"] == "paid" and "last_error" not in s and (await doc(f))["subscription_tier"] == "basic", s)
    # --- cancelled checkout ---
    g = await user(); r = await buy(g, "viewer_plus", pay=False); x = (await req("POST", "/cancelled", g, json={"reference": r.json()["reference"]})).json()
    check("going back: recorded as cancelled, and that checkout can no longer be paid", x["status"] == "cancelled" and FS.DB["session"][r.json()["session_id"]]["status"] == "expired" and (await doc(g))["subscription_tier"] == "free", x)
    check("nobody else can cancel or see it", (await req("POST", "/cancelled", f, json={"reference": r.json()["reference"]})).status_code == 404 and (await req("GET", f"/status/{r.json()['session_id']}", f)).status_code == 404)
    r2 = await buy(g, "viewer_plus"); check("a new checkout after cancelling works", r2.json()["session_id"] != r.json()["session_id"] and (await doc(g))["subscription_tier"] == "plus")
    e = await user(); r = await buy(e, "viewer_basic", pay=False); FS.api("POST", f"checkout/sessions/{r.json()['session_id']}/expire", {}); await flush(); check("an abandoned checkout is recorded as expired", (await req("GET", "/transactions", e)).json()["transactions"][0]["status"] == "expired")
    # --- duplicates ---
    h = await user(); rs = await asyncio.gather(*[buy(h, "viewer_basic", pay=False) for _ in range(6)]); ids = {x.json().get("session_id") for x in rs}
    check("six clicks at once open one checkout", all(x.status_code == 200 for x in rs) and len(ids) == 1 and len((await req("GET", "/transactions", h)).json()["transactions"]) == 1, [(x.status_code, x.text[:90]) for x in rs])
    r = await buy(h, "viewer_premium", pay=False); check("choosing another plan closes the first checkout, so both cannot be paid", FS.DB["session"][ids.pop()]["status"] == "expired" and r.status_code == 200)
    r = await buy(a, "viewer_plus"); q = await buy(a, "viewer_basic"); check("a subscriber cannot buy twice", r.status_code == 409 and q.status_code == 409 and q.headers["x-billing-code"] == "change_plan", (r.text, q.text))
    e0 = next(x for x in FS.EVENTS if x["type"] == "checkout.session.completed"); r = await hook(e0); check("the same webhook twice is handled once", r.json().get("duplicate") is True)
    k = await user(); r = await buy(k, "viewer_basic"); m = await sub(k); twin = dict(json.loads(json.dumps(m)), id="sub_test_twin", created=m["created"] + 5); FS.DB["sub"]["sub_test_twin"] = twin; FS.event("customer.subscription.created", twin); await flush()
    check("a second subscription made some other way is stopped and reported to the owner", twin["status"] == "canceled" and m["status"] == "active" and (await doc(k))["subscription_tier"] == "basic" and any(z["type"] == "Second subscription stopped" for z in (await I.run_checks(db))["alerts"]))
    # --- renewals ---
    m = await sub(a); end0 = (await req("GET", "/subscription", a)).json()["viewer"]["current_period_end"]; FS.control("renew", {"sub": m["id"]}); await flush(); await flush(); st = (await req("GET", "/subscription", a)).json()["viewer"]; tx = (await req("GET", "/transactions", a)).json()["transactions"]
    check("renewal: a second $9.99 payment, a later end date, still active", len(tx) == 2 and sum(t["amount"] for t in tx) == 19.98 and any(t.get("renewal") for t in tx) and st["current_period_end"] > end0 and st["status"] == "active", (tx, st))
    FS.control("renew", {"sub": m["id"], "ok": "false"}); await flush(); st = (await req("GET", "/subscription", a)).json()["viewer"]; d = await doc(a)
    check("failed renewal: 14 days of grace, plan kept, no payment recorded", st["status"] == "grace_period" and st["tier"] == "plus" and st["grace_period_days_remaining"] in (13, 14) and d["billing_status"] == "grace_period" and len((await req("GET", "/transactions", a)).json()["transactions"]) == 2, st)
    await db.subscriptions.update_one({"_id": a["id"] + ":viewer"}, {"$set": {"grace_started": (datetime.now(timezone.utc) - timedelta(days=15)).isoformat()}}); n = await B.sweep_grace(db); check("after 14 days the account is suspended, even if nobody opens it", n == 1 and (await doc(a))["billing_status"] == "suspended")
    FS.control("settle", {"sub": m["id"]}); await flush(); d = await doc(a); check("paying the open bill brings the account back", d["billing_status"] == "active" and d["subscription_tier"] == "plus" and d["grace_period_start"] is None, d)
    # --- plan change and cancellation ---
    r = await req("POST", "/subscription/change", a, json={"plan_id": "viewer_premium"}); st = r.json()["viewer"]; paid = len((await req("GET", "/transactions", a)).json()["transactions"])
    check("plan change: starts next billing date, nothing charged today", st["plan_id"] == "viewer_plus" and st["pending_plan_id"] == "viewer_premium" and (await doc(a))["subscription_tier"] == "plus", st)
    FS.control("renew", {"sub": m["id"]}); await flush(); tx = (await req("GET", "/transactions", a)).json()["transactions"]; check("then the next bill is $14.99 and the account is Premium", (await doc(a))["subscription_tier"] == "premium" and len(tx) == paid + 1 and tx[0]["amount"] == 14.99, tx[:2])
    st = (await req("POST", "/subscription/cancel", a, json={"product": "viewer"})).json()["viewer"]; check("cancel: access stays to the end of the paid month", st["cancel_at_period_end"] and st["tier"] == "premium" and st["status"] == "active", st)
    st = (await req("POST", "/subscription/resume", a, json={"product": "viewer"})).json()["viewer"]; check("a cancellation can be taken back", not st["cancel_at_period_end"]); await req("POST", "/subscription/cancel", a, json={"product": "viewer"})
    FS.control("renew", {"sub": m["id"]}); await flush(); d = await doc(a); st = (await req("GET", "/subscription", a)).json()["viewer"]
    check("at the end of the month the account goes back to Free, with no further charge", d["subscription_tier"] == "free" and d["billing_status"] == "active" and not st["can_manage"] and len((await req("GET", "/transactions", a)).json()["transactions"]) == paid + 1, (d, st))
    r = await buy(a, "viewer_basic"); check("and can subscribe again later", r.status_code == 200 and (await doc(a))["subscription_tier"] == "basic", r.text)
    old = next(x for x in FS.EVENTS if x["type"] == "customer.subscription.deleted" and x["data"]["object"]["id"] == m["id"]); await hook(dict(old, id="evt_test_late")); check("late news about the old subscription does not end the new one", (await doc(a))["subscription_tier"] == "basic")
    check("cancelling with nothing to cancel is refused", (await req("POST", "/subscription/cancel", e, json={"product": "viewer"})).status_code == 404)
    r = await req("POST", "/portal", a); check("billing page: Stripe's own page, returning to the account page", r.status_code == 200 and "account" in r.json()["portal_url"], r.text)
    # --- creator plans ---
    v, w, adm = await user(), await user("creator"), await user("admin"); check("creator plans need a creator account", (await buy(v, "creator_pro")).status_code == 403)
    r = await buy(w, "creator_ultimate"); check("Ultimate is refused without an invitation", r.status_code == 403 and r.headers["x-billing-code"] == "invite_only")
    check("only the owner can invite", (await req("POST", "/invites/ultimate", w, json={"email": w["email"]})).status_code == 403); await req("POST", "/invites/ultimate", adm, json={"email": w["email"].upper()})
    r = await buy(w, "creator_ultimate", pay=False); check("with an invitation it costs $99.99", r.status_code == 200 and FS.DB["session"][r.json()["session_id"]]["amount_total"] == 9999, r.text)
    await buy(w, "creator_pro"); await buy(w, "viewer_basic"); d = await doc(w); check("creator plan and viewer plan live side by side", d["creator_tier"] == "pro" and d["subscription_tier"] == "basic" and len({z["session_id"] for z in (await req("GET", "/transactions", w)).json()["transactions"]}) == 3, d)
    check("the free Basic creator plan has no checkout", (await buy(w, "creator_basic")).status_code == 400)
    # --- tips ---
    cr = await user("creator", display_name="Mia Films"); await db.projects.insert_many([{"id": "p1", "creator_id": cr["id"], "status": "published", "title": "Harbor Lights"}, {"id": "p2", "creator_id": w["id"], "status": "private", "title": "Draft"}])
    l = (await req("GET", "/creators", v)).json(); check("creators can be picked by name; emails and unpublished creators are not shown", [z["name"] for z in l["creators"]] == ["Mia Films"] and "@" not in json.dumps(l) and l["presets"] == [2, 5, 10, 20], l)
    check("search finds a creator by title", len((await req("GET", "/creators", v, params={"q": "harbor"})).json()["creators"]) == 1 and not (await req("GET", "/creators", v, params={"q": "zzz"})).json()["creators"])
    async def tip(u, amount, rid=None, to=cr, **k): return await req("POST", "/checkout/donation", u, json={"creator_id": to["id"], "amount": amount, "request_id": rid or uuid.uuid4().hex, **k})
    bad = [(await tip(v, z)).status_code for z in (0.5, 500.01, -5, 5.005)]; check("amounts outside $1 to $500, or with part-cents, are refused", bad == [400] * 4, bad)
    check("no tips to yourself, or to someone who is not a creator", (await tip(cr, 5)).status_code == 400 and (await tip(v, 5, to=f)).status_code == 404)
    rid = uuid.uuid4().hex; rs = await asyncio.gather(*[tip(v, 7.35, rid, message="Loved it") for _ in range(5)]); sid = {x.json().get("session_id") for x in rs}; check("five clicks on one tip open one checkout", len(sid) == 1 and None not in sid, [x.text[:80] for x in rs]); sid = sid.pop()
    check("the tip page asks for the exact amount and names the creator", FS.DB["session"][sid]["amount_total"] == 735 and FS.DB["session"][sid]["_name"] == "Tip for Mia Films"); check("nothing is credited before payment", (await tips(cr)).json()["count"] == 0)
    FS.control("pay", {"session": sid}); await flush(); await asyncio.gather(*[req("GET", f"/status/{sid}", v) for _ in range(4)]); await hook(dict(next(z for z in FS.EVENTS if z["type"] == "checkout.session.completed" and z["data"]["object"]["id"] == sid), id="evt_test_again"))
    t = (await tips(cr)).json(); check("paid tip: one line, $7.35 given, $5.15 to the creator, $2.20 to the platform", t["count"] == 1 and (t["transactions"][0]["tip"], t["transactions"][0]["creator_amount"], t["transactions"][0]["platform_fee"], t["transactions"][0]["message"]) == (7.35, 5.15, 2.2, "Loved it") and t["balance"]["pending_balance"] == 5.15, t)
    check("the finished tip cannot be paid again", (await tip(v, 7.35, rid)).status_code == 409); check("another tip of the same amount is allowed", (r := await tip(v, 7.35)).status_code == 200)
    r2 = (await req("POST", "/cancelled", v, json={"reference": r.json()["reference"]})).json(); r = await tip(v, 20); FS.control("decline", {"session": r.json()["session_id"]}); await flush()
    check("cancelled and declined tips are recorded as such and credit nothing", r2["status"] == "cancelled" and (await req("GET", f"/status/{r.json()['session_id']}", v)).json()["payment_status"] == "failed" and (await tips(cr)).json()["count"] == 1)
    pi = FS.DB["session"][sid]["payment_intent"]; FS.control("refund", {"pi": pi, "amount": "300"}); await flush(); FS.control("refund", {"pi": pi, "amount": "435"}); await flush(); t = (await tips(cr)).json()
    check("refunds are taken back once, in full", t["balance"]["pending_balance"] == 0 and t["count"] == 2 and next(z for z in (await req("GET", "/transactions", v)).json()["transactions"] if z["session_id"] == sid)["payment_status"] == "refunded", t)
    r = await tip(v, 10); FS.control("pay", {"session": r.json()["session_id"]}); await flush(); pi = FS.DB["session"][r.json()["session_id"]]["payment_intent"]; FS.control("dispute", {"pi": pi, "type": "charge.dispute.created", "status": "needs_response"}); await flush(); lo = (await tips(cr)).json()["balance"]["pending_balance"]; FS.control("dispute", {"pi": pi, "type": "charge.dispute.closed", "status": "won"}); await flush()
    check("a disputed tip is held back, and returned when the dispute is won", lo == 0 and (await tips(cr)).json()["balance"]["pending_balance"] == 7.0, lo)
    check("a creator's statement is private to them and the owner", (await req("GET", f"/creator/balance/{cr['id']}", v)).status_code == 403 and (await req("GET", f"/creator/balance/{cr['id']}")).status_code == 401 and (await req("GET", f"/creator/balance/{cr['id']}", adm)).status_code == 200)
    # --- webhooks ---
    x = FS.event("customer.subscription.updated", await sub(b)); sent[0] = len(FS.EVENTS); one = json.dumps(x)
    codes = [(await hook(x, secret="whsec_wrong")).status_code, (await hook(x, t=int(time.time()) - 900)).status_code, (await web.post("/api/payments/webhook/stripe", content=one)).status_code, (await web.post("/api/payments/webhook/stripe", content=one.replace("active", "Active"), headers={"stripe-signature": FS.sign(one)})).status_code]
    check("webhooks with a wrong, old, missing or tampered signature are refused", codes == [400] * 4 and not await db.stripe_events.find_one({"_id": x["id"]}), codes)
    r = await hook(dict(x, livemode=True)); check("a live-mode webhook is refused, even when signed", r.status_code == 400 and r.json()["error"] == "test_mode_only")
    FS.CFG["down"] = True; r = await hook(x); FS.CFG["down"] = False; r2 = await hook(x); check("if recording fails Stripe is told to send it again, and the second time works", r.status_code == 500 and r2.status_code == 200 and not r2.json().get("duplicate"), (r.text, r2.text))
    check("events that are not ours are accepted and ignored", (await hook(FS.event("customer.updated", {"id": "cus_x", "object": "customer"}))).status_code == 200)
    # --- safety ---
    FS.CFG["down"] = True; z = await user(); r = await buy(z, "viewer_basic"); FS.CFG["down"] = False; check("Stripe unreachable: a clear message, no payment, and it works on the next try", r.status_code == 502 and "No payment was taken" in r.text and (await buy(z, "viewer_basic")).status_code == 200, r.text)
    n = len(FS.CALLS)
    for bad in ("sk_live_" + "x" * 20, "rk_live_" + "x" * 20, "pk_test_x", ""):
        os.environ["STRIPE_SECRET_KEY"] = bad; r = await buy(await user(), "viewer_basic"); results.append(r.status_code == 503) or r.status_code == 503 or print("[FAIL] accepted a non-test key")
    check("live keys, public keys and no key: payments refuse to start and Stripe is never called", len(FS.CALLS) == n and (await req("GET", "/plans")).json()["payments"]["ready"] is False)
    os.environ["STRIPE_SECRET_KEY"] = "sk_test_wrong"; r = await buy(await user(), "viewer_basic"); check("a wrong key gives a general message", r.status_code == 503 and "sk_" not in r.text, r.text); os.environ["STRIPE_SECRET_KEY"] = KEY
    os.environ["STRIPE_API_BASE"] = "https://evil.example"; r = await buy(await user(), "viewer_basic"); check("payments cannot be pointed at another server", r.status_code == 503); os.environ["STRIPE_API_BASE"] = f"http://127.0.0.1:{srv.server_port}"
    r = await req("POST", "/checkout/subscription", await user(), json={"plan_id": "viewer_basic", "origin_url": "https://evil.example"}); check("people are only sent back to this site", r.status_code == 400, r.text)
    r = await req("GET", "/transactions", v, params={"user_email": a["email"]}); check("asking for someone else's payments by email gives only your own", all(z["type"] == "donation" for z in r.json()["transactions"]))
    dump = "".join([json.dumps(z, default=str) for col in ("payment_transactions", "subscriptions", "creator_ledger", "stripe_events", "checkout_attempts", "users") for z in await db[col].find({}).to_list(1000)])
    seen = dump + log.getvalue(); leak = [w_ for w_ in (KEY, SECRET, "card_number", "cvc") if w_ in seen] + re.findall(r"4242[ -]?4242|(?<![0-9a-f])4242(?![0-9a-f])", seen); stray = len(re.findall("4242", seen))
    check("no key, webhook secret or card data in the database or the logs", not leak, (leak, "4242 inside random ids: %d" % stray)); print("(4242 inside random ids: %d)" % stray)
    ran = await I.run_checks(db); check("the owner's billing check finds no wrong prices", not [q for q in ran["alerts"] if "price" in q["type"].lower()], ran["alerts"])
    if kind == "MongoDB": await db.client.drop_database(db.name)
asyncio.run(main())
print(f"\n{sum(results)}/{len(results)} passed"); sys.exit(0 if all(results) else 1)
