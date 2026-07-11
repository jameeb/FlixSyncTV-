"""
CreatorOne GPU Rotation Orchestrator
====================================

Coordinates render sessions across free GPU platforms (Lightning AI, Kaggle,
Colab, SageMaker Studio Lab) with a paid Vast.ai fallback. State lives in
MongoDB (`gpu_rotation_state`, `gpu_sessions` collections).

Reality check on automation levels per platform:

  Platform              API automatable?   Notes
  --------------------  -----------------  --------------------------------
  Lightning AI          partial            SDK exists, but no free-tier session provisioner
  Kaggle                yes (CLI/API)      quota + kernel run via `kaggle` CLI
  Google Colab          NO                 no public API — user-driven
  SageMaker Studio Lab  NO                 no public API — user-driven
  Vast.ai               YES                full REST API for start/stop/cost

For user-driven platforms this module is a **coordinator**: it enforces the
30-min-before-timeout rotation rule, times sessions, tracks quota, triggers
Nextcloud vault uploads before a session ends, and logs paid-session costs.
It does not click browser buttons on your behalf.
"""

from __future__ import annotations

import asyncio
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)

# Rotation order per user spec: Lightning → Kaggle → Lightning → Colab → SageMaker
ROTATION_ORDER = [
    "lightning_ai_1",
    "kaggle",
    "lightning_ai_2",
    "colab",
    "sagemaker_studio_lab",
]

# Human-facing metadata for the UI.
PLATFORMS: dict[str, dict[str, Any]] = {
    "lightning_ai_1": {
        "display": "Lightning AI (slot 1)",
        "kind": "free",
        "session_minutes": 240,       # 4-hour Studio sessions on free tier
        "weekly_quota_min": 15 * 60,  # 15 GPU hrs/week free tier heuristic
        "automation": "partial",
        "url": "https://lightning.ai/studios",
    },
    "kaggle": {
        "display": "Kaggle",
        "kind": "free",
        "session_minutes": 9 * 60,    # 9-hour kernel timeout
        "weekly_quota_min": 30 * 60,  # 30 GPU hrs/week
        "automation": "api",
        "url": "https://www.kaggle.com/code",
    },
    "lightning_ai_2": {
        "display": "Lightning AI (slot 2)",
        "kind": "free",
        "session_minutes": 240,
        "weekly_quota_min": 15 * 60,
        "automation": "partial",
        "url": "https://lightning.ai/studios",
    },
    "colab": {
        "display": "Google Colab",
        "kind": "free",
        "session_minutes": 12 * 60,   # standard T4 free-tier max
        "weekly_quota_min": None,     # no advertised weekly cap; use idle disconnects
        "automation": "manual",
        "url": "https://colab.research.google.com",
    },
    "sagemaker_studio_lab": {
        "display": "SageMaker Studio Lab",
        "kind": "free",
        "session_minutes": 4 * 60,    # 4-hour GPU cap per session
        "weekly_quota_min": None,
        "automation": "manual",
        "url": "https://studiolab.sagemaker.aws",
    },
    "vast_ai": {
        "display": "Vast.ai (RTX 5080 · ComfyUI)",
        "kind": "paid",
        "session_minutes": None,
        "weekly_quota_min": None,
        "automation": "api",
        "hourly_cost_usd": 0.264,
        "url": "https://cloud.vast.ai",
    },
}

TRANSITION_LEAD_MINUTES = 30  # spec: switch 30 min before session times out.


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# State model
# ---------------------------------------------------------------------------
async def _state_col(db: AsyncIOMotorDatabase):
    return db["gpu_rotation_state"]


async def _sessions_col(db: AsyncIOMotorDatabase):
    return db["gpu_sessions"]


async def get_state(db: AsyncIOMotorDatabase) -> dict:
    """Fetch or bootstrap the singleton rotation state."""
    col = await _state_col(db)
    doc = await col.find_one({"_id": "singleton"})
    if not doc:
        doc = {
            "_id": "singleton",
            "current_platform": None,
            "current_session_id": None,
            "current_session_started_at": None,
            "current_session_expires_at": None,
            "rotation_index": 0,
            "exhausted_this_week": [],
            "week_start": _now().isoformat(),
            "updated_at": _now().isoformat(),
        }
        await col.insert_one(doc)
    return doc


