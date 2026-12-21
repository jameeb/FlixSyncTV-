"""Framework-free API for the master cast. Used by the standalone self-hosted server (server.py) and by the
FlixSyncTV FastAPI router (routes/avatar_cast_routes.py), so both expose exactly the same behaviour.

Access: every call needs a token (header X-Cast-Token). Tokens come from env CREATORONE_CAST_TOKENS as
"token:role,token:role". Roles: read (view and search), system (production systems: packets, checks,
references), director (everything, including casting approval and filling profiles).
"""
import os
import re

from . import casting as C
from . import integrations as X
from . import profile as P
from . import safeguards as G
from . import workflow as W
from .store import CastStore

PREFIX = '/api/avatar-cast'
RANK = {'read': 0, 'system': 1, 'director': 2}


def load_tokens(spec=None):
    spec = spec if spec is not None else os.environ.get('CREATORONE_CAST_TOKENS', '')
    out = {}
    for part in spec.split(','):
        if ':' in part:
            t, r = part.rsplit(':', 1)
            if t.strip() and r.strip() in RANK:
                out[t.strip()] = r.strip()
    return out


def summary(d):
    sup = d['supplied']
    return {'id': d['id'], 'number': d['number'], 'stage_name': P.display_name(d), 'category': d['category'],
            'category_label': d['category_label'], 'age_category': d['age_category'], 'is_minor': d['is_minor'],
            'gender_presentation': d['gender_presentation'], 'profile_status': d['profile_status'],
            'profile': sup.get('profile') or (d['to_fill'].get('profile') or {}).get('value'),
            'height': sup.get('height') or (d['to_fill'].get('height') or {}).get('value'),
            'backstory': sup.get('backstory') or (d['to_fill'].get('backstory') or {}).get('value'),
            'filled': sum(1 for v in d['to_fill'].values() if v.get('value')), 'to_fill': len(d['to_fill']),
            'references': len(d.get('continuity_references') or []),
            'productions': len(d.get('production_history') or []),
            'castable': P.castable(d)[0]}


