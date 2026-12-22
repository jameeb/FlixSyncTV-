"""OmniRender web addresses. All decisions are made in omnirender/policy.py and manager.py; this file only passes them on.

  /api/omnirender/lite/...   CreatorHub creators         /api/omnirender/core/...   named internal studio accounts only
  /api/omnirender/worker/... render machines (own keys)  /api/omnirender/admin/...  admin"""
from typing import Dict, List

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from ecosystem.common import current_admin, current_user, db
from omnirender import policy
from omnirender.engines import ENGINES
from omnirender.manager import Manager
from omnirender.store import LocalStore

router = APIRouter(prefix='/api/omnirender', tags=['OmniRender'])
MODE = '/{mode}'


def manager():
    return Manager(db, LocalStore(), ENGINES)


async def _do(coro):
    try:
        return await coro
    except policy.Denied as e:
        raise HTTPException(e.status, e.message)


async def _body(request, limit):
    """Read an upload without letting it grow past the limit."""
    n = request.headers.get('content-length')
    if n and n.isdigit() and int(n) > limit:
        raise HTTPException(413, 'Too large')
    buf = bytearray()
    async for part in request.stream():
        buf += part
        if len(buf) > limit:
            raise HTTPException(413, 'Too large')
    return bytes(buf)


@router.get('/capabilities')
async def capabilities(user: Dict = Depends(current_user)):
    """What this account can really use now. Core is listed only to its members."""
    out = []
    for name in (policy.LITE, policy.CORE):
        try:
            m = await policy.allow(db, user, name)
        except policy.Denied:
            continue
        out.append({'mode': name, 'title': m.title, 'presets': sorted(m.presets), 'limits': {'active_jobs': m.max_active_jobs, 'frames_per_job': m.max_frames_per_job,
                    'frames_per_day': m.frames_per_day}, 'sizes': [{'width': w, 'height': h, 'fps': [f for f in fs if f in m.fps]} for (w, h), fs in policy.VERIFIED.items() if w * h <= m.max_pixels]})
    return {'modes': out}


# ---- render machines (declared before /{mode} so "worker" and "admin" are never read as a mode)
async def machine(x_render_key: str = Header(default='')):
    return await _do(manager().worker(x_render_key))


class ClaimIn(BaseModel):
    engines: List[str] = Field(default_factory=list, max_length=20)
    host: str = Field(default='', max_length=80)


class FailIn(BaseModel):
    why: str = Field(default='', max_length=500)


@router.post('/worker/claim')
async def claim(b: ClaimIn, w: Dict = Depends(machine)):
    return await _do(manager().claim(w, b.engines, b.host)) or {'task': None}


@router.post('/worker/{task}/heartbeat')
async def heartbeat(task: str, w: Dict = Depends(machine), x_lease: str = Header(default='')):
    await _do(manager().heartbeat(w, task, x_lease)); return {'ok': True}


@router.get('/worker/{task}/asset/{asset}')
async def worker_asset(task: str, asset: str, w: Dict = Depends(machine), x_lease: str = Header(default='')):
    return PlainTextResponse(await _do(manager().read_asset(w, task, x_lease, asset)), media_type='application/octet-stream')


@router.put('/worker/{task}/frame/{number}')
async def put_frame(task: str, number: int, request: Request, w: Dict = Depends(machine), x_lease: str = Header(default='')):
    await _do(manager().put_frame(w, task, x_lease, number, await _body(request, 80 << 20))); return {'ok': True}


@router.get('/worker/{task}/source/{scene}/{number}')
async def get_frame(task: str, scene: str, number: int, w: Dict = Depends(machine), x_lease: str = Header(default='')):
    return PlainTextResponse(await _do(manager().get_frame(w, task, x_lease, scene, number)), media_type='image/png')


@router.get('/worker/{task}/scene/{scene}')
async def get_scene(task: str, scene: str, w: Dict = Depends(machine), x_lease: str = Header(default='')):
    return PlainTextResponse(await _do(manager().get_scene(w, task, x_lease, scene)), media_type='video/mp4')


@router.post('/worker/{task}/complete')
async def complete(task: str, request: Request, w: Dict = Depends(machine), x_lease: str = Header(default='')):
    await _do(manager().complete(w, task, x_lease, await _body(request, 4 << 30))); return {'ok': True}


@router.post('/worker/{task}/fail')
async def fail(task: str, b: FailIn, w: Dict = Depends(machine), x_lease: str = Header(default='')):
    await _do(manager().fail(w, task, x_lease, b.why)); return {'ok': True}


# ---- admin
class WorkerIn(BaseModel):
    mode: str
    name: str = Field(min_length=1, max_length=60)


@router.post('/admin/workers')
async def add_worker(b: WorkerIn, user: Dict = Depends(current_admin)):
    return await _do(manager().add_worker(user, b.mode, b.name))


@router.delete('/admin/workers/{wid}')
async def stop_worker(wid: str, user: Dict = Depends(current_admin)):
    await _do(manager().set_worker(user, wid, True)); return {'ok': True}


@router.put('/admin/core-members/{user_id}')
async def add_member(user_id: str, user: Dict = Depends(current_admin)):
    await _do(policy.grant_core(db, user, user_id)); return {'ok': True}


@router.delete('/admin/core-members/{user_id}')
async def drop_member(user_id: str, user: Dict = Depends(current_admin)):
    await _do(policy.revoke_core(db, user, user_id)); return {'ok': True}


@router.get('/admin/metrics')
async def metrics(user: Dict = Depends(current_admin)):
    modes = [policy.LITE]
    try:
        await policy.allow(db, user, policy.CORE); modes.append(policy.CORE)
    except policy.Denied:
        pass
    return PlainTextResponse(await manager().metrics(modes))


# ---- people
@router.post(MODE + '/assets/{kind}')
async def add_asset(mode: str, kind: str, request: Request, user: Dict = Depends(current_user)):
    m = await _do(policy.allow(db, user, mode))                  # refused before a single byte is read
    return await _do(manager().add_asset(user, mode, await _body(request, m.asset_bytes), kind))


@router.post(MODE + '/jobs')
async def submit(mode: str, spec: Dict, user: Dict = Depends(current_user)):
    return await _do(manager().submit(user, mode, spec))


@router.get(MODE + '/jobs')
async def jobs(mode: str, user: Dict = Depends(current_user)):
    return {'jobs': await _do(manager().jobs(user, mode))}


@router.get(MODE + '/jobs/{job}')
async def status(mode: str, job: str, user: Dict = Depends(current_user)):
    return await _do(manager().status(user, mode, job))


@router.post(MODE + '/jobs/{job}/cancel')
async def cancel(mode: str, job: str, user: Dict = Depends(current_user)):
    return await _do(manager().cancel(user, mode, job))


@router.post(MODE + '/jobs/{job}/resume')
async def resume(mode: str, job: str, user: Dict = Depends(current_user)):
    return await _do(manager().resume(user, mode, job))


@router.get(MODE + '/jobs/{job}/output')
async def output(mode: str, job: str, user: Dict = Depends(current_user)):
    return FileResponse(await _do(manager().output(user, mode, job)), media_type='video/mp4')