async def _next_platform_id(state: dict) -> str:
    """Return the next non-exhausted platform in rotation, or 'vast_ai' fallback."""
    exhausted = set(state.get("exhausted_this_week", []))
    order = ROTATION_ORDER
    start = state.get("rotation_index", 0)
    for offset in range(len(order)):
        pid = order[(start + offset) % len(order)]
        if pid not in exhausted:
            return pid
    # All free exhausted -> paid fallback
    return "vast_ai"


# ---------------------------------------------------------------------------
# Session lifecycle
# ---------------------------------------------------------------------------
async def start_session(
    db: AsyncIOMotorDatabase,
    *,
    platform: Optional[str] = None,
    notes: str = "",
) -> dict:
    """Start a session on `platform`, or pick the next non-exhausted one."""
    state = await get_state(db)
    if not platform:
        platform = await _next_platform_id(state)

    if platform not in PLATFORMS:
        raise ValueError(f"unknown platform: {platform}")
    meta = PLATFORMS[platform]

    now = _now()
    session_id = uuid.uuid4().hex
    expires_at: Optional[datetime] = None
    if meta.get("session_minutes"):
        expires_at = now + timedelta(minutes=meta["session_minutes"])

    # Vast.ai fallback: actually spin up an instance.
    vast_instance_id: Optional[int] = None
    if platform == "vast_ai":
        try:
            vast_instance_id = await _vast_start_instance()
        except Exception as e:
            logger.warning("Vast.ai start failed: %s", e)

    session = {
        "session_id": session_id,
        "platform": platform,
        "kind": meta["kind"],
        "started_at": now.isoformat(),
        "expires_at": expires_at.isoformat() if expires_at else None,
        "ended_at": None,
        "cost_usd": 0.0,
        "vast_instance_id": vast_instance_id,
        "vault_uploaded": False,
        "notes": notes,
    }
    sessions = await _sessions_col(db)
    await sessions.insert_one(session)

    state_col = await _state_col(db)
    idx = ROTATION_ORDER.index(platform) if platform in ROTATION_ORDER else state.get("rotation_index", 0)
    await state_col.update_one(
        {"_id": "singleton"},
        {"$set": {
            "current_platform": platform,
            "current_session_id": session_id,
            "current_session_started_at": now.isoformat(),
            "current_session_expires_at": expires_at.isoformat() if expires_at else None,
            "rotation_index": idx,
            "updated_at": now.isoformat(),
        }},
    )

    session.pop("_id", None)
    return session


