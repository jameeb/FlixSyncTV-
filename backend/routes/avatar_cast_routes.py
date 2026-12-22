"""FlixSyncTV master AI avatar cast (220 slots) - FastAPI mount of services/avatar_cast.

Same API as the standalone server (python -m services.avatar_cast serve). Access by X-Cast-Token
(env CREATORONE_CAST_TOKENS). Database: env CREATORONE_CAST_DB (SQLite on the server's data volume).
The older /api/casting engine reads the same avatars (exact supplied text) through services.avatar_cast.legacy.
"""
import os

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from services.avatar_cast import legacy
from services.avatar_cast.api import CastAPI, PREFIX

router = APIRouter(tags=["Master Cast (220 AI avatars)"])
_api = None
_UI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "services", "avatar_cast", "ui", "index.html")


def get_api() -> CastAPI:
    global _api
    if _api is None:
        _api = CastAPI()
        legacy.record_in_store(_api.store)
    return _api


@router.get("/cast-manager", response_class=HTMLResponse)
async def cast_manager_ui():
    with open(_UI, encoding="utf-8") as f:
        return HTMLResponse(f.read())


@router.api_route(PREFIX + "/{path:path}", methods=["GET", "POST"])
async def avatar_cast(path: str, request: Request):
    body = {}
    if request.method == "POST":
        raw = await request.body()
        if len(raw) > 2 * 1024 * 1024:
            return JSONResponse({"error": "body too large"}, status_code=413)
        try:
            body = (await request.json()) if raw else {}
        except ValueError:
            return JSONResponse({"error": "body must be JSON"}, status_code=400)
    code, payload = get_api().handle(request.method, PREFIX + "/" + path, dict(request.query_params), body,
                                     request.headers.get("X-Cast-Token"))
    return JSONResponse(payload, status_code=code)
