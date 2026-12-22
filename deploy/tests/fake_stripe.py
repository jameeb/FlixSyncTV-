"""A stand-in for Stripe, for automated tests only. NOT Stripe: no card, no money, no network. It answers the calls that
services/stripe_billing.py makes, in the shapes of API version 2025-10-29.clover, keeps state, honours idempotency keys, shows a plain
"stand-in" payment page, and sends signed webhooks. Run: python fake_stripe.py [port]   env: FAKE_WEBHOOK_URL, FAKE_WEBHOOK_SECRET, FAKE_PUBLIC
Test controls: POST /_test/{pay,decline,renew,refund,dispute,unpaid,send}, GET /_test/{events,calls}"""
import hashlib, hmac, html, itertools, json, os, re, sys, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOCK = threading.RLock()
DB = {k: {} for k in ("customer", "price", "product", "session", "sub", "invoice", "charge", "pi", "conf")}
IDEM, EVENTS, CALLS = {}, [], []
N = itertools.count(1)
CFG = {"webhook": os.environ.get("FAKE_WEBHOOK_URL", ""), "secret": os.environ.get("FAKE_WEBHOOK_SECRET", "whsec_test"), "public": os.environ.get("FAKE_PUBLIC", ""), "deliver": True, "down": False}
MONTH = 30 * 86400


class Err(Exception):
    def __init__(self, status, code, msg, type_="invalid_request_error", param=None):
        self.status, self.body = status, {"error": {"type": type_, "code": code, "message": msg, "param": param}}


def nid(p): return f"{p}_test_{next(N):06d}"
def now(): return int(time.time())
def get(kind, i):
    if i not in DB[kind]: raise Err(404, "resource_missing", f"No such {kind}: '{i}'")
    return DB[kind][i]


def parse(q):
    out = {}
    for k, v in urllib.parse.parse_qsl(q, keep_blank_values=True):
        parts = re.findall(r"[^\[\]]+", k); d = out
        for a, b in zip(parts, parts[1:]): d = d.setdefault(a, {})
        if k.endswith("[]"): d.setdefault(parts[-1], []).append(v)
        else: d[parts[-1]] = v
    def fix(x):
        if isinstance(x, dict):
            x = {k: fix(v) for k, v in x.items()}
            return [x[k] for k in sorted(x, key=int)] if x and all(k.isdigit() for k in x) else x
        return x
    return fix(out)


def sign(payload, secret=None, t=None):
    t = t or now()
    return f"t={t},v1=" + hmac.new((secret or CFG["secret"]).encode(), f"{t}.{payload}".encode(), hashlib.sha256).hexdigest()


def deliver(e):
    p = json.dumps(e)
    req = urllib.request.Request(CFG["webhook"], data=p.encode(), headers={"Content-Type": "application/json", "Stripe-Signature": sign(p)})
    try: return urllib.request.urlopen(req, timeout=20).status
    except urllib.error.HTTPError as x: return x.code
    except Exception: return 0


def event(t, obj):
    e = {"id": nid("evt"), "object": "event", "api_version": "2025-10-29.clover", "created": now(), "livemode": False, "type": t, "data": {"object": json.loads(json.dumps(obj))}, "request": {"id": None, "idempotency_key": None}, "pending_webhooks": 1}
    EVENTS.append(e)
    if CFG["webhook"] and CFG["deliver"]: threading.Thread(target=deliver, args=(e,), daemon=True).start()
    return e


def price(i): return get("price", i)
def invoice(sub, amount, reason, paid, start, prorate=False):
    i, pr = nid("in"), price(sub["items"]["data"][0]["price"]["id"])
    v = {"id": i, "object": "invoice", "livemode": False, "customer": sub["customer"], "currency": "usd", "amount_paid": amount if paid else 0, "amount_due": amount, "status": "paid" if paid else "open", "billing_reason": reason, "created": start,
         "parent": {"type": "subscription_details", "subscription_details": {"subscription": sub["id"], "metadata": sub["metadata"]}},
         "lines": {"object": "list", "data": [{"id": nid("il"), "object": "line_item", "amount": amount, "period": {"start": start, "end": start + MONTH}, "pricing": {"type": "price_details", "price_details": {"price": pr["id"], "product": pr["product"]}}}], "has_more": False}}
    DB["invoice"][i] = v; sub["latest_invoice"] = i
    if paid:
        pi, ch = nid("pi"), nid("ch")
        DB["charge"][ch] = {"id": ch, "object": "charge", "livemode": False, "amount": amount, "amount_refunded": 0, "payment_intent": pi, "metadata": {}, "currency": "usd"}
        DB["pi"][pi] = {"id": pi, "object": "payment_intent", "invoice": i, "charge": ch, "metadata": {}}
    return v