async def end_session(
    db: AsyncIOMotorDatabase,
    *,
    reason: str = "manual",
    upload_to_vault: bool = True,
    artifacts: Optional[list[str]] = None,
) -> dict:
    """End the current session, uploading artifacts FIRST, then shutting down.

    Contract:
      1. If artifacts provided, upload each via `vault_uploader.upload_with_retry`
         (exponential backoff, size-confirmation).
      2. Only after ALL uploads confirm ok do we compute cost + shut down the
         Vast.ai instance and mark the session ended.
      3. If any upload fails after all retries, the session goes to
         `awaiting_upload_retry`; the Vast.ai instance is NOT shut down. A
         background task can retry later; UI surfaces the stuck session.
    """
    state = await get_state(db)
    sid = state.get("current_session_id")
    if not sid:
        return {"status": "no-active-session"}

    sessions = await _sessions_col(db)
    session = await sessions.find_one({"session_id": sid})
    if not session:
        return {"status": "session-not-found"}

    now = _now()

    # ---- Phase 1: upload artifacts with retry-and-confirm.  ----------------
    upload_results: list[dict] = []
    all_uploaded = True
    if upload_to_vault and artifacts:
        from services import nextcloud_storage, vault_uploader
        if nextcloud_storage.configured():
            for local in artifacts:
                res = await vault_uploader.upload_with_retry(
                    db, local, remote_subdir=f"renders/{sid[:8]}", session_id=sid,
                )
                upload_results.append(res)
                if not res["ok"]:
                    all_uploaded = False

    # If uploads failed → parking, no shutdown, no state teardown.
    if artifacts and not all_uploaded:
        await sessions.update_one({"session_id": sid}, {"$set": {
            "status": "awaiting_upload_retry",
            "upload_results": upload_results,
            "parked_at": now.isoformat(),
            "end_reason": reason,
        }})
        logger.warning(
            "Session %s parked in awaiting_upload_retry — %d/%d uploads failed; NOT shutting down Vast.ai",
            sid, sum(1 for u in upload_results if not u["ok"]), len(upload_results),
        )
        return await sessions.find_one({"session_id": sid}, {"_id": 0})

    # ---- Phase 2: cost + Vast.ai shutdown + state teardown.  ---------------
    updates: dict[str, Any] = {"ended_at": now.isoformat(), "end_reason": reason}
    if upload_results:
        updates["upload_results"] = upload_results
        updates["vault_uploaded"] = True
    else:
        updates["vault_uploaded"] = False

    meta = PLATFORMS[session["platform"]]
    if meta["kind"] == "paid" and meta.get("hourly_cost_usd"):
        started = datetime.fromisoformat(session["started_at"])
        hrs = max((now - started).total_seconds() / 3600.0, 0.0)
        updates["cost_usd"] = round(hrs * meta["hourly_cost_usd"], 4)

    if session["platform"] == "vast_ai" and session.get("vast_instance_id"):
        try:
            await _vast_stop_instance(session["vast_instance_id"])
            updates["vast_stopped"] = True
        except Exception as e:
            logger.warning("Vast.ai stop failed: %s", e)
            updates["vast_stopped"] = False
            updates["vast_stop_error"] = str(e)

    updates["status"] = "ended"
    await sessions.update_one({"session_id": sid}, {"$set": updates})

    state_col = await _state_col(db)
    await state_col.update_one(
        {"_id": "singleton"},
        {"$set": {
            "current_platform": None,
            "current_session_id": None,
            "current_session_started_at": None,
            "current_session_expires_at": None,
            "updated_at": now.isoformat(),
        }},
    )

    final = await sessions.find_one({"session_id": sid})
    final.pop("_id", None)
    return final


async def transition_next(db: AsyncIOMotorDatabase, reason: str = "auto") -> dict:
    """End current session and start next non-exhausted platform in rotation."""
    prev = await end_session(db, reason=reason, upload_to_vault=True)
    state = await get_state(db)
    # advance rotation_index by 1 for next selection.
    if state.get("rotation_index") is not None:
        state["rotation_index"] = (state["rotation_index"] + 1) % len(ROTATION_ORDER)
    next_platform = await _next_platform_id(state)
    started = await start_session(db, platform=next_platform, notes=f"auto-transition from {prev.get('platform', '?')}")
    return {"previous": prev, "current": started}


async def mark_quota_exhausted(db: AsyncIOMotorDatabase, platform: str) -> dict:
    """Flag a platform as out of quota for this week. Called manually or by /api/gpu/rotation/quota/exhaust."""
    if platform not in PLATFORMS:
        raise ValueError(f"unknown platform: {platform}")
    state_col = await _state_col(db)
    await state_col.update_one(
        {"_id": "singleton"},
        {"$addToSet": {"exhausted_this_week": platform},
         "$set": {"updated_at": _now().isoformat()}},
    )
    return await get_state(db)


async def reset_week(db: AsyncIOMotorDatabase) -> dict:
    """Clear the weekly exhaustion list. Called by the scheduler on week rollover."""
    state_col = await _state_col(db)
    await state_col.update_one(
        {"_id": "singleton"},
        {"$set": {
            "exhausted_this_week": [],
            "week_start": _now().isoformat(),
            "updated_at": _now().isoformat(),
        }},
    )
    return await get_state(db)


# ---------------------------------------------------------------------------
# Vast.ai REST API integration
# ---------------------------------------------------------------------------
# Vast.ai has an inconsistent v0/v1 migration; route per-endpoint.
VAST_V0 = "https://console.vast.ai/api/v0"
VAST_V1 = "https://console.vast.ai/api/v1"


def _vast_headers() -> dict:
    key = os.environ.get("VAST_AI_API_KEY")
    if not key:
        raise RuntimeError("VAST_AI_API_KEY not configured")
    return {"Authorization": f"Bearer {key}", "Accept": "application/json"}


