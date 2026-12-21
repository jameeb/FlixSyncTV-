"""Multiroom screen limits: /api/streams (added Dec 21 2026). See services/stream_sessions_service.py."""
import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel

from auth import User, get_current_user
from services.stream_sessions_service import StreamSessionService, TooManyScreens

router = APIRouter(prefix="/api/streams", tags=["Multiroom streams"])
_svc: Optional[StreamSessionService] = None


def get_service() -> StreamSessionService:
    global _svc
    if _svc is None:
        client = AsyncIOMotorClient(os.environ["MONGO_URL"])
        _svc = StreamSessionService(client[os.environ["DB_NAME"]])
    return _svc


class StartRequest(BaseModel):
    device_id: str
    content_id: Optional[str] = None
    device_name: Optional[str] = None


def _public(s):
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in s.items() if k != "user_id"}


@router.post("/start")
async def start(req: StartRequest, user: User = Depends(get_current_user)):
    try:
        s = await get_service().start(user.id, req.device_id, req.content_id, req.device_name)
    except TooManyScreens as e:
        raise HTTPException(status_code=429, detail={
            "error": "too_many_screens", "limit": e.limit,
            "playing_on": [x.get("device_name") for x in e.active],
            "message": f"Your plan allows {e.limit} screen(s) at once. Stop one to watch here."})
    except PermissionError:
        raise HTTPException(status_code=403, detail="Account suspended")
    return _public(s)


@router.post("/{session_id}/heartbeat")
async def heartbeat(session_id: str, user: User = Depends(get_current_user)):
    if not await get_service().heartbeat(user.id, session_id):
        raise HTTPException(status_code=404, detail="session not active")
    return {"ok": True}


@router.post("/{session_id}/stop")
async def stop(session_id: str, user: User = Depends(get_current_user)):
    return {"stopped": await get_service().stop(user.id, session_id)}


@router.get("/active")
async def active(user: User = Depends(get_current_user)):
    st = await get_service().status(user.id)
    return {**st, "screens": [_public(s) for s in st["screens"]]}
