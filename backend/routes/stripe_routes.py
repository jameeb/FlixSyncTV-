"""Payments: /api/payments. Subscriptions for FlixSyncTV and CreatorOneAiStudio, and tips to creators.
The work is in services/stripe_billing.py (Stripe's official library, test mode only)."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field

from auth import User, get_current_user
from db import db
from services import stripe_billing as B
from services.plan_catalog import PAID_PLANS as SUBSCRIPTION_PLANS, listed  # noqa: F401 - other modules read the plans from here

router = APIRouter(prefix="/api/payments", tags=["Payments"])


async def run(work):
    try:
        return await work
    except B.BillingError as e:
        raise HTTPException(status_code=e.status, detail=e.message, headers={"X-Billing-Code": e.code or ""})


async def site(request: Request, origin: Optional[str] = None) -> str:
    return B.site_url(origin or request.headers.get("origin"), request.headers.get("host"))


class CheckoutRequest(BaseModel):
    plan_id: str
    origin_url: Optional[str] = None


class DonationRequest(BaseModel):
    creator_id: str
    amount: float = Field(allow_inf_nan=False)
    request_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")     # made once by the page for each tip
    message: Optional[str] = Field(default=None, max_length=500)
    origin_url: Optional[str] = None


class ProductRequest(BaseModel):
    product: str = "viewer"


class PlanRequest(BaseModel):
    plan_id: str


class Reference(BaseModel):
    reference: str


class Invite(BaseModel):
    email: EmailStr


@router.get("/plans")
async def get_subscription_plans():
    """The plans on sale, at the prices in the plan models."""
    return {"plans": listed(), "payments": B.mode()}


@router.post("/checkout/subscription")
async def create_subscription_checkout(body: CheckoutRequest, request: Request, user: User = Depends(get_current_user)):
    async def go():
        return await B.start_subscription(db, user, body.plan_id, await site(request, body.origin_url))
    return await run(go())


@router.post("/checkout/donation")
async def create_donation_checkout(body: DonationRequest, request: Request, user: User = Depends(get_current_user)):
    cents = round(body.amount * 100)
    if abs(body.amount * 100 - cents) > 1e-6:
        raise HTTPException(status_code=400, detail="Use dollars and cents, for example 5.50.")

    async def go():
        return await B.start_tip(db, user, body.creator_id, cents, body.message, body.request_id, await site(request, body.origin_url))
    return await run(go())


@router.post("/cancelled")
async def checkout_cancelled(body: Reference, user: User = Depends(get_current_user)):
    return await run(B.cancelled(db, user, body.reference))


@router.get("/status/{session_id}")
async def get_payment_status(session_id: str, user: User = Depends(get_current_user)):
    return await run(B.status(db, user, session_id))


@router.get("/subscription")
async def my_subscription(user: User = Depends(get_current_user)):
    return await run(B.account(db, user))


@router.post("/subscription/cancel")
async def cancel(body: ProductRequest, user: User = Depends(get_current_user)):
    return await run(B.cancel_subscription(db, user, body.product))


@router.post("/subscription/resume")
async def resume(body: ProductRequest, user: User = Depends(get_current_user)):
    return await run(B.resume_subscription(db, user, body.product))


@router.post("/subscription/change")
async def change(body: PlanRequest, user: User = Depends(get_current_user)):
    return await run(B.change_plan(db, user, body.plan_id))


@router.post("/portal")
async def portal(request: Request, user: User = Depends(get_current_user)):
    async def go():
        return await B.portal(db, user, await site(request))
    return await run(go())


@router.get("/transactions")
async def get_user_transactions(user: User = Depends(get_current_user)):
    """The signed-in person's own payments. (This used to show anyone's, by email address.)"""
    rows = await db.payment_transactions.find({"$or": [{"user_id": user.id}, {"user_email": user.email}]}, {"_id": 0}).sort("created_at", -1).to_list(100)
    return {"transactions": [B.public_transaction(t) for t in rows]}


@router.get("/creators")
async def tip_creators(q: str = "", user: User = Depends(get_current_user)):
    return {"creators": [c for c in await B.creators(db, q[:80]) if c["id"] != user.id], "presets": [c / 100 for c in B.TIP_PRESETS], "minimum": B.TIP_MIN / 100, "maximum": B.TIP_MAX / 100}


@router.get("/creator/balance/{creator_id}")
async def get_creator_balance(creator_id: str, user: User = Depends(get_current_user)):
    """A creator's tips, line by line. Only for that creator and the platform owner."""
    if user.id != creator_id and user.role != "admin":
        raise HTTPException(status_code=403, detail="Only the creator can see this.")
    s = await B.creator_statement(db, creator_id)
    return dict(s, recent_donations=[t for t in s["transactions"] if t["kind"] == "tip"][:10])


def _admin(user: User):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")


@router.get("/invites/ultimate")
async def list_invites(user: User = Depends(get_current_user)):
    _admin(user)
    return {"emails": [d["email"] async for d in db.plan_invites.find({"plan_id": "creator_ultimate"})]}


@router.post("/invites/ultimate")
async def invite(body: Invite, user: User = Depends(get_current_user)):
    _admin(user)
    e = body.email.lower()
    await db.plan_invites.update_one({"_id": f"{e}:creator_ultimate"}, {"$set": {"email": e, "plan_id": "creator_ultimate", "by": user.id, "at": B.now().isoformat()}}, upsert=True)
    return {"invited": e}


@router.delete("/invites/ultimate/{email}")
async def withdraw_invite(email: str, user: User = Depends(get_current_user)):
    _admin(user)
    return {"removed": (await db.plan_invites.delete_one({"_id": f"{email.lower()}:creator_ultimate"})).deleted_count}


@router.post("/webhook/stripe")
async def stripe_webhook(request: Request):
    """Stripe tells us what happened. Anything not signed by Stripe is refused; a failure answers 5xx so Stripe sends it again."""
    try:
        return await B.receive_webhook(db, await request.body(), request.headers.get("stripe-signature"))
    except B.BillingError as e:
        return JSONResponse({"error": e.code}, status_code=e.status)