async def vast_test_connection() -> tuple[bool, str]:
    """GET /api/v0/users/current/ — cheapest sanity check for the API key."""
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            r = await client.get(f"{VAST_V0}/users/current/", headers=_vast_headers())
            if r.status_code == 200:
                data = r.json()
                return True, f"connected as user id={data.get('id')} balance=${data.get('credit', 0):.2f}"
            return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, f"unreachable: {e}"


async def vast_list_instances() -> list[dict]:
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
        r = await client.get(f"{VAST_V1}/instances/", headers=_vast_headers())
        r.raise_for_status()
        return r.json().get("instances", [])


async def _vast_start_instance() -> Optional[int]:
    """Search for the cheapest RTX 5080 offer with ComfyUI-compatible image, launch it."""
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        # Search for RTX 5080 offers priced <= $0.30/hr, sorted by price asc.
        q = {
            "verified": {"eq": True},
            "gpu_name": {"eq": "RTX 5080"},
            "rentable": {"eq": True},
            "dph_total": {"lte": 0.30},
        }
        r = await client.put(
            f"{VAST_V0}/bundles/",
            headers=_vast_headers(),
            json={"q": q, "order": [["dph_total", "asc"]], "limit": 1},
        )
        r.raise_for_status()
        offers = r.json().get("offers", [])
        if not offers:
            raise RuntimeError("no matching RTX 5080 offer available")
        offer_id = offers[0]["id"]

        # Rent it with the ComfyUI docker template.
        r = await client.put(
            f"{VAST_V0}/asks/{offer_id}/",
            headers=_vast_headers(),
            json={
                "client_id": "me",
                "image": "yanwk/comfyui-boot:latest",
                "disk": 40,
                "runtype": "ssh",
                "label": "creatorone-comfyui",
            },
        )
        r.raise_for_status()
        contract = r.json()
        instance_id = contract.get("new_contract") or contract.get("id")
        logger.info("Vast.ai instance %s started (offer %s)", instance_id, offer_id)
        return instance_id


async def _vast_stop_instance(instance_id: int) -> None:
    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        r = await client.delete(f"{VAST_V1}/instances/{instance_id}/", headers=_vast_headers())
        if r.status_code not in (200, 204):
            raise RuntimeError(f"stop returned HTTP {r.status_code}: {r.text[:120]}")


# ---------------------------------------------------------------------------
# Kaggle REST API (Bearer-token auth — new KGAT_ token format)
# ---------------------------------------------------------------------------
KAGGLE_BASE = "https://www.kaggle.com/api/v1"


def _kaggle_headers() -> dict:
    token = os.environ.get("KAGGLE_API_TOKEN")
    if not token:
        raise RuntimeError("KAGGLE_API_TOKEN not configured")
    return {"Authorization": f"Bearer {token}", "Accept": "application/json"}


def _kaggle_username() -> Optional[str]:
    return os.environ.get("KAGGLE_USERNAME")


async def kaggle_status() -> dict:
    """Real Kaggle API auth + kernel inventory + best-effort quota hint."""
    token = os.environ.get("KAGGLE_API_TOKEN")
    if not token:
        return {"configured": False, "authenticated": False, "message": "KAGGLE_API_TOKEN not set"}

    username = _kaggle_username()
    result: dict[str, Any] = {"configured": True, "username": username}
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Auth smoke test via competitions/list (cheap, always available).
            r = await client.get(
                f"{KAGGLE_BASE}/competitions/list",
                headers=_kaggle_headers(),
                params={"search": "titanic"},
            )
            if r.status_code != 200:
                return {**result, "authenticated": False, "message": f"HTTP {r.status_code}: {r.text[:120]}"}
            result["authenticated"] = True

            # Kernel inventory for the user (if username set).
            if username:
                k = await client.get(
                    f"{KAGGLE_BASE}/kernels/list",
                    headers=_kaggle_headers(),
                    params={"user": username, "pageSize": 20},
                )
                if k.status_code == 200:
                    kernels = k.json()
                    result["kernels_owned"] = len(kernels)
                    result["kernels"] = [
                        {"ref": kk["ref"], "gpu": kk.get("enableGpu", False),
                         "language": kk.get("languageName")}
                        for kk in kernels[:10]
                    ]
    except httpx.HTTPError as e:
        return {**result, "authenticated": False, "message": f"unreachable: {e}"}

    result["message"] = f"Bearer auth OK; {result.get('kernels_owned', 0)} kernels owned by {username or '(no username set)'}."
    result["quota_hours_hint"] = "Free tier: 30 GPU hrs/week. Kaggle does not expose remaining hours via public API."
    return result