def complete(s):
    if s["status"] != "open": raise Err(400, "checkout_not_open", "This session is not open.")
    s.update(status="complete", payment_status="paid", url=None)
    if s["mode"] == "subscription":
        pr = price(s["_line"]); i = nid("sub"); t = now()
        sub = {"id": i, "object": "subscription", "livemode": False, "status": "active", "customer": s["customer"], "metadata": s["_submeta"], "created": t, "cancel_at_period_end": False,
               "items": {"object": "list", "data": [{"id": nid("si"), "object": "subscription_item", "current_period_start": t, "current_period_end": t + MONTH, "price": pr}]}}
        DB["sub"][i] = sub; v = invoice(sub, pr["unit_amount"], "subscription_create", True, t)
        s.update(subscription=i, invoice=v["id"])
        event("customer.subscription.created", sub); event("invoice.paid", v)
    else:
        pi, ch = nid("pi"), nid("ch"); m = s["_pimeta"]
        DB["charge"][ch] = {"id": ch, "object": "charge", "livemode": False, "amount": s["amount_total"], "amount_refunded": 0, "payment_intent": pi, "metadata": m, "currency": "usd"}
        DB["pi"][pi] = {"id": pi, "object": "payment_intent", "charge": ch, "metadata": m}; s["payment_intent"] = pi
    event("checkout.session.completed", pub(s))


def pub(s): return {k: v for k, v in s.items() if k[0] != "_"}


def api(method, path, p):
    if CFG["down"]: raise Err(503, None, "Stand-in outage", "api_error")
    P = path.strip("/").split("/"); r = P[0]
    if r == "customers":
        if method == "POST":
            i = nid("cus"); DB["customer"][i] = {"id": i, "object": "customer", "livemode": False, "email": p.get("email"), "metadata": p.get("metadata", {})}; return DB["customer"][i]
        return get("customer", P[1])
    if r == "prices":
        if method == "POST":
            if any(x["lookup_key"] == p.get("lookup_key") for x in DB["price"].values()): raise Err(400, "resource_already_exists", "lookup key in use")
            i = nid("price"); DB["price"][i] = {"id": i, "object": "price", "livemode": False, "active": True, "currency": p["currency"], "unit_amount": int(p["unit_amount"]), "recurring": {"interval": p["recurring"]["interval"], "interval_count": 1}, "lookup_key": p.get("lookup_key"), "metadata": p.get("metadata", {}), "product": nid("prod"), "_name": p["product_data"]["name"]}
            return pub(DB["price"][i])
        if len(P) > 1: return pub(get("price", P[1]))
        return {"object": "list", "data": [pub(x) for x in DB["price"].values() if x["lookup_key"] in p.get("lookup_keys", [])], "has_more": False}
    if r == "checkout":
        if method == "POST" and len(P) == 2:
            if not now() + 1790 <= int(p["expires_at"]) <= now() + 86400: raise Err(400, None, "expires_at out of range", param="expires_at")
            for u in ("success_url", "cancel_url"):
                if not p[u].startswith("http"): raise Err(400, "url_invalid", "Not a valid URL", param=u)
            i = "cs_test_" + hashlib.sha256(nid("x").encode()).hexdigest()[:40]; li = p["line_items"][0]
            s = {"id": i, "object": "checkout.session", "livemode": False, "mode": p["mode"], "status": "open", "payment_status": "unpaid", "customer": p["customer"], "client_reference_id": p.get("client_reference_id"), "metadata": p.get("metadata", {}), "currency": "usd", "success_url": p["success_url"], "cancel_url": p["cancel_url"], "expires_at": int(p["expires_at"]),
                 "payment_intent": None, "subscription": None, "invoice": None, "url": f"{CFG['public'] or 'http://127.0.0.1:%d' % PORT}/pay/{i}"}
            get("customer", p["customer"])
            if p["mode"] == "subscription": s.update(_line=li["price"], _submeta=p["subscription_data"]["metadata"], amount_total=price(li["price"])["unit_amount"], _name=price(li["price"])["_name"])
            else: s.update(amount_total=int(li["price_data"]["unit_amount"]), _pimeta=p["payment_intent_data"]["metadata"], _name=li["price_data"]["product_data"]["name"])
            DB["session"][i] = s; return pub(s)
        s = get("session", P[2])
        if len(P) == 4:
            if s["status"] != "open": raise Err(400, None, "Only open sessions can be expired")
            s.update(status="expired", url=None); event("checkout.session.expired", pub(s))
        return pub(s)
    if r == "subscriptions":
        s = get("sub", P[1])
        if method == "DELETE":
            s["status"] = "canceled"; event("customer.subscription.deleted", s)
        elif method == "POST":
            if s["status"] == "canceled": raise Err(404, "resource_missing", "No such subscription")
            if "cancel_at_period_end" in p: s["cancel_at_period_end"] = p["cancel_at_period_end"] in ("true", True)
            for it in p.get("items", []): s["items"]["data"][0]["price"] = pub(price(it["price"]))
            event("customer.subscription.updated", s)
        out = json.loads(json.dumps(s)); out["items"]["data"][0]["price"] = pub(s["items"]["data"][0]["price"])
        if "latest_invoice" in p.get("expand", []): out["latest_invoice"] = get("invoice", s["latest_invoice"])
        return out
    if r == "charges": return get("charge", P[1])
    if r == "invoice_payments":
        pi = DB["pi"].get(p["payment"]["payment_intent"], {}); return {"object": "list", "has_more": False, "data": [{"id": "inpay", "object": "invoice_payment", "invoice": pi["invoice"]}] if pi.get("invoice") else []}
    if r == "billing_portal":
        if P[1] == "configurations":
            if method == "GET": return {"object": "list", "data": list(DB["conf"].values()), "has_more": False}
            i = nid("bpc"); DB["conf"][i] = {"id": i, "object": "billing_portal.configuration", "active": True, "livemode": False, "metadata": p["metadata"], "features": p["features"]}; return DB["conf"][i]
        get("conf", p["configuration"]); return {"id": nid("bps"), "object": "billing_portal.session", "livemode": False, "url": f"{CFG['public'] or 'http://127.0.0.1:%d' % PORT}/portal?back=" + urllib.parse.quote(p["return_url"])}
    raise Err(404, None, "Unrecognized request URL")


