"""VideoAgent quality-control stage for long-form projects.

Runs on the rendered files and reports, per shot cut, per segment join and per segment:
  technical match (size, fps, length), lighting / colour / look jumps across same-scene cuts,
  motion jumps, scene look drift (environment, costume, lighting), loudness, character identity
  and voice (through CreatorOne identity_protection when CREATORONE_IDENTITY_DIR is set).
Results are cached by file hash, so after one segment is replaced only its own cuts and joins are re-measured.

If Jamee's own VideoAgent QC is available, set CREATORONE_VIDEOAGENT_QC_CMD="... {project} {report}"; it runs
after these checks and its JSON {"status": ..., "issues": [...]} is merged into the report.
"""
import json
import os
import shlex
import subprocess
import time

from . import continuity, media, pipeline


def _cached(proj, key, fn):
    c = proj.data.setdefault('qc_cache', {})
    if key not in c:
        c[key] = fn()
    return c[key]


def run(proj, identity=True, voice=True, external=True):
    t0 = time.time()
    issues, cuts, joins, segs = [], [], [], []
    sp = proj.spec
    measured = {'cuts': 0, 'joins': 0}
    # same-scene cuts inside segments (shot to shot)
    for seg in proj.segments:
        shots = seg['shots']
        for a, b in zip(shots, shots[1:]):
            if a.get('scene_id') != b.get('scene_id'):
                continue
            ta, tb = proj.current_take(a), proj.current_take(b)
            key = 'cut|%s|%s' % (ta['sha256'], tb['sha256'])
            if key not in proj.data.get('qc_cache', {}):
                measured['cuts'] += 1
            m = _cached(proj, key, lambda: continuity.boundary(proj.abspath(ta['path']), proj.abspath(tb['path']), True))
            cuts.append(dict(m, between=[a['id'], b['id']]))
            if m['status'] != 'PASS':
                issues.append({'where': '%s -> %s' % (a['id'], b['id']), 'problems': m['problems']})
    # segment joins
    for s1, s2 in zip(proj.segments, proj.segments[1:]):
        r1, r2 = pipeline.current_render(s1), pipeline.current_render(s2)
        same = s1['shots'][-1].get('scene_id') == s2['shots'][0].get('scene_id')
        key = 'join|%s|%s' % (r1['sha256'], r2['sha256'])
        if key not in proj.data.get('qc_cache', {}):
            measured['joins'] += 1
        m = _cached(proj, key, lambda: continuity.boundary(proj.abspath(r1['path']), proj.abspath(r2['path']), same))
        joins.append(dict(m, between=[s1['id'], s2['id']]))
        if m['status'] != 'PASS':
            issues.append({'where': 'join %s -> %s' % (s1['id'], s2['id']), 'problems': m['problems']})
    # per segment: technical, loudness, scene drift, identity, voice
    bible = proj.data['bible']
    scene_first = {}
    for seg in proj.segments:
        r = pipeline.current_render(seg)
        path = proj.abspath(r['path'])
        secs = sum(sh['seconds'] for sh in seg['shots'])
        tech = _cached(proj, 'tech|' + r['sha256'], lambda: {k: v for k, v in continuity.technical(path, sp, secs).items() if k != 'probe'})
        lufs = _cached(proj, 'lufs|' + r['sha256'], lambda: media.loudness(path))
        entry = {'segment': seg['id'], 'version': seg['version'], 'technical': tech, 'loudness_lufs': lufs}
        if tech['status'] != 'PASS':
            issues.append({'where': seg['id'], 'problems': tech['problems']})
        if lufs is None or abs(lufs - sp['loudness_lufs']) > continuity.TH['loudness_lu']:
            issues.append({'where': seg['id'], 'problems': ['loudness %s LUFS, target %s' % (lufs, sp['loudness_lufs'])]})
        drift = []
        for sh in seg['shots']:
            t = proj.current_take(sh)
            lk = _cached(proj, 'look|' + t['sha256'], lambda: continuity.look(media.frame_at(proj.abspath(t['path']), sh['seconds'] / 2)))
            first = scene_first.setdefault(sh.get('scene_id'), (sh['id'], lk))
            d = sum(abs(x - y) for x, y in zip(lk['mean_rgb'], first[1]['mean_rgb'])) / 3
            if d > continuity.TH['scene_drift']:
                drift.append({'shot': sh['id'], 'drift': round(d, 4), 'vs': first[0]})
        entry['scene_drift_flags'] = drift
        for d in drift:
            issues.append({'where': d['shot'], 'problems': ['scene look drift %.3f vs %s (environment / costume / lighting)' % (d['drift'], d['vs'])]})
        if identity:
            ids = {}
            for cid in sorted({c for sh in seg['shots'] for c in sh.get('characters', [])}):
                prof = bible['characters'].get(cid, {}).get('identity_profile')
                if prof:
                    ids[cid] = _cached(proj, 'id|%s|%s' % (r['sha256'], cid),
                                       lambda: continuity.identity_check(path, proj.abspath(prof)))
                    if ids[cid]['status'] != 'PASS':
                        # FLAG / FAIL / UNVERIFIED all go to review: an unconfirmed identity is never passed silently
                        issues.append({'where': seg['id'], 'problems': ['%s identity %s (min %s, threshold %s)' % (
                            cid, ids[cid]['status'], ids[cid].get('identity_min'), ids[cid].get('threshold'))]})
            entry['identity'] = ids
        if voice:
            vs = {}
            for sh in seg['shots']:
                if len(sh.get('speaking', [])) != 1:
                    continue
                cid = sh['speaking'][0]
                ref = bible['characters'].get(cid, {}).get('voice_ref')
                if not ref or cid in vs:
                    continue
                t = proj.current_take(sh)
                th = bible['characters'][cid].get('voice_threshold')
                vs[cid] = dict(_cached(proj, 'voice|%s|%s' % (t['sha256'], cid),
                                       lambda: continuity.voice_check(proj.abspath(t['path']), proj.abspath(ref), th)), shot=sh['id'])
                if vs[cid]['status'] not in ('PASS', 'UNVERIFIED'):
                    issues.append({'where': sh['id'], 'problems': ['%s voice similarity %s below %s' % (cid, vs[cid].get('similarity'), vs[cid].get('threshold'))]})
            entry['voice'] = vs
        segs.append(entry)
    report = {'status': 'PASS' if not issues else 'FLAG', 'issues': issues, 'segments': segs,
              'cuts_checked': len(cuts), 'joins_checked': len(joins), 'newly_measured': measured,
              'joins': joins, 'seconds': round(time.time() - t0, 1), 'thresholds': continuity.TH}
    cmd = os.environ.get('CREATORONE_VIDEOAGENT_QC_CMD')
    if external and cmd:
        rp = os.path.join(proj.root, 'exports', 'videoagent_qc.json')
        subprocess.run([a.format(project=proj.path, report=rp) for a in shlex.split(cmd)], check=True, timeout=6 * 3600)
        ext = json.load(open(rp))
        report['videoagent'] = ext
        if ext.get('status') not in (None, 'PASS'):
            report['status'] = 'FLAG'
            report['issues'] += ext.get('issues', [])
    else:
        report['videoagent'] = 'not configured (CREATORONE_VIDEOAGENT_QC_CMD)'
    proj.save()
    return report
