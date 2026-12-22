"""Self-hosted store for the master cast (SQLite file, stdlib only, CPU only).

Path: env CREATORONE_CAST_DB (default <package>/data/cast.sqlite3). Put it on the server's data volume.
Rules enforced here:
  - the 220 slot IDs are created once from the source and never renumbered, merged or deleted
    (there is no delete function; seeding refuses a source whose IDs differ);
  - supplied fields are immutable: every write re-checks supplied_sha256;
  - every change is appended to the audit table (who, what, when).
"""
import datetime
import hashlib
import json
import os
import sqlite3
import threading
import uuid

from . import source as S
from . import profile as P

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = os.path.join(HERE, 'data', 'cast.sqlite3')

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS avatars (id TEXT PRIMARY KEY, number INTEGER UNIQUE NOT NULL, doc TEXT NOT NULL,
    supplied_sha256 TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS field_history (id INTEGER PRIMARY KEY AUTOINCREMENT, avatar_id TEXT, field TEXT,
    value TEXT, source TEXT, entered_by TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS refs (ref_id TEXT PRIMARY KEY, avatar_id TEXT NOT NULL, kind TEXT NOT NULL,
    variation TEXT, path TEXT NOT NULL, sha256 TEXT NOT NULL, approved INTEGER NOT NULL DEFAULT 0,
    approved_by TEXT, features TEXT, added_at TEXT, UNIQUE(avatar_id, sha256));
CREATE TABLE IF NOT EXISTS productions (id TEXT PRIMARY KEY, doc TEXT NOT NULL, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS assignments (production_id TEXT NOT NULL, character_id TEXT NOT NULL, avatar_id TEXT NOT NULL,
    status TEXT NOT NULL, doc TEXT NOT NULL, updated_at TEXT, PRIMARY KEY(production_id, character_id));
CREATE TABLE IF NOT EXISTS checks (id TEXT PRIMARY KEY, production_id TEXT, avatar_id TEXT, shot_id TEXT,
    kind TEXT, verdict TEXT, doc TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS legacy_records (id TEXT PRIMARY KEY, doc TEXT NOT NULL, note TEXT);
CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, actor TEXT, action TEXT, doc TEXT);
"""


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


class CastStore:
    def __init__(self, path=None):
        self.path = path or os.environ.get('CREATORONE_CAST_DB') or DEFAULT_DB
        d = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(d, exist_ok=True)
        self._lock = threading.RLock()
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript(SCHEMA)
        self.seed()

    # ---------------- seeding ----------------
    def seed(self):
        with self._lock:
            slots, problems = S.parse()
            if problems:
                raise RuntimeError('cast source did not parse cleanly: %s' % '; '.join(problems))
            src_sha = S.source_sha256()
            have = {r[0]: r[1] for r in self.db.execute('SELECT id, supplied_sha256 FROM avatars')}
            if have and set(have) != set(slots):
                raise RuntimeError('refusing to seed: stored IDs differ from the source IDs (no renumbering, merging or deleting)')
            n_new = 0
            for sid, slot in slots.items():
                doc = P.build_profile(slot, src_sha)
                if sid in have:
                    old = json.loads(self.db.execute('SELECT doc FROM avatars WHERE id=?', (sid,)).fetchone()[0])
                    if have[sid] != doc['supplied_sha256'] and old['profile_status'] != 'complete' and slot['profile_status'] == 'complete':
                        # Jamee supplied a reserved slot's profile later: fill it in, keep everything else entered so far.
                        for k, v in old['to_fill'].items():
                            if k in doc['to_fill'] and v.get('value'):
                                doc['to_fill'][k] = v
                        doc['wardrobe_variations'] = old.get('wardrobe_variations', [])
                        doc['earlier_director_entries'] = {k: v for k, v in old['to_fill'].items() if k not in doc['to_fill'] and v.get('value')}
                        self.db.execute('UPDATE avatars SET doc=?, supplied_sha256=?, updated_at=? WHERE id=?',
                                        (json.dumps(doc, ensure_ascii=False), doc['supplied_sha256'], now(), sid))
                        self._audit('system', 'slot_supplied_from_source', {'id': sid})
                        continue
                    if have[sid] != doc['supplied_sha256']:
                        # Source text changed for an existing avatar: keep the stored identity and record the conflict.
                        self._audit('system', 'source_conflict', {'id': sid, 'stored': have[sid], 'source': doc['supplied_sha256']})
                    continue
                self.db.execute('INSERT INTO avatars VALUES (?,?,?,?,?)',
                                (sid, slot['number'], json.dumps(doc, ensure_ascii=False), doc['supplied_sha256'], now()))
                n_new += 1
            if n_new:
                self.db.execute("INSERT OR REPLACE INTO meta VALUES ('source_sha256', ?)", (src_sha,))
                self._audit('system', 'seed', {'created': n_new, 'source_sha256': src_sha})
            self.db.commit()

    def _audit(self, actor, action, doc):
        self.db.execute('INSERT INTO audit (at, actor, action, doc) VALUES (?,?,?,?)',
                        (now(), actor, action, json.dumps(doc, ensure_ascii=False)))

    # ---------------- avatars ----------------
    def avatar(self, sid):
        r = self.db.execute('SELECT doc FROM avatars WHERE id=?', (sid,)).fetchone()
        if not r:
            return None
        doc = json.loads(r[0])
        doc['continuity_references'] = self.refs(sid)
        doc['production_history'] = self.history(sid)
        return doc

    def avatars(self):
        docs = {}
        for sid, d in self.db.execute('SELECT id, doc FROM avatars ORDER BY number'):
            docs[sid] = json.loads(d)
        refs = {}
        for r in self.db.execute('SELECT avatar_id, ref_id, kind, variation, sha256, approved FROM refs'):
            refs.setdefault(r[0], []).append({'ref_id': r[1], 'kind': r[2], 'variation': r[3], 'sha256': r[4], 'approved': bool(r[5])})
        hist = {}
        for pid, cid, aid, st in self.db.execute('SELECT production_id, character_id, avatar_id, status FROM assignments'):
            hist.setdefault(aid, []).append({'production_id': pid, 'character_id': cid, 'status': st})
        for sid, d in docs.items():
            d['continuity_references'] = refs.get(sid, [])
            d['production_history'] = hist.get(sid, [])
        return docs

    def _save_avatar(self, doc, actor, action, detail):
        if P.supplied_sha256(doc['supplied']) != doc['supplied_sha256']:
            raise ValueError('supplied fields are read-only')
        stored = self.db.execute('SELECT supplied_sha256 FROM avatars WHERE id=?', (doc['id'],)).fetchone()
        if not stored or stored[0] != doc['supplied_sha256']:
            raise ValueError('supplied fields are read-only')
        keep = {k: v for k, v in doc.items() if k not in ('continuity_references', 'production_history')}
        self.db.execute('UPDATE avatars SET doc=?, updated_at=? WHERE id=?', (json.dumps(keep, ensure_ascii=False), now(), doc['id']))
        self._audit(actor, action, detail)
        self.db.commit()

    def fill_field(self, sid, field, value, actor, source='director_entered'):
        """Fill one of the to_fill fields (never a supplied field)."""
        with self._lock:
            doc = self.avatar(sid)
            if not doc:
                raise KeyError(sid)
            if field not in doc['to_fill']:
                raise ValueError('%s is not a fillable field (supplied fields are read-only)' % field)
            if value in (None, ''):
                raise ValueError('empty value')
            doc['to_fill'][field].update(value=value, status='filled', source=source, entered_by=actor, at=now())
            if doc['profile_status'] == 'incomplete':
                ok, _ = P.castable(doc)
                if ok:
                    doc['profile_status'] = 'completed_by_director'
            self.db.execute('INSERT INTO field_history (avatar_id, field, value, source, entered_by, at) VALUES (?,?,?,?,?,?)',
                            (sid, field, json.dumps(value, ensure_ascii=False), source, actor, now()))
            self._save_avatar(doc, actor, 'fill_field', {'id': sid, 'field': field, 'source': source})
            return self.avatar(sid)

    def add_variation(self, sid, variation, actor):
        from . import safeguards as G
        with self._lock:
            doc = self.avatar(sid)
            v = G.check_variation(doc, variation)
            if v['verdict'] != 'PASS':
                raise ValueError('; '.join(v['reasons']))
            variation = dict(variation, id=variation.get('id') or 'VAR-' + uuid.uuid4().hex[:8], added_by=actor, at=now())
            doc['wardrobe_variations'].append(variation)
            self._save_avatar(doc, actor, 'add_variation', {'id': sid, 'variation': variation['id']})
            return variation

    # ---------------- references (identity store) ----------------
    def add_ref(self, sid, path, kind, actor, variation=None, approved=False, features=None):
        if kind not in ('face', 'body', 'voice', 'wardrobe'):
            raise ValueError('kind must be face, body, voice or wardrobe')
        if not os.path.isfile(path):
            raise FileNotFoundError(path)
        with self._lock:
            if not self.db.execute('SELECT 1 FROM avatars WHERE id=?', (sid,)).fetchone():
                raise KeyError(sid)
            sha = sha256_file(path)
            rid = 'REF-' + sha[:12]
            self.db.execute('INSERT OR IGNORE INTO refs VALUES (?,?,?,?,?,?,?,?,?,?)',
                            (rid, sid, kind, variation, os.path.abspath(path), sha, 1 if approved else 0,
                             actor if approved else None, json.dumps(features) if features is not None else None, now()))
            self._audit(actor, 'add_ref', {'id': sid, 'ref_id': rid, 'kind': kind, 'approved': approved})
            self.db.commit()
            return rid

    def approve_ref(self, rid, actor):
        with self._lock:
            self.db.execute('UPDATE refs SET approved=1, approved_by=? WHERE ref_id=?', (actor, rid))
            self._audit(actor, 'approve_ref', {'ref_id': rid})
            self.db.commit()

    def set_ref_features(self, rid, features):
        with self._lock:
            self.db.execute('UPDATE refs SET features=? WHERE ref_id=?', (json.dumps(features), rid))
            self.db.commit()

    def refs(self, sid, approved_only=False, kind=None):
        q = 'SELECT ref_id, kind, variation, path, sha256, approved, approved_by, features FROM refs WHERE avatar_id=?'
        out = []
        for r in self.db.execute(q, (sid,)):
            if approved_only and not r[5]:
                continue
            if kind and r[1] != kind:
                continue
            out.append({'ref_id': r[0], 'kind': r[1], 'variation': r[2], 'path': r[3], 'sha256': r[4],
                        'approved': bool(r[5]), 'approved_by': r[6], 'features': json.loads(r[7]) if r[7] else None})
        return out

    def verify_ref_files(self, sid):
        """Pinned references: a file that changed on disk no longer counts."""
        bad = []
        for r in self.refs(sid):
            if not os.path.isfile(r['path']) or sha256_file(r['path']) != r['sha256']:
                bad.append(r['ref_id'])
        return bad

    # ---------------- productions ----------------
    def save_production(self, doc, actor):
        with self._lock:
            doc['updated_at'] = now()
            exists = self.db.execute('SELECT 1 FROM productions WHERE id=?', (doc['id'],)).fetchone()
            if exists:
                self.db.execute('UPDATE productions SET doc=?, updated_at=? WHERE id=?', (json.dumps(doc, ensure_ascii=False), now(), doc['id']))
            else:
                self.db.execute('INSERT INTO productions VALUES (?,?,?,?)', (doc['id'], json.dumps(doc, ensure_ascii=False), now(), now()))
            self._audit(actor, 'save_production', {'id': doc['id'], 'step': doc.get('workflow', {}).get('current_step')})
            self.db.commit()
            return doc

    def production(self, pid):
        r = self.db.execute('SELECT doc FROM productions WHERE id=?', (pid,)).fetchone()
        return json.loads(r[0]) if r else None

    def productions(self):
        return [json.loads(r[0]) for r in self.db.execute('SELECT doc FROM productions ORDER BY created_at')]

    def set_assignment(self, pid, cid, aid, status, doc, actor):
        with self._lock:
            self.db.execute('INSERT OR REPLACE INTO assignments VALUES (?,?,?,?,?,?)',
                            (pid, cid, aid, status, json.dumps(doc, ensure_ascii=False), now()))
            self._audit(actor, 'assignment', {'production_id': pid, 'character_id': cid, 'avatar_id': aid, 'status': status})
            self.db.commit()

    def clear_assignment(self, pid, cid, actor):
        with self._lock:
            self.db.execute('DELETE FROM assignments WHERE production_id=? AND character_id=?', (pid, cid))
            self._audit(actor, 'release_assignment', {'production_id': pid, 'character_id': cid})
            self.db.commit()

    def assignments(self, pid):
        return [dict(json.loads(r[4]), production_id=r[0], character_id=r[1], avatar_id=r[2], status=r[3])
                for r in self.db.execute('SELECT * FROM assignments WHERE production_id=?', (pid,))]

    def history(self, sid):
        out = []
        for pid, cid, st, d in self.db.execute('SELECT production_id, character_id, status, doc FROM assignments WHERE avatar_id=?', (sid,)):
            dd = json.loads(d)
            out.append({'production_id': pid, 'production_title': dd.get('production_title'), 'character_id': cid,
                        'character_name': dd.get('character_name'), 'status': st})
        return out

    # ---------------- checks ----------------
    def save_check(self, pid, aid, shot_id, kind, verdict, doc):
        cid = 'CHK-' + uuid.uuid4().hex[:10]
        with self._lock:
            self.db.execute('INSERT INTO checks VALUES (?,?,?,?,?,?,?,?)',
                            (cid, pid, aid, shot_id, kind, verdict, json.dumps(doc, ensure_ascii=False), now()))
            self.db.commit()
        return cid

    def checks(self, pid=None, aid=None):
        q, a = 'SELECT id, production_id, avatar_id, shot_id, kind, verdict, doc, at FROM checks WHERE 1=1', []
        if pid:
            q += ' AND production_id=?'; a.append(pid)
        if aid:
            q += ' AND avatar_id=?'; a.append(aid)
        return [{'id': r[0], 'production_id': r[1], 'avatar_id': r[2], 'shot_id': r[3], 'kind': r[4], 'verdict': r[5],
                 'detail': json.loads(r[6]), 'at': r[7]} for r in self.db.execute(q + ' ORDER BY at', a)]

    # ---------------- legacy ----------------
    def save_legacy(self, rid, doc, note):
        with self._lock:
            self.db.execute('INSERT OR REPLACE INTO legacy_records VALUES (?,?,?)', (rid, json.dumps(doc, ensure_ascii=False), note))
            self.db.commit()

    def legacy(self):
        return [{'id': r[0], 'doc': json.loads(r[1]), 'note': r[2]} for r in self.db.execute('SELECT * FROM legacy_records ORDER BY id')]

    def audit_log(self, limit=200):
        return [{'at': r[0], 'actor': r[1], 'action': r[2], 'detail': json.loads(r[3])}
                for r in self.db.execute('SELECT at, actor, action, doc FROM audit ORDER BY id DESC LIMIT ?', (limit,))]
