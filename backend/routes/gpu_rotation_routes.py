"""API routes for the GPU Rotation Orchestrator."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, Depends
from ecosystem.common import current_admin_id
from pydantic import BaseModel

from services import gpu_rotation

router = APIRouter(prefix="/api/gpu/rotation", tags=["gpu-rotation"])


class StartSessionBody(BaseModel):
    platform: Optional[str] = None
    notes: str = ""


class ExhaustBody(BaseModel):
    platform: str


def _db(request: Request):
    return request.app.state.db


@router.get("/state")
async def rotation_state(request: Request):
    """Full current-state snapshot: active platform, remaining time, next-in-line, quota flags."""
    state = await gpu_rotation.get_state(_db(request))
    next_p = await gpu_rotation._next_platform_id(state)
    minutes_remaining = None
    should_transition = False
    if state.get("current_session_expires_at"):
        expires = datetime.fromisoformat(state["current_session_expires_at"])
        now = datetime.now(timezone.utc)
        secs = (expires - now).total_seconds()
        minutes_remaining = max(int(secs / 60), 0)
        should_transition = minutes_remaining <= gpu_rotation.TRANSITION_LEAD_MINUTES
    return {
        "state": state,
        "platforms": gpu_rotation.PLATFORMS,
        "rotation_order": gpu_rotation.ROTATION_ORDER,
        "next_platform": next_p,
        "minutes_remaining": minutes_remaining,
        "should_transition": should_transition,
        "transition_lead_minutes": gpu_rotation.TRANSITION_LEAD_MINUTES,
    }


@router.post("/session/start")
async def start_session(body: StartSessionBody, request: Request, _admin: str = Depends(current_admin_id)):
    try:
        return await gpu_rotation.start_session(_db(request), platform=body.platform, notes=body.notes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/session/end")
async def end_session(request: Request, reason: str = "manual", _admin: str = Depends(current_admin_id)):
    return await gpu_rotation.end_session(_db(request), reason=reason, upload_to_vault=True)


@router.post("/transition")
async def transition(request: Request, _admin: str = Depends(current_admin_id)):
    """End current session and jump to next non-exhausted platform."""
    return await gpu_rotation.transition_next(_db(request), reason="manual-transition")


@router.post("/quota/exhaust")
async def quota_exhaust(body: ExhaustBody, request: Request, _admin: str = Depends(current_admin_id)):
    try:
        return await gpu_rotation.mark_quota_exhausted(_db(request), body.platform)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/week/reset")
async def week_reset(request: Request, _admin: str = Depends(current_admin_id)):
    return await gpu_rotation.reset_week(_db(request))


@router.get("/ledger")
async def ledger(request: Request, limit: int = 50):
    return await gpu_rotation.ledger(_db(request), limit=limit)


@router.get("/vast/test")
async def vast_test():
    ok, msg = await gpu_rotation.vast_test_connection()
    return {"connected": ok, "message": msg}


@router.get("/vast/instances")
async def vast_instances():
    try:
        return {"instances": await gpu_rotation.vast_list_instances()}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/kaggle/status")
async def kaggle_status():
    return await gpu_rotation.kaggle_status()


class ModelRegisterBody(BaseModel):
    handle: str
    purpose: str = ""


@router.get("/kaggle/model/info")
async def kaggle_model_info(handle: str):
    try:
        return await gpu_rotation.kaggle_model_info(handle)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/models")
async def list_models(request: Request):
    return {"models": await gpu_rotation.list_registered_models(_db(request))}


@router.post("/models")
async def register_model(body: ModelRegisterBody, request: Request, _admin: str = Depends(current_admin_id)):
    try:
        return await gpu_rotation.register_model(_db(request), body.handle, body.purpose)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.delete("/models/{owner}/{name}")
async def unregister_model(owner: str, name: str, request: Request, framework: Optional[str] = None, version: Optional[str] = None, _admin: str = Depends(current_admin_id)):
    parts = [owner, name]
    if framework and version:
        parts.extend([framework, version])
    handle = "/".join(parts)
    return await gpu_rotation.unregister_model(_db(request), handle)


# ---------------------------------------------------------------------------
# Kaggle Kernel push / run / output
# ---------------------------------------------------------------------------
class KernelPushBody(BaseModel):
    kernel_ref: str = "jameebarren/notebook7cb1e9604b"
    prompt: str = "A cinematic aerial shot of a coastal city at golden hour, ultra-detailed, cinematic lighting"
    model_handle: str = "pengcanlyu/wan2.2_comfyui/pyTorch/1"
    title: Optional[str] = None


@router.post("/kaggle/kernel/push")
async def kernel_push(body: KernelPushBody, request: Request, _admin: str = Depends(current_admin_id)):
    from services import kaggle_kernel, kaggle_poller
    try:
        result = await kaggle_kernel.push_kernel(
            kernel_ref=body.kernel_ref,
            prompt=body.prompt,
            model_handle=body.model_handle,
            title=body.title,
        )
        # Kaggle returns a fresh ref like "/code/user/slug-of-title" — normalize.
        ref = (result.get("ref") or "").lstrip("/").removeprefix("code/")
        kernel_id = result.get("kernelId")
        if ref and kernel_id:
            state = await gpu_rotation.get_state(_db(request))
            await kaggle_poller.register_pushed(
                _db(request), ref, kernel_id, body.prompt,
                session_id=state.get("current_session_id"),
            )
            result["watched_by_poller"] = True
        return result
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/kaggle/kernels")
async def list_pushed_kernels(request: Request):
    from services.kaggle_poller import _pushed_col
    col = await _pushed_col(_db(request))
    docs = await col.find().sort("pushed_at", -1).to_list(length=50)
    for d in docs:
        d.pop("_id", None)
    return {"kernels": docs}


@router.get("/reels")
async def list_reels(request: Request, limit: int = 50):
    from services.kaggle_poller import _reels_col
    col = await _reels_col(_db(request))
    docs = await col.find().sort("created_at", -1).limit(limit).to_list(length=limit)
    for d in docs:
        d.pop("_id", None)
    return {"reels": docs}


@router.get("/uploads/pending")
async def list_pending_uploads(request: Request):
    from services.vault_uploader import list_pending
    return {"uploads": await list_pending(_db(request))}


@router.get("/kaggle/kernel/status")
async def kernel_status(kernel_ref: str = "jameebarren/notebook7cb1e9604b"):
    from services import kaggle_kernel
    try:
        return await kaggle_kernel.kernel_status(kernel_ref)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.get("/kaggle/kernel/output")
async def kernel_output(kernel_ref: str = "jameebarren/notebook7cb1e9604b"):
    from services import kaggle_kernel
    try:
        return await kaggle_kernel.kernel_output(kernel_ref)
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))
