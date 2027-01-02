"""Jobs. State lives in the site's existing database, so there is no second queue server to run or lose.

A job is cut into pieces (tasks): frame ranges per scene, one piece per scene that seals its frames into a high-quality scene
file (the raw frames are then dropped, so a long film does not fill the disk), and one finishing piece that joins the scenes,
adds sound and encodes.
A worker holds a piece on a short lease that it must keep renewing. If it dies, the lease runs out and the piece goes back
in the queue; frames already stored are kept, so the next worker draws only what is missing. Every write from a worker
must carry the current lease, so a machine that was thought dead cannot overwrite the machine that replaced it.

job:  queued -> rendering -> finishing -> done | failed | cancelled        task: ready | blocked | running | done | failed | cancelled"""
import asyncio
import hashlib
import hmac
import os
import re
import secrets
import time
import uuid

from pymongo import ReturnDocument

from .policy import CORE, LITE, MODES, VERIFIED, Denied, allow

LEASE = 60.0
MIN_FREE = int(os.environ.get('OMNIRENDER_MIN_FREE_MB', '2048')) << 20
ACTIVE = ('queued', 'rendering', 'finishing')
_ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$')
_NOID = {'_id': 0}


def _num(v, lo, hi, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        raise Denied('%s must be a number from %g to %g' % (what, lo, hi), 422)
    return v


class Manager:
    def __init__(self, db, store, engines, lease=LEASE, clock=time.time, verified=None):
        self.db, self.store, self.engines, self.lease, self.now = db, store, set(engines), lease, clock
        self.verified = VERIFIED if verified is None else verified
        self._locks = {}   # (mode, owner) -> asyncio.Lock for job admission

    async def ensure_indexes(self):
        await self.db.omnirender_jobs.create_index('id', unique=True)
        await self.db.omnirender_jobs.create_index([('mode', 1), ('owner', 1), ('created', 1)])
        await self.db.omnirender_tasks.create_index('id', unique=True)
        await self.db.omnirender_tasks.create_index([('mode', 1), ('state', 1), ('priority', -1), ('created', 1)])
        await self.db.omnirender_tasks.create_index('job')
        await self.db.omnirender_assets.create_index('id', unique=True)
        await self.db.omnirender_workers.create_index('id', unique=True)
        await self.db.omnirender_core_members.create_index('user_id', unique=True)

    async def _log(self, mode, event, **kw):
        await self.db.omnirender_events.insert_one(dict(kw, mode=mode, event=event, at=self.now()))

    # ------------------------------------------------------------------ people
    async def add_asset(self, user, mode, data, kind):
        m = await allow(self.db, user, mode)
        if kind not in ('image', 'depth', 'audio', 'scene', 'model'):
            raise Denied('Unknown asset kind', 422)
        if not data or len(data) > m.asset_bytes:
            raise Denied('The file is empty or too large for this mode', 413)
        if kind == 'model' and data[:4] != b'glTF':
            raise Denied('A 3D model must be a .glb file', 422)
        a = {'id': 'ast_' + uuid.uuid4().hex, 'mode': mode, 'owner': user['id'], 'kind': kind, 'bytes': len(data),
             'sha256': hashlib.sha256(data).hexdigest(), 'created': self.now()}
        self.store.scope(mode, 'assets').put(data, a['id'])
        await self.db.omnirender_assets.insert_one(dict(a))
        return a

    def _mine(self, user, mode):
        """Lite: only your own. Core: the studio shares its own productions."""
        return {'mode': mode} if mode == CORE else {'mode': mode, 'owner': user['id']}

    async def _asset(self, user, mode, aid, kind):
        a = await self.db.omnirender_assets.find_one(dict(self._mine(user, mode), id=str(aid), kind=kind))
        if not a:
            raise Denied('%s file not found: %s' % (kind, str(aid)[:60]), 404)
        return a['id']

    async def submit(self, user, mode, spec):
        m = await allow(self.db, user, mode)
        if not isinstance(spec, dict):
            raise Denied('The job must be an object', 422)
        unknown = set(spec) - {'title', 'engine', 'preset', 'width', 'height', 'fps', 'priority', 'chunk', 'scenes', 'audio'}
        if unknown:
            raise Denied('Unknown setting: ' + ', '.join(sorted(map(str, unknown)))[:200], 422)
        if spec.get('engine') not in self.engines:
            raise Denied('No such engine', 422)
        preset = m.presets.get(str(spec.get('preset')))
        if preset is None:
            raise Denied('No such preset', 422)                 # same words whether or not the other mode has it
        W, H, fps = spec.get('width'), spec.get('height'), spec.get('fps')
        for v, what in ((W, 'width'), (H, 'height')):
            _num(v, 64, 16384, what)
            if not isinstance(v, int) or v % 2:
                raise Denied(what + ' must be an even whole number', 422)
        if W * H > m.max_pixels or fps not in m.fps:
            raise Denied('%s allows up to %d pixels a frame at %s fps' % (m.title, m.max_pixels, '/'.join(map(str, m.fps))), 422)
        if fps not in self.verified.get((W, H), ()):
            raise Denied('%dx%d at %d fps has not passed a render test yet' % (W, H, fps), 422)
        scenes = spec.get('scenes')
        if not isinstance(scenes, list) or not 1 <= len(scenes) <= 500:
            raise Denied('A job needs 1 to 500 scenes', 422)
        clean, assets, total = [], set(), 0
        for sc in scenes:
            if not isinstance(sc, dict) or not _ID.match(str(sc.get('id', ''))) or sc['id'] in [c['id'] for c in clean]:
                raise Denied('Every scene needs its own simple id', 422)
            c = {'id': sc['id'], 'frames': int(_num(sc.get('frames'), 1, m.max_frames_per_job, 'frames'))}
            for k in ('image', 'depth', 'model'):
                if sc.get(k):
                    c[k] = await self._asset(user, mode, sc[k], k); assets.add(c[k])
            if spec['engine'] == 'memory_shot' and not ('image' in c and 'depth' in c):
                raise Denied('Each scene needs a start frame and its depth', 422)
            if spec['engine'] == 'model_shot' and 'model' not in c:
                raise Denied('Each scene needs a 3D model (.glb)', 422)
            if spec['engine'] == 'bloodshot':
                # only films installed on the render machines; a user never sends a program to run
                from studio3d.bloodshot import BUILTIN
                if sc.get('film') not in BUILTIN:
                    raise Denied('Each scene needs one of the installed Bloodshot films: ' + ', '.join(BUILTIN), 422)
                c['film'] = sc['film']
                pr = sc.get('params') or {}
                if not isinstance(pr, dict) or len(pr) > 16 or not all(isinstance(k, str) and _ID.match(k) and isinstance(v, (int, float, str)) and not isinstance(v, bool)
                                                                       and len(str(v)) <= 40 and re.match(r'^[A-Za-z0-9_.#:-]*$', str(v)) for k, v in pr.items()):
                    raise Denied('params must be up to 16 simple name=value settings', 422)
                if pr:
                    c['params'] = pr
            if sc.get('move') is not None:
                c['move'] = str(sc['move'])[:40]
            c['seed'] = int(_num(sc.get('seed', 0), 0, 2 ** 31, 'seed'))
            if sc.get('subject') is not None:
                b = sc['subject']
                if not isinstance(b, list) or len(b) != 4:
                    raise Denied('subject must be four numbers', 422)
                b = [float(_num(x, 0, 1, 'subject')) for x in b]
                if b[2] - b[0] < .02 or b[3] - b[1] < .02:
                    raise Denied('subject box is too small', 422)
                c['subject'] = b
            if sc.get('ground') is not None:
                gr = sc['ground']
                if not isinstance(gr, list) or len(gr) != 3:
                    raise Denied('ground must be three numbers 0-255', 422)
                c['ground'] = [int(_num(x, 0, 255, 'ground')) for x in gr]
            extra = set(sc) - {'id', 'frames', 'image', 'depth', 'model', 'move', 'seed', 'subject', 'ground', 'film', 'params'}
            if extra:
                raise Denied('Unknown scene setting: ' + ', '.join(sorted(map(str, extra)))[:200], 422)
            clean.append(c); total += c['frames']
        if total > m.max_frames_per_job:
            raise Denied('Too many frames for one job (%d, limit %d)' % (total, m.max_frames_per_job), 422)
        audio = await self._asset(user, mode, spec['audio'], 'audio') if spec.get('audio') else None
        if audio:
            assets.add(audio)
        lo, hi = m.priority
        pri = int(_num(spec.get('priority', lo), lo, hi, 'priority'))
        chunk = int(_num(spec.get('chunk', 48), 1, 1000, 'chunk'))
        # One submission at a time per creator (per studio for Core) in this process, so the count below
        # always sees every job written before it. The count-after-write check still covers several processes.
        who = {'mode': mode} if mode == CORE else {'mode': mode, 'owner': user['id']}
        key = (mode,) if mode == CORE else (mode, user['id'])
        async with self._locks.setdefault(key, asyncio.Lock()):
            return await self._admit(user, mode, who, spec, clean, audio, assets, pri, chunk, total, preset, W, H, fps, m)

    async def _admit(self, user, mode, who, spec, clean, audio, assets, pri, chunk, total, preset, W, H, fps, m):
        t = self.now()
        job = {'id': 'job_' + uuid.uuid4().hex, 'mode': mode, 'owner': user['id'], 'title': str(spec.get('title', 'Untitled'))[:120],
               'engine': spec['engine'], 'preset': spec['preset'], 'settings': dict(preset, width=W, height=H, fps=fps), 'scenes': clean,
               'audio': audio, 'assets': sorted(assets), 'priority': pri, 'frames': total, 'state': 'queued', 'created': t, 'error': None}
        await self.db.omnirender_jobs.insert_one(dict(job))
        # Count after writing: when two arrive together both are seen, and the later one is taken back.
        rows = await self.db.omnirender_jobs.find(who, {'_id': 0, 'id': 1, 'state': 1, 'created': 1, 'frames': 1}).to_list(100000)
        rows.sort(key=lambda r: (r['created'], r['id']))
        upto = rows[:[r['id'] for r in rows].index(job['id']) + 1]
        problem = None
        if sum(r['state'] in ACTIVE for r in upto) > m.max_active_jobs:
            problem = 'You already have %d jobs in progress' % m.max_active_jobs
        elif sum(r['frames'] for r in upto if r['created'] > t - 86400) > m.frames_per_day:
            problem = 'This would pass the limit of %d frames a day' % m.frames_per_day
        if problem:
            await self.db.omnirender_jobs.delete_one({'id': job['id']})
            raise Denied(problem, 429)
        base = {'job': job['id'], 'mode': mode, 'owner': user['id'], 'engine': job['engine'], 'priority': pri, 'created': t, 'attempts': 0, 'lease': None,
                'lease_until': 0, 'not_before': 0, 'worker': None}
        tasks = []
        for k, sc in enumerate(clean):
            for a in range(0, sc['frames'], chunk):
                tasks.append(dict(base, id='tsk_' + uuid.uuid4().hex, kind='frames', scene=sc['id'], first=a, last=min(a + chunk, sc['frames']) - 1,
                                  state='ready', order=len(tasks), size=min(chunk, sc['frames'] - a)))
            tasks.append(dict(base, id='tsk_' + uuid.uuid4().hex, kind='scene', engine='finish', scene=sc['id'], state='blocked', order=len(tasks), size=0))
        tasks.append(dict(base, id='tsk_' + uuid.uuid4().hex, kind='finish', engine='finish', state='blocked', order=len(tasks), size=0))
        await self.db.omnirender_tasks.insert_many(tasks)
        await self._log(mode, 'job_submitted', job=job['id'], frames=total)
        return await self.status(user, mode, job['id'])

    async def _job(self, user, mode, jid):
        await allow(self.db, user, mode)
        j = await self.db.omnirender_jobs.find_one(dict(self._mine(user, mode), id=str(jid)), _NOID)
        if not j:
            raise Denied('Job not found', 404)
        return j

    async def status(self, user, mode, jid):
        j = await self._job(user, mode, jid)
        ts = await self.db.omnirender_tasks.find({'job': j['id']}, _NOID).to_list(100000)
        done = sum(len(self._stored(j, t)) if t['state'] != 'done' else t['size'] for t in ts if t['kind'] == 'frames')
        return {'id': j['id'], 'mode': mode, 'title': j['title'], 'state': j['state'], 'error': j['error'], 'frames': j['frames'], 'frames_done': done,
                'progress': round(100 * (done / j['frames'] * 0.95 + (0.05 if j['state'] == 'done' else 0)), 1), 'priority': j['priority'],
                'pieces': {s: sum(t['state'] == s for t in ts) for s in ('ready', 'blocked', 'running', 'done', 'failed', 'cancelled')},
                'retries': sum(max(0, t['attempts'] - (t['state'] in ('running', 'done'))) for t in ts), 'output': j.get('output')}

    async def jobs(self, user, mode, limit=50):
        await allow(self.db, user, mode)
        return await self.db.omnirender_jobs.find(self._mine(user, mode), {'_id': 0, 'id': 1, 'title': 1, 'state': 1, 'frames': 1, 'created': 1, 'priority': 1}) \
            .sort('created', -1).to_list(min(int(limit), 200))

    async def cancel(self, user, mode, jid):
        j = await self._job(user, mode, jid)
        r = await self.db.omnirender_jobs.update_one({'id': j['id'], 'state': {'$in': list(ACTIVE)}}, {'$set': {'state': 'cancelled'}})
        if r.modified_count:
            await self.db.omnirender_tasks.update_many({'job': j['id'], 'state': {'$in': ['ready', 'blocked', 'running']}},
                                                       {'$set': {'state': 'cancelled', 'lease': None}})
            await self._log(mode, 'job_cancelled', job=j['id'])
        return await self.status(user, mode, jid)

    async def resume(self, user, mode, jid):
        """Carry on a failed or cancelled job. Frames already stored are kept."""
        j = await self._job(user, mode, jid); m = MODES[mode]
        if j['state'] not in ('failed', 'cancelled'):
            raise Denied('Only a failed or cancelled job can be resumed', 409)
        n = await self.db.omnirender_jobs.count_documents(dict(self._mine(user, mode), state={'$in': list(ACTIVE)}))
        if n >= m.max_active_jobs:
            raise Denied('You already have %d jobs in progress' % m.max_active_jobs, 429)
        r = await self.db.omnirender_jobs.update_one({'id': j['id'], 'state': j['state']}, {'$set': {'state': 'queued', 'error': None}})
        if r.modified_count:
            new = {'attempts': 0, 'lease': None, 'not_before': 0}
            await self.db.omnirender_tasks.update_many({'job': j['id'], 'kind': 'frames', 'state': {'$ne': 'done'}}, {'$set': dict(new, state='ready')})
            await self.db.omnirender_tasks.update_many({'job': j['id'], 'kind': {'$in': ['scene', 'finish']}, 'state': {'$ne': 'done'}}, {'$set': dict(new, state='blocked')})
            await self._advance(j['id']); await self._log(mode, 'job_resumed', job=j['id'])
        return await self.status(user, mode, jid)

    async def output(self, user, mode, jid):
        j = await self._job(user, mode, jid)
        if j['state'] != 'done':
            raise Denied('Not finished yet', 409)
        return self.store.scope(mode, 'jobs', j['id']).path('output.mp4')

    # ------------------------------------------------------------------ render machines
    async def add_worker(self, by, mode, name):
        """An admin makes a key for one machine and ONE mode. The key is shown once; only its fingerprint is kept."""
        if (by or {}).get('role') != 'admin':
            raise Denied('Not allowed')
        if mode == CORE:
            await allow(self.db, by, CORE)
        if mode not in MODES:
            raise Denied('No such render mode', 404)
        wid, secret = 'wrk_' + uuid.uuid4().hex, secrets.token_urlsafe(32)
        await self.db.omnirender_workers.insert_one({'id': wid, 'mode': mode, 'name': str(name)[:60], 'key': hashlib.sha256(secret.encode()).hexdigest(),
                                                     'off': False, 'seen': 0, 'engines': [], 'host': None})
        return {'id': wid, 'mode': mode, 'key': wid + '.' + secret}

    async def worker(self, key):
        wid, _, secret = str(key or '').partition('.')
        w = await self.db.omnirender_workers.find_one({'id': wid}, _NOID)
        if not hmac.compare_digest((w or {}).get('key', '0' * 64), hashlib.sha256(secret.encode()).hexdigest()) or not w or w['off']:
            raise Denied('Unknown render machine', 401)
        return w

    async def set_worker(self, by, wid, off):
        if (by or {}).get('role') != 'admin':
            raise Denied('Not allowed')
        w = await self.db.omnirender_workers.find_one({'id': wid})
        if not w:
            raise Denied('Not found', 404)
        if w['mode'] == CORE:
            await allow(self.db, by, CORE)
        await self.db.omnirender_workers.update_one({'id': wid}, {'$set': {'off': bool(off)}})
        if off:
            await self.db.omnirender_tasks.update_many({'worker': wid, 'state': 'running'}, {'$set': {'lease_until': 0}})

    async def sweep(self):
        """Take back pieces whose machine went quiet."""
        t = self.now(); n = 0
        for x in await self.db.omnirender_tasks.find({'state': 'running', 'lease_until': {'$lt': t}}, _NOID).to_list(1000):
            n += await self._lost(x, 'the render machine stopped answering')
        return n

    async def _lost(self, x, why):
        t, m = self.now(), MODES[x['mode']]; last = x['attempts'] >= m.attempts
        r = await self.db.omnirender_tasks.update_one({'id': x['id'], 'state': 'running', 'lease': x['lease']}, {'$set': {
            'state': 'failed' if last else 'ready', 'lease': None, 'worker': None, 'error': str(why)[:500],
            'not_before': t + (0 if self.lease < 5 else min(300, 5 * 2 ** x['attempts']))}})
        if not r.modified_count:
            return 0
        await self._log(x['mode'], 'piece_failed' if last else 'piece_requeued', job=x['job'], task=x['id'], why=str(why)[:500])
        if last:
            await self.db.omnirender_jobs.update_one({'id': x['job'], 'state': {'$in': list(ACTIVE)}}, {'$set': {
                'state': 'failed', 'error': 'A piece failed %d times: %s' % (x['attempts'], str(why)[:300])}})
            await self.db.omnirender_tasks.update_many({'job': x['job'], 'state': {'$in': ['ready', 'blocked', 'running']}}, {'$set': {'state': 'cancelled', 'lease': None}})
        return 1

    async def claim(self, w, engines, host):
        """Next piece for this machine: its own mode only, highest priority first, oldest first."""
        mode, m, t = w['mode'], MODES[w['mode']], self.now()
        engines = [str(e)[:40] for e in engines][:20]
        await self.db.omnirender_workers.update_one({'id': w['id']}, {'$set': {'seen': t, 'engines': engines, 'host': str(host)[:80]}})
        await self.sweep()
        if mode == LITE:                                         # on a shared machine the studio goes first
            same = [x['id'] for x in await self.db.omnirender_workers.find({'mode': CORE, 'host': str(host)[:80]}, {'_id': 0, 'id': 1}).to_list(100)]
            if same and await self.db.omnirender_tasks.find_one({'state': 'running', 'worker': {'$in': same}}):
                return None
        lease, kinds = uuid.uuid4().hex, ['frames', 'scene', 'finish']
        if self.store.free(mode) < MIN_FREE:                     # hold new frames; sealing scenes still runs and frees space
            kinds = ['scene', 'finish']
        x = await self.db.omnirender_tasks.find_one_and_update(
            {'mode': mode, 'state': 'ready', 'kind': {'$in': kinds}, 'engine': {'$in': engines + ['finish']}, 'not_before': {'$lte': t}},
            {'$set': {'state': 'running', 'lease': lease, 'worker': w['id'], 'lease_until': t + self.lease, 'started': t}, '$inc': {'attempts': 1}},
            sort=[('priority', -1), ('created', 1), ('order', 1)], return_document=ReturnDocument.AFTER)
        if not x:
            return None
        x.pop('_id', None)
        if await self.db.omnirender_tasks.count_documents({'mode': mode, 'state': 'running'}) > m.max_running_tasks:
            await self.db.omnirender_tasks.update_one({'id': x['id'], 'lease': lease}, {'$set': {'state': 'ready', 'lease': None, 'worker': None}, '$inc': {'attempts': -1}})
            return None
        j = await self.db.omnirender_jobs.find_one({'id': x['job'], 'mode': mode}, _NOID)
        await self.db.omnirender_jobs.update_one({'id': j['id'], 'state': 'queued'}, {'$set': {'state': 'rendering'}})
        out = {'task': x['id'], 'lease': lease, 'lease_seconds': self.lease, 'kind': x['kind'], 'engine': x['engine'], 'job': j['id'], 'settings': j['settings']}
        if x['kind'] == 'frames':
            sc = next(s for s in j['scenes'] if s['id'] == x['scene']); have = self._stored(j, x)
            out.update(scene=sc, wanted=[i for i in range(x['first'], x['last'] + 1) if i not in have], assets=[sc[k] for k in ('image', 'depth', 'model') if k in sc])
        elif x['kind'] == 'scene':
            out.update(scenes=[{'id': s['id'], 'frames': s['frames']} for s in j['scenes'] if s['id'] == x['scene']], assets=[])
        else:
            out.update(scenes=[{'id': s['id'], 'frames': s['frames']} for s in j['scenes']], audio=j['audio'], assets=[j['audio']] if j['audio'] else [])
        return out

    async def _held(self, w, tid, lease):
        x = await self.db.omnirender_tasks.find_one({'id': str(tid), 'worker': w['id'], 'mode': w['mode'], 'state': 'running', 'lease': str(lease)}, _NOID)
        if not x or x['lease_until'] < self.now():
            raise Denied('This piece is no longer yours', 409)
        return x, await self.db.omnirender_jobs.find_one({'id': x['job'], 'mode': w['mode']}, _NOID)

    async def heartbeat(self, w, tid, lease):
        x, _ = await self._held(w, tid, lease)
        await self.db.omnirender_tasks.update_one({'id': x['id'], 'lease': x['lease']}, {'$set': {'lease_until': self.now() + self.lease}})
        await self.db.omnirender_workers.update_one({'id': w['id']}, {'$set': {'seen': self.now()}})

    async def read_asset(self, w, tid, lease, aid):
        """A machine can read only the files of the piece it is holding."""
        x, j = await self._held(w, tid, lease)
        if aid not in j['assets']:
            raise Denied('Not found', 404)
        return self.store.scope(w['mode'], 'assets').get(aid)

    def _stored(self, j, x):
        names = self.store.scope(j['mode'], 'jobs', j['id']).names('frames', x['scene'])
        return {int(n[:-4]) for n in names if x['first'] <= int(n[:-4]) <= x['last']}

    async def put_frame(self, w, tid, lease, number, png):
        x, j = await self._held(w, tid, lease)
        if x['kind'] != 'frames' or not x['first'] <= int(number) <= x['last']:
            raise Denied('That frame is not part of this piece', 409)
        W, H = j['settings']['width'], j['settings']['height']
        if len(png) > W * H * 8 or png[:8] != b'\x89PNG\r\n\x1a\n' or png[-8:-4] != b'IEND' or (int.from_bytes(png[16:20], 'big'), int.from_bytes(png[20:24], 'big')) != (W, H):
            raise Denied('Not a complete %dx%d picture' % (W, H), 422)
        self.store.scope(w['mode'], 'jobs', j['id']).put(png, 'frames', x['scene'], '%06d.png' % int(number))
        await self.db.omnirender_tasks.update_one({'id': x['id'], 'lease': x['lease']}, {'$set': {'lease_until': self.now() + self.lease}})

    async def get_frame(self, w, tid, lease, scene, number):
        x, j = await self._held(w, tid, lease)
        if x['kind'] != 'scene' or scene != x['scene']:
            raise Denied('Not found', 404)
        return self.store.scope(w['mode'], 'jobs', j['id']).get('frames', scene, '%06d.png' % int(number))

    async def get_scene(self, w, tid, lease, scene):
        x, j = await self._held(w, tid, lease)
        if x['kind'] != 'finish':
            raise Denied('Not found', 404)
        return self.store.scope(w['mode'], 'jobs', j['id']).get('scenes', scene + '.mp4')

    async def complete(self, w, tid, lease, output=None, info=None):
        x, j = await self._held(w, tid, lease)
        if x['kind'] == 'frames':
            missing = x['size'] - len(self._stored(j, x))
            if missing:
                raise Denied('%d frames of this piece are missing' % missing, 409)
        else:
            if not output or output[4:8] != b'ftyp':
                raise Denied('The finished film is missing', 422)
            self.store.scope(w['mode'], 'jobs', j['id']).put(output, *(('output.mp4',) if x['kind'] == 'finish' else ('scenes', x['scene'] + '.mp4')))
        r = await self.db.omnirender_tasks.update_one({'id': x['id'], 'lease': x['lease'], 'state': 'running'},
                                                      {'$set': {'state': 'done', 'lease': None, 'seconds': self.now() - x['started']}})
        if not r.modified_count:
            raise Denied('This piece is no longer yours', 409)
        if x['kind'] == 'finish':
            await self.db.omnirender_jobs.update_one({'id': j['id'], 'state': {'$in': list(ACTIVE)}}, {'$set': {'state': 'done', 'finished': self.now(), 'output': {
                'bytes': len(output), 'sha256': hashlib.sha256(output).hexdigest()}}})
            await self._log(j['mode'], 'job_done', job=j['id'])
            self.store.scope(w['mode'], 'jobs', j['id']).drop('scenes')
        else:
            if x['kind'] == 'scene':
                self.store.scope(w['mode'], 'jobs', j['id']).drop('frames', x['scene'])
            await self._advance(j['id'])

    async def _advance(self, jid):
        T = self.db.omnirender_tasks
        for sc in await T.find({'job': jid, 'kind': 'scene', 'state': 'blocked'}, _NOID).to_list(1000):
            if not await T.find_one({'job': jid, 'kind': 'frames', 'scene': sc['scene'], 'state': {'$ne': 'done'}}):
                await T.update_one({'id': sc['id'], 'state': 'blocked'}, {'$set': {'state': 'ready'}})
        if not await T.find_one({'job': jid, 'kind': {'$in': ['frames', 'scene']}, 'state': {'$ne': 'done'}}):
            r = await T.update_one({'job': jid, 'kind': 'finish', 'state': 'blocked'}, {'$set': {'state': 'ready'}})
            if r.modified_count:
                await self.db.omnirender_jobs.update_one({'id': jid, 'state': {'$in': list(ACTIVE)}}, {'$set': {'state': 'finishing'}})

    async def fail(self, w, tid, lease, why):
        x, _ = await self._held(w, tid, lease)
        await self._lost(x, why)

    # ------------------------------------------------------------------ monitoring
    async def metrics(self, modes):
        """Prometheus text. Holds counts only: no titles, names or settings."""
        out, t = [], self.now()
        for mode in modes:
            for s in ('queued', 'rendering', 'finishing', 'done', 'failed', 'cancelled'):
                out.append('omnirender_jobs{mode="%s",state="%s"} %d' % (mode, s, await self.db.omnirender_jobs.count_documents({'mode': mode, 'state': s})))
            for s in ('ready', 'blocked', 'running', 'done', 'failed'):
                out.append('omnirender_pieces{mode="%s",state="%s"} %d' % (mode, s, await self.db.omnirender_tasks.count_documents({'mode': mode, 'state': s})))
            out.append('omnirender_workers_alive{mode="%s"} %d' % (mode, await self.db.omnirender_workers.count_documents({'mode': mode, 'off': False, 'seen': {'$gt': t - 2 * self.lease}})))
            out.append('omnirender_requeued_total{mode="%s"} %d' % (mode, await self.db.omnirender_events.count_documents({'mode': mode, 'event': 'piece_requeued'})))
        return '\n'.join(out) + '\n'