async def kaggle_kernel_status(kernel_ref: str) -> dict:
    """GET the running/queued status of a specific kernel."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(
            f"{KAGGLE_BASE}/kernels/status/{kernel_ref}",
            headers=_kaggle_headers(),
        )
        r.raise_for_status()
        return r.json()


async def kaggle_model_info(handle: str) -> dict:
    """Fetch metadata for a Kaggle Model handle like 'owner/model' or 'owner/model/framework/version'.

    Returns a normalized shape:
      { handle, title, author, license, framework, version, bytes, url, download_snippet }
    """
    parts = [p for p in handle.strip("/").split("/") if p]
    if len(parts) < 2:
        raise ValueError("handle must be 'owner/model' or 'owner/model/framework/version'")

    async with httpx.AsyncClient(timeout=10.0) as client:
        # First, always fetch the parent model for canonical metadata.
        parent_url = f"{KAGGLE_BASE}/models/{parts[0]}/{parts[1]}/get"
        r = await client.get(parent_url, headers=_kaggle_headers())
        if r.status_code != 200:
            raise RuntimeError(f"model lookup HTTP {r.status_code}: {r.text[:120]}")
        parent = r.json()

        # Pick a specific instance if the handle names one, else the first.
        instance: dict[str, Any] = {}
        instances = parent.get("instances", []) or []
        if len(parts) >= 4:
            framework, version = parts[2], parts[3]
            for i in instances:
                if i.get("framework", "").lower() == framework.lower() and str(i.get("slug")) == str(version):
                    instance = i
                    break
        if not instance and instances:
            instance = instances[0]

    return {
        "handle": handle,
        "title": parent.get("title"),
        "author": parent.get("author"),
        "ref": parent.get("ref"),
        "framework": instance.get("framework"),
        "version": instance.get("slug"),
        "license": instance.get("licenseName"),
        "bytes": instance.get("totalUncompressedBytes"),
        "url": instance.get("url") or f"https://www.kaggle.com/models/{parent.get('ref')}",
        "download_snippet": (
            f"import kagglehub\n"
            f'path = kagglehub.model_download("{handle}")\n'
            f'print(path)'
        ),
    }


# ---------------------------------------------------------------------------
# GPU Model Registry (Mongo-backed pinned model handles)
# ---------------------------------------------------------------------------
async def _models_col(db: AsyncIOMotorDatabase):
    return db["gpu_models"]


async def list_registered_models(db: AsyncIOMotorDatabase) -> list[dict]:
    col = await _models_col(db)
    docs = await col.find().sort("registered_at", -1).to_list(length=100)
    for d in docs:
        d.pop("_id", None)
    return docs


async def register_model(db: AsyncIOMotorDatabase, handle: str, purpose: str = "") -> dict:
    """Pin a Kaggle model handle to the registry; fetches metadata inline."""
    info = await kaggle_model_info(handle)
    entry = {
        **info,
        "purpose": purpose or "",
        "registered_at": _now().isoformat(),
    }
    col = await _models_col(db)
    await col.update_one({"handle": handle}, {"$set": entry}, upsert=True)
    return entry


async def unregister_model(db: AsyncIOMotorDatabase, handle: str) -> dict:
    col = await _models_col(db)
    r = await col.delete_one({"handle": handle})
    return {"deleted": r.deleted_count, "handle": handle}


# ---------------------------------------------------------------------------
# Session ledger / cost totals
# ---------------------------------------------------------------------------
async def ledger(db: AsyncIOMotorDatabase, limit: int = 50) -> dict:
    sessions = await _sessions_col(db)
    docs = await sessions.find().sort("started_at", -1).limit(limit).to_list(length=limit)
    for d in docs:
        d.pop("_id", None)
    paid_total = sum(d.get("cost_usd", 0.0) or 0.0 for d in docs if d.get("kind") == "paid")
    return {
        "sessions": docs,
        "paid_total_usd": round(paid_total, 4),
        "session_count": len(docs),
    }