class ApiError(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status, self.msg = status, msg


class CastAPI:
    def __init__(self, store=None, tokens=None, ref_root=None):
        self.store = store or CastStore()
        self.tokens = load_tokens() if tokens is None else tokens
        # Reference files must live under this folder on the server (no reading arbitrary paths).
        self.ref_root = os.path.realpath(ref_root or os.environ.get('CREATORONE_CAST_REF_ROOT')
                                         or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'references'))

    def role_for(self, token):
        return self.tokens.get(token or '')

    def handle(self, method, path, query=None, body=None, token=None):
        """Returns (status, payload)."""
        query, body = query or {}, body or {}
        if not path.startswith(PREFIX):
            return 404, {'error': 'not found'}
        p = path[len(PREFIX):].rstrip('/') or '/'
        if p == '/health':
            return 200, {'ok': True, 'avatars': len(self.store.avatars())}
        role = self.role_for(token)
        if not role:
            return 401, {'error': 'missing or unknown X-Cast-Token'}
        try:
            return 200, self._route(method, p, query, body, role)
        except ApiError as e:
            return e.status, {'error': e.msg}
        except W.WorkflowError as e:
            return 409, {'error': str(e)}
        except (ValueError, FileNotFoundError) as e:
            return 400, {'error': str(e)}
        except KeyError as e:
            return 404, {'error': 'not found: %s' % e}

    @staticmethod
    def _need(role, want):
        if RANK[role] < RANK[want]:
            raise ApiError(403, 'needs %s access' % want)

    def _route(self, m, p, q, b, role):
        st = self.store
        actor = 'token:%s' % role
        seg = p.strip('/').split('/')
        if m == 'GET' and p == '/summary':
            av = st.avatars()
            cats = {}
            for d in av.values():
                c = cats.setdefault(d['category'], {'label': d['category_label'], 'slots': 0, 'complete': 0, 'incomplete': 0,
                                                    'first': d['id'], 'last': d['id']})
                c['slots'] += 1
                c['complete' if d['profile_status'] != 'incomplete' else 'incomplete'] += 1
                c['last'] = d['id']
            return {'total': len(av), 'categories': cats, 'productions': len(st.productions()),
                    'legacy_records': len(st.legacy())}
        if m == 'GET' and p == '/avatars':
            av = st.avatars().values()
            text = (q.get('q') or '').strip().lower()
            out = []
            for d in av:
                if q.get('category') and d['category'] != q['category']:
                    continue
                if q.get('age_category') and d['age_category'] != q['age_category']:
                    continue
                if q.get('status') and (d['profile_status'] == 'incomplete') != (q['status'] == 'incomplete'):
                    continue
                s = summary(d)
                if text and text not in (s['id'] + ' ' + (s['stage_name'] or '') + ' ' + (s['profile'] or '') + ' ' + (s['backstory'] or '')).lower():
                    continue
                if q.get('available') == '1':
                    s['in_productions'] = [h['production_title'] for h in d.get('production_history', []) if h['status'] in ('approved', 'locked')]
                out.append(s)
            return {'count': len(out), 'avatars': out}
        if m == 'GET' and len(seg) == 2 and seg[0] == 'avatars':
            d = st.avatar(seg[1])
            if not d:
                raise KeyError(seg[1])
            d['summary'] = summary(d)
            d['checks'] = st.checks(aid=seg[1])[-50:]
            for r in d['continuity_references']:
                r.pop('features', None)
            return d
        if m == 'POST' and len(seg) == 3 and seg[0] == 'avatars' and seg[2] == 'fields':
            self._need(role, 'director')
            return st.fill_field(seg[1], b['field'], b['value'], actor)
        if m == 'POST' and len(seg) == 3 and seg[0] == 'avatars' and seg[2] == 'variations':
            self._need(role, 'director')
            return st.add_variation(seg[1], b, actor)
        if m == 'POST' and len(seg) == 3 and seg[0] == 'avatars' and seg[2] == 'references':
            self._need(role, 'system')
            approved = bool(b.get('approved')) and role == 'director'
            rp = os.path.realpath(b['path'])
            if not rp.startswith(self.ref_root + os.sep):
                raise ApiError(400, 'reference files must be inside %s' % self.ref_root)
            return {'ref_id': st.add_ref(seg[1], b['path'], b['kind'], actor, b.get('variation'), approved)}
        if m == 'POST' and len(seg) == 3 and seg[0] == 'references' and seg[2] == 'approve':
            self._need(role, 'director')
            st.approve_ref(seg[1], actor)
            return {'ok': True}
        if m == 'GET' and p == '/compare':
            ids = [i for i in re.split(r'[,\s]+', q.get('ids', '')) if i]
            if len(ids) < 2:
                raise ValueError('give 2 or more ids')
            return {'rows': C.compare(st.avatars(), ids)}
        if m == 'POST' and p == '/recommend':
            ch = b.get('character') or {}
            if ch.get('age') is not None:
                ch['age_category'] = G.age_category_for_age(ch['age'])
            return C.recommend(st.avatars(), ch, top=int(b.get('top', 5)), include_rejected=bool(b.get('include_rejected')))
        if m == 'POST' and p == '/check-casting':
            d = st.avatar(b['avatar_id'])
            return G.check_casting(d, b.get('character') or {})
        if m == 'POST' and p == '/packets/verify':
            return W.verify_packet(st, b['packet'])
        if m == 'GET' and p == '/legacy':
            return {'records': st.legacy()}
        if m == 'GET' and p == '/audit':
            self._need(role, 'director')
            return {'audit': st.audit_log(int(q.get('limit', 200)))}
        if p == '/productions' and m == 'GET':
            return {'productions': [{'id': x['id'], 'title': x['title'], 'type': x['type'], 'genre': x.get('genre'),
                                     'step': x['workflow']['current_step']} for x in st.productions()]}
        if p == '/productions' and m == 'POST':
            self._need(role, 'director')
            return W.create(st, b['title'], b.get('type', 'film'), b.get('genre'), actor)
        if seg[0] == 'productions' and len(seg) >= 2:
            pid = seg[1]
            if not st.production(pid):
                raise KeyError(pid)
            act = seg[2] if len(seg) > 2 else None
            if m == 'GET' and act is None:
                prod = st.production(pid)
                prod['assignments'] = st.assignments(pid)
                prod['checks'] = st.checks(pid)
                return prod
            if m == 'GET' and act == 'bible':
                return W.bible(st, pid)
            if m == 'GET' and act == 'credits':
                return X.catalog_credits(st.production(pid), st.assignments(pid), st.avatars())
            if m == 'GET' and act == 'sacarr':
                return X.sacarr_requirements(st.production(pid), st.assignments(pid), st.avatars())
            if m == 'POST':
                if act in ('identify', 'analyze', 'select', 'release', 'save'):
                    self._need(role, 'director')
                else:
                    self._need(role, 'system')
                if act == 'identify':
                    return W.identify(st, pid, b.get('script'), b.get('characters'), actor)
                if act == 'analyze':
                    return W.analyze(st, pid, b.get('overrides'), actor)
                if act == 'recommend':
                    return W.recommend(st, pid, int(b.get('top', 5)), actor)
                if act == 'select':
                    return W.select(st, pid, b['character_id'], b['avatar_id'], actor, bool(b.get('allow_multi_roles')))
                if act == 'release':
                    return W.release(st, pid, b['character_id'], actor)
                if act == 'references':
                    return W.attach_references(st, pid, actor)
                if act == 'profiles':
                    return W.assign_profiles(st, pid, actor)
                if act == 'packets':
                    prod, refused = W.packets(st, pid, b.get('shots') or [], actor)
                    return {'packets': list(prod['shots']), 'refused': refused}
                if act == 'magnus':
                    return {'results': W.magnus(st, pid, b.get('outputs') or [], actor)}
                if act == 'save':
                    return W.save_cast(st, pid, actor, bool(b.get('accept_flags')))
        raise ApiError(404, 'no route %s %s' % (m, p))