def renew(sub, ok):
    it = sub["items"]["data"][0]; t = it["current_period_end"]
    if sub["cancel_at_period_end"]:
        sub["status"] = "canceled"; return event("customer.subscription.deleted", sub)
    it.update(current_period_start=t, current_period_end=t + MONTH)
    v = invoice(sub, it["price"]["unit_amount"], "subscription_cycle", ok, t)
    sub["status"] = "active" if ok else "past_due"
    event("customer.subscription.updated", sub); event("invoice.paid" if ok else "invoice.payment_failed", v)


def control(a, p):
    if a == "pay": complete(get("session", p["session"]))
    elif a == "decline":
        s = get("session", p["session"]); m = s.get("_pimeta") or s.get("_submeta")
        event("payment_intent.payment_failed", {"id": nid("pi"), "object": "payment_intent", "livemode": False, "metadata": m, "last_payment_error": {"code": "card_declined", "decline_code": "insufficient_funds", "message": "declined"}})
    elif a == "renew": renew(get("sub", p["sub"]), p.get("ok", "true") == "true")
    elif a == "settle":
        s = get("sub", p["sub"]); v = get("invoice", s["latest_invoice"]); v.update(status="paid", amount_paid=v["amount_due"]); s["status"] = "active"; event("invoice.paid", v)
    elif a == "unpaid": s = get("sub", p["sub"]); s["status"] = "unpaid"; event("customer.subscription.updated", s)
    elif a == "refund":
        ch = get("charge", p.get("charge") or get("pi", p["pi"])["charge"]); ch["amount_refunded"] = min(ch["amount"], ch["amount_refunded"] + int(p["amount"])); event("charge.refunded", ch)
    elif a == "dispute": ch = get("charge", get("pi", p["pi"])["charge"]); event(p["type"], {"id": "dp_test_" + ch["id"], "object": "dispute", "livemode": False, "charge": ch["id"], "amount": ch["amount"], "status": p["status"]})
    elif a == "config": CFG.update({k: (v == "true" if k in ("deliver", "down") else v) for k, v in p.items()})
    elif a == "send": return {"status": deliver(next(e for e in EVENTS if e["id"] == p["event"]))}
    return {"ok": True}


