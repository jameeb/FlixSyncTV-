"""The payment pages in a real browser: real site (web, API, MongoDB), stand-in Stripe (fake_stripe.py). No card, no money.
Usage: billing_browser.py SITE STANDIN MONGO_URL OUT_DIR"""
import json, os, sys, time, uuid
import httpx
from playwright.sync_api import sync_playwright
from pymongo import MongoClient
SITE, FAKE, MONGO, OUT = sys.argv[1:5]; os.makedirs(OUT, exist_ok=True); results = []
db = MongoClient(MONGO)["flixsync"]
def check(name, ok, detail=""):
    results.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {str(detail)[:400]}"), flush=True)
def account(role):
    e = f"{role}-{uuid.uuid4().hex[:8]}@example.com"; r = httpx.post(SITE + "/api/auth/register", json={"email": e, "password": "Test-" + uuid.uuid4().hex, "role": role}).json(); return dict(r["user"], token=r["access_token"])
def events(): return httpx.get(FAKE + "/_test/events").json()
def renew(user, ok="true", product="viewer"): httpx.post(FAKE + "/_test/renew", data={"sub": db.subscriptions.find_one({"_id": f"{user['id']}:{product}"})["stripe_subscription_id"], "ok": ok}); time.sleep(1.5)
with sync_playwright() as pw:
    br = pw.chromium.launch(); errors = []
    def page(user=None, phone=False):
        c = br.new_context(viewport={"width": 390, "height": 844} if phone else {"width": 1280, "height": 900}, base_url=SITE)
        if user: c.add_init_script(f"if (location.origin === {json.dumps(SITE)}) localStorage.setItem('token', {json.dumps(user['token'])})")
        p = c.new_page(); p.on("pageerror", lambda e: errors.append(str(e))); p.on("dialog", lambda d: d.accept()); return p
    dim = {}
    def shot(p, n):
        p.wait_for_timeout(400); p.screenshot(path=f"{OUT}/{n}.png", full_page=True)
        # every enabled button's words must stand out from the dark pages
        bad = p.evaluate('''() => [...document.querySelectorAll('#root button')].filter(b => !b.disabled && b.offsetParent && b.innerText.trim()).filter(b => { const x = c => (c.match(/[\\d.]+/g) || []).map(Number), lum = c => { const v = x(c); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; }; const s = getComputedStyle(b), bg = x(s.backgroundColor), back = bg.length > 3 && bg[3] < 0.5 ? 25 : lum(s.backgroundColor); return Math.abs(lum(s.color) - back) < 70; }).map(b => b.innerText.trim())''')
        if bad: dim[n] = bad
    text = lambda p, t: p.get_by_test_id(t).inner_text()
    def until(f, s=15):
        t = time.time()
        while time.time() - t < s:
            if f(): return True
            time.sleep(.3)
        return False
    # signed out
    p = page(); p.goto("/subscribe"); p.get_by_test_id("plan-viewer_basic").wait_for(); got = {k: text(p, f"price-viewer_{k}") for k in ("basic", "plus", "premium")}
    check("plans page shows $5.99, $9.99 and $14.99", got == {"basic": "$5.99", "plus": "$9.99", "premium": "$14.99"}, got); check("a notice says payments are in test mode", "test mode" in text(p, "test-mode-note")); shot(p, "1_plans")
    p.get_by_role("tab", name="Creator Plans").click(); got = {k: text(p, f"price-creator_{k}") for k in ("basic", "pro", "premium", "ultimate")}; check("creator plans show Free, $14.99, $39.99 and $99.99, Ultimate marked invite only", got == {"basic": "Free", "pro": "$14.99", "premium": "$39.99", "ultimate": "$99.99"} and "INVITE ONLY" in text(p, "plan-creator_ultimate"), got); shot(p, "2_creator_plans")
    p.get_by_role("tab", name="Viewer Plans").click(); p.get_by_test_id("choose-viewer_basic").click(); p.wait_for_url("**/login"); check("choosing a plan signed out goes to sign in", True)
    # subscribe
    v = account("viewer"); p = page(v); p.goto("/account"); p.get_by_test_id("upgrade-plus-btn").click(); p.wait_for_url(FAKE + "/pay/**"); check("Account page: the button opens the payment page for $9.99", p.locator("#amount").inner_text() == "$9.99")
    p.locator("#back").click(); p.get_by_text("Checkout cancelled").wait_for(); check("going back says you were not charged", "not charged" in text(p, "payment-text")); shot(p, "3_cancelled")
    p.get_by_test_id("payment-retry").click(); p.get_by_test_id("choose-viewer_plus").click(); p.wait_for_url(FAKE + "/pay/**"); p.locator("#decline").click(); check("a declined card says so and stays on the payment page", p.locator("#declined").is_visible())
    p.locator("#pay").click(); p.get_by_text("You are subscribed!").wait_for(timeout=30000); check("paying shows You are subscribed, with the amount", "$9.99" in text(p, "payment-text"), text(p, "payment-text")); shot(p, "4_success")
    p.get_by_test_id("payment-account").click(); p.get_by_test_id("controls-viewer").wait_for(); check("Account page shows Plus, active and the renewal date", text(p, "subscription-tier").lower() == "plus" and text(p, "billing-status").lower() == "active" and "Renews on" in text(p, "controls-viewer")); check("and lists the payment and the cancelled try", p.get_by_test_id("payment-row").count() == 2, p.get_by_test_id("payment-row").count()); shot(p, "5_account")
    p.get_by_test_id("portal-viewer").click(); p.wait_for_url(FAKE + "/portal**"); p.locator("#back").click(); p.wait_for_url("**/account"); check("Card and receipts opens the billing page and comes back", True)
    p.get_by_test_id("upgrade-premium-btn").click(); until(lambda: "Your new plan" in text(p, "controls-viewer")); check("switching plan is announced for the next billing date, Plus stays for now", "new plan starts" in text(p, "controls-viewer") and text(p, "subscription-tier").lower() == "plus", text(p, "controls-viewer"))
    renew(v); p.reload(); p.get_by_test_id("controls-viewer").wait_for(); check("after the renewal webhook the account is Premium", text(p, "subscription-tier").lower() == "premium")
    renew(v, "false"); p.reload(); p.get_by_test_id("controls-viewer").wait_for(); check("a failed renewal shows the grace period and asks for a new card", "grace" in text(p, "billing-status").lower() and "payment failed" in text(p, "controls-viewer"), text(p, "billing-status")); shot(p, "6_failed_renewal")
    httpx.post(FAKE + "/_test/settle", data={"sub": db.subscriptions.find_one({"_id": v["id"] + ":viewer"})["stripe_subscription_id"]}); time.sleep(1.5); p.reload(); p.get_by_test_id("cancel-viewer").click(); p.get_by_test_id("resume-viewer").wait_for(); check("cancelling keeps access until a stated date", "keep access until" in text(p, "controls-viewer") and text(p, "subscription-tier").lower() == "premium"); shot(p, "7_cancelled_plan")
    p.get_by_test_id("resume-viewer").click(); p.get_by_test_id("cancel-viewer").wait_for(); check("and can be taken back", "Renews on" in text(p, "controls-viewer")); p.get_by_test_id("cancel-viewer").click(); p.get_by_test_id("resume-viewer").wait_for(); renew(v); p.reload(); until(lambda: text(p, "subscription-tier").lower() == "free"); check("when the month ends the account is Free", text(p, "subscription-tier").lower() == "free" and p.get_by_test_id("controls-viewer").count() == 0)
    # tips
    c = account("creator"); h = {"Authorization": "Bearer " + c["token"]}; pr = httpx.post(SITE + "/api/creator/projects", headers=h, json={"title": "Harbor Lights " + c["id"][:4], "description": "x"}).json(); httpx.post(SITE + f"/api/creator/projects/{pr['id']}/publish", headers=h)
    p = page(v, phone=True); p.goto("/account"); p.get_by_test_id("tip-link").click(); p.get_by_test_id("creator-search").fill(pr["title"]); p.get_by_test_id("creator-" + c["id"]).wait_for(); p.get_by_test_id("creator-" + c["id"]).click(); p.get_by_test_id("tip-amount").fill("0.20"); check("a tip that is too small cannot be sent", p.get_by_test_id("send-tip").is_disabled())
    p.get_by_test_id("preset-10").click(); p.get_by_test_id("tip-message").fill("Loved it"); shot(p, "8_tip_phone"); check("no sideways scrolling on a phone", p.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")); p.get_by_test_id("send-tip").dblclick(); p.wait_for_url(FAKE + "/pay/**"); check("the payment page shows $10.00 for that creator", p.locator("#amount").inner_text() == "$10.00" and "Harbor Lights" in p.locator("h2").inner_text())
    p.locator("#pay").click(); p.get_by_text("Thank you for your tip!").wait_for(timeout=30000); check("the double click made one tip", db.payment_transactions.count_documents({"user_id": v["id"], "type": "donation"}) == 1); shot(p, "9_tip_thanks")
    p = page(c); p.goto("/account"); p.get_by_test_id("tips-received-link").click(); p.get_by_test_id("tip-row").wait_for(); check("the creator sees the $10.00 tip, $7.00 share and message", text(p, "tips-balance") == "$7.00" and text(p, "tips-total") == "$10.00" and "Loved it" in text(p, "tip-row"), text(p, "tip-row")); shot(p, "10_creator_tips")
    # creator plan
    p.goto("/subscribe?plans=creator"); p.get_by_test_id("choose-creator_ultimate").click(); p.get_by_text("invitation only").wait_for(); check("Ultimate says it is by invitation only", True); p.get_by_test_id("choose-creator_pro").click(); p.wait_for_url(FAKE + "/pay/**"); p.locator("#pay").click(); p.get_by_text("You are subscribed!").wait_for(timeout=30000); p.goto("/account"); until(lambda: "pro" in text(p, "creator-tier").lower()); check("creator plan bought and shown on the account", "pro" in text(p, "creator-tier").lower()); shot(p, "11_creator_account")
    for path in ("/subscribe", "/account", "/tip", "/payment/success", "/payment/cancel?reference=nope", "/account/tips"):
        p.goto(path); p.wait_for_timeout(700); check(f"{path} opens without an error", len(p.locator("#root").inner_text().strip()) > 40)
    check("every button can be read", not dim, dim)
    check("no page threw an error", not errors, errors[:3])
    codes = {db.stripe_events.find_one({"_id": e["id"]}, {"state": 1}) and db.stripe_events.find_one({"_id": e["id"]})["state"] for e in events()}; check("every webhook sent was verified and recorded", codes == {"done"}, codes)
    br.close()
print(f"\n{sum(results)}/{len(results)} passed"); sys.exit(0 if all(results) else 1)
