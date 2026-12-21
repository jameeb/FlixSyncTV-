"""Billing integrity report for the platform owner: /api/billing-integrity (added Dec 21 2026)."""
import os

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorClient

from auth import User, get_current_user
from services.billing_integrity_service import run_checks

router = APIRouter(prefix="/api/billing-integrity", tags=["Billing integrity"])
_db = None


def _get_db():
    global _db
    if _db is None:
        _db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    return _db


@router.get("/alerts")
async def alerts(user: User = Depends(get_current_user)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return await run_checks(_get_db())