PAGE = """<!doctype html><meta name=viewport content="width=device-width"><title>Test stand-in</title><body style="font:16px sans-serif;max-width:420px;margin:60px auto">
<p style="background:#fd0;padding:8px"><b>TEST STAND-IN PAYMENT PAGE</b><br>This is not Stripe. No card, no money.</p>%s</body>"""


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def out(self, status, body, kind="application/json", loc=None):
        b = body.encode() if isinstance(body, str) else json.dumps(body).encode(); self.send_response(status)
        if loc: self.send_header("Location", loc)
        self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(b))); self.send_header("Request-Id", "req_test"); self.end_headers(); self.wfile.write(b)
    def go(self, m):
        u = urllib.parse.urlsplit(self.path); n = int(self.headers.get("Content-Length") or 0); body = self.rfile.read(n).decode() if n else ""; p = parse(body if m == "POST" else u.query)
        try:
            with LOCK:
                if u.path.startswith("/v1/"):
                    key = (self.headers.get("Authorization") or "").replace("Bearer ", ""); idem = self.headers.get("Idempotency-Key")
                    if not key.startswith(("sk_test_", "rk_test_")) or key == "sk_test_wrong": raise Err(401, None, "Invalid API Key provided", "invalid_request_error")
                    ours = idem if idem and re.match(r"(checkout|tip|price|customer|portal):", idem) else None
                    CALLS.append([m, u.path, ours])
                    if ours and ours in IDEM:
                        if IDEM[ours][0] != body: raise Err(400, "idempotency_key_in_use", "Keys for idempotent requests can only be used with the same parameters", "idempotency_error")
                        return self.out(200, IDEM[ours][1])
                    r = api(m, u.path[4:], p)
                    r = json.loads(json.dumps(r))
                    if ours: IDEM[ours] = (body, r)
                    return self.out(200, r)
                if u.path == "/_test/events": return self.out(200, EVENTS)
                if u.path == "/_test/calls": return self.out(200, CALLS)
                if u.path.startswith("/_test/"): 
                    a = u.path[7:]
                    if a != "send": return self.out(200, control(a, p))
                if u.path == "/portal": return self.out(200, PAGE % f'<a id=back href="{html.escape(p["back"])}">Back to the site</a>', "text/html")
                if u.path.startswith("/pay/"):
                    s = get("session", u.path.split("/")[2]); a = u.path.split("/")[3] if u.path.count("/") > 2 else ""
                    if a == "pay": complete(s); return self.out(303, "", loc=s["success_url"].replace("{CHECKOUT_SESSION_ID}", s["id"]))
                    if a == "decline": control("decline", {"session": s["id"]})
                    if s["status"] != "open": return self.out(200, PAGE % "<p id=closed>This checkout is closed.</p>", "text/html")
                    b = f'<h2>{html.escape(s["_name"])}</h2><h1 id=amount>${s["amount_total"] / 100:.2f}</h1>' + ("<p id=declined style=color:red>The test card was declined.</p>" if a == "decline" else "")
                    b += f'<form method=post action="/pay/{s["id"]}/pay"><button id=pay>Pay with a good test card</button></form><form method=post action="/pay/{s["id"]}/decline"><button id=decline>Use a declined test card</button></form><p><a id=back href="{html.escape(s["cancel_url"])}">Go back</a></p>'
                    return self.out(200, PAGE % b, "text/html")
            if u.path == "/_test/send": return self.out(200, control("send", p))
            self.out(404, {"error": {"message": "not found"}})
        except Err as e: self.out(e.status, e.body)
        except Exception as e: self.out(500, {"error": {"type": "api_error", "message": f"stand-in bug: {type(e).__name__}: {e}"}}); raise
    def do_GET(self): self.go("GET")
    def do_POST(self): self.go("POST")
    def do_DELETE(self): self.go("DELETE")


PORT = int(sys.argv[1]) if len(sys.argv) > 1 and __name__ == "__main__" else 12111
def serve(port=0):
    global PORT
    s = ThreadingHTTPServer(("0.0.0.0" if __name__ == "__main__" else "127.0.0.1", port), H); PORT = s.server_port; threading.Thread(target=s.serve_forever, daemon=True).start(); return s
if __name__ == "__main__": serve(PORT); print("stand-in on", PORT, flush=True); threading.Event().wait()
