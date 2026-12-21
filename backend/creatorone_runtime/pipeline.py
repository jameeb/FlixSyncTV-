"""Generate, join, replace and export long-form projects.

Rules:
- A segment is only re-made when one of its shots changed; every other segment file is reused as is.
- Final export joins the segment files without re-encoding (stream copy), so replacing one segment of a
  90-minute film costs that segment's generation + one join, not a full rebuild.
- Old takes and old segment versions are kept on disk and in the manifest (nothing is overwritten).
"""
import os
import time

from . import continuity, media, project as P

SECTION_TOL_FRAMES = 1


def _log(proj, event, **kw):
    proj.data.setdefault('log', []).append(dict(kw, event=event, at=P._now()))


def _take_path(proj, seg, shot, version):
    d = os.path.join(proj.root, 'shots', seg['id'])
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, '%s.v%d.mp4' % (shot['id'], version))


def _anchor(proj, take_path, which, name):
    out = os.path.join(proj.root, 'anchors', name + '.png')
    if not os.path.isfile(out):
        media.save_frame_png(take_path, 0.05 if which == 'last' else 0.0, out, from_end=(which == 'last'))
    return out


def generate_shot(proj, gen, seg, shot, fault=None, end_anchor=True):
    prev = proj.previous_shot(shot['id'])
    anchor, carry = None, {}
    if prev:
        ptake = proj.current_take(prev[1])
        if ptake:
            carry = ptake.get('carry', {})
            if prev[1].get('scene_id') == shot.get('scene_id'):
                anchor = _anchor(proj, proj.abspath(ptake['path']), 'last', '%s.v%d.last' % (prev[1]['id'], prev[1]['version']))
    end = None
    nxt = proj.next_shot(shot['id'])
    if end_anchor and nxt and proj.current_take(nxt[1]) and nxt[1].get('scene_id') == shot.get('scene_id'):
        nt = proj.current_take(nxt[1])
        end = _anchor(proj, proj.abspath(nt['path']), 'first', '%s.v%d.first' % (nxt[1]['id'], nxt[1]['version']))
    version = shot.get('version', 0) + 1
    out = _take_path(proj, seg, shot, version)
    pk = continuity.packet(proj, seg, shot, anchor, end, carry, fault)
    t0 = time.time()
    res = gen.generate(pk, out) or {}
    tech = continuity.technical(out, proj.spec, shot['seconds'])
    take = {'version': version, 'path': proj.rel(out), 'sha256': media.sha256(out), 'created': P._now(),
            'generator': gen.name, 'seconds_to_generate': round(time.time() - t0, 2),
            'carry': res.get('carry', {}), 'technical': {k: tech[k] for k in ('status', 'problems')}}
    if fault:
        take['test_fault'] = fault
    shot.setdefault('takes', []).append(take)
    shot['version'] = version
    seg['status'] = 'needs_render'
    return take


def generate(proj, gen, only_missing=True, progress=None):
    t0 = time.time()
    n = 0
    for seg, shot in proj.all_shots():
        if only_missing and proj.current_take(shot):
            continue
        generate_shot(proj, gen, seg, shot)
        n += 1
        if progress and n % 25 == 0:
            progress(n)
            proj.save()
    _log(proj, 'generate', shots=n, seconds=round(time.time() - t0, 1))
    proj.save()
    return {'shots_generated': n, 'seconds': round(time.time() - t0, 1)}


def _matches_spec(info, spec):
    v, a = info.get('video'), info.get('audio')
    return bool(v and a and v['codec'] == 'h264' and v['pix_fmt'] == 'yuv420p' and
                (v['width'], v['height']) == (spec['width'], spec['height']) and abs(v['fps'] - spec['fps']) < 0.01 and
                a['codec'] == 'aac' and a['sample_rate'] == spec['sample_rate'] and a['channels'] == spec['channels'])


def _normalise_shot(proj, path, seconds):
    """Bring a take that a generator delivered in another size/rate/codec to the project spec."""
    sp = proj.spec
    out = os.path.splitext(path)[0] + '.norm.mp4'
    if os.path.isfile(out):
        return out
    vf = ('scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,fps=%d,format=yuv420p'
          % (sp['width'], sp['height'], sp['width'], sp['height'], sp['fps']))
    media.run([media.FFMPEG, '-v', 'error', '-y', '-i', path, '-vf', vf, '-af',
               'aresample=%d,aformat=channel_layouts=stereo,apad' % sp['sample_rate'], '-t', '%.6f' % seconds,
               '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '18', '-c:a', 'aac', '-b:a', '192k', out])
    return out


def render_segment(proj, seg):
    """Join a segment's current takes into one file at the project spec (H.264 + AAC, loudness-normalised)."""
    sp = proj.spec
    t0 = time.time()
    lines, normalised = [], 0
    for sh in seg['shots']:
        take = proj.current_take(sh)
        if not take:
            raise RuntimeError('%s has no take yet; generate it first' % sh['id'])
        path = proj.abspath(take['path'])
        if not _matches_spec(media.probe(path), sp):
            path = _normalise_shot(proj, path, sh['seconds'])
            normalised += 1
        lines.append("file '%s'\nduration %.6f\n" % (path.replace("'", "'\\''"), sh['seconds']))
    version = seg.get('version', 0) + 1
    lst = os.path.join(proj.root, 'segments', '%s.v%d.list' % (seg['id'], version))
    with open(lst, 'w') as f:
        f.write('ffconcat version 1.0\n' + ''.join(lines))
    out = os.path.join(proj.root, 'segments', '%s.v%d.mp4' % (seg['id'], version))
    secs = sum(sh['seconds'] for sh in seg['shots'])
    frames = int(round(secs * sp['fps']))
    af = ('loudnorm=I=%.1f:TP=%.1f:LRA=11,aresample=%d,aformat=channel_layouts=stereo,apad=whole_dur=%.6f'
          % (sp['loudness_lufs'], sp['true_peak'], sp['sample_rate'], secs))
    media.run([media.FFMPEG, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst,
               '-vf', 'fps=%d,format=yuv420p' % sp['fps'], '-af', af,
               '-frames:v', str(frames), '-t', '%.6f' % secs,
               '-c:v', sp['video_codec'], '-preset', sp['x264_preset'], '-crf', str(sp['crf']),
               '-g', str(sp['fps'] * 2), '-pix_fmt', 'yuv420p', '-video_track_timescale', str(sp['fps'] * 1000),
               '-c:a', 'aac', '-b:a', sp['audio_bitrate'], '-ar', str(sp['sample_rate']), '-ac', str(sp['channels']),
               '-movflags', '+faststart', out], timeout=6 * 3600)
    info = media.probe(out)
    r = {'version': version, 'path': proj.rel(out), 'sha256': media.sha256(out), 'created': P._now(),
         'takes': {sh['id']: sh['version'] for sh in seg['shots']}, 'seconds_to_render': round(time.time() - t0, 2),
         'duration': info['duration'], 'frames': info['video']['frames'], 'expected_frames': frames,
         'shots_normalised': normalised}
    seg.setdefault('renders', []).append(r)
    seg['version'] = version
    seg['status'] = 'rendered'
    return r


def current_render(seg):
    for r in seg.get('renders', []):
        if r['version'] == seg.get('version'):
            return r
    return None


def segment_is_stale(proj, seg):
    r = current_render(seg)
    return (not r) or r['takes'] != {sh['id']: sh['version'] for sh in seg['shots']}


def render_all(proj, workers=None):
    """Re-make only the segments whose shots changed. Segments render in parallel (each is independent)."""
    from concurrent.futures import ThreadPoolExecutor
    t0 = time.time()
    todo = [seg for seg in proj.segments if segment_is_stale(proj, seg)]
    workers = workers or min(4, os.cpu_count() or 1)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(lambda sg: render_segment(proj, sg), todo))
    done = [s['id'] for s in todo]
    _log(proj, 'render', segments=done, seconds=round(time.time() - t0, 1))
    proj.save()
    return {'segments_rendered': done, 'seconds': round(time.time() - t0, 1)}


def _chapters(proj):
    lines, t = [';FFMETADATA1', 'title=%s' % proj.data['title']], 0.0
    for seg in proj.segments:
        d = sum(sh['seconds'] for sh in seg['shots'])
        lines += ['[CHAPTER]', 'TIMEBASE=1/1000', 'START=%d' % round(t * 1000), 'END=%d' % round((t + d) * 1000),
                  'title=%s %s' % (seg['id'], seg.get('title', '').replace('=', '-'))]
        t += d
    return '\n'.join(lines) + '\n'


def export(proj, name=None, full_decode=True):
    """Join every segment file (stream copy) into the finished episode/film, then verify it."""
    from . import presets
    stale = [s['id'] for s in proj.segments if segment_is_stale(proj, s)]
    if stale:
        raise RuntimeError('Segments need rendering first: %s' % ', '.join(stale))
    t0 = time.time()
    sp = proj.spec
    n = len(proj.data.get('exports', [])) + 1
    base = name or '%s.export%d' % (''.join(c if c.isalnum() else '_' for c in proj.data['title']).strip('_'), n)
    exp_dir = os.path.join(proj.root, 'exports')
    lst = os.path.join(exp_dir, base + '.list')
    with open(lst, 'w') as f:
        f.write('ffconcat version 1.0\n')
        for seg in proj.segments:
            f.write("file '%s'\n" % proj.abspath(current_render(seg)['path']).replace("'", "'\\''"))
    meta = os.path.join(exp_dir, base + '.chapters.txt')
    with open(meta, 'w') as f:
        f.write(_chapters(proj))
    out = os.path.join(exp_dir, base + '.mp4')
    media.run([media.FFMPEG, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-i', meta,
               '-map', '0', '-map_metadata', '1', '-map_chapters', '1', '-c', 'copy', '-movflags', '+faststart', out],
               timeout=6 * 3600)
    join_s = time.time() - t0
    rep = verify_export(proj, out, full_decode=full_decode)
    rep.update({'export': proj.rel(out), 'join_seconds': round(join_s, 2),
                'segment_versions': {s['id']: s['version'] for s in proj.segments},
                'format_label': presets.FORMATS[proj.data['format']]['label']})
    proj.data.setdefault('exports', []).append({k: rep[k] for k in (
        'export', 'created', 'status', 'duration', 'target_seconds', 'video_frames', 'expected_frames',
        'av_drift_seconds', 'join_seconds', 'segment_versions')})
    _log(proj, 'export', path=proj.rel(out), status=rep['status'])
    proj.save()
    return rep


def verify_export(proj, path, full_decode=True):
    from . import presets
    sp = proj.spec
    info = media.probe(path)
    v, a = info['video'], info['audio']
    expected_frames = sum(int(round(sh['seconds'] * sp['fps'])) for _, sh in proj.all_shots())
    tgt = proj.data['target_seconds']
    tol = presets.FORMATS[proj.data['format']]['tolerance_seconds']
    problems = []
    if v['frames'] is not None and abs(v['frames'] - expected_frames) > SECTION_TOL_FRAMES * len(proj.segments):
        problems.append('video has %d frames, planned %d' % (v['frames'], expected_frames))
    if abs(info['duration'] - tgt) > tol:
        problems.append('runtime %.1fs is outside %s +/- %ss' % (info['duration'], tgt, tol))
    drift = abs(a['duration'] - v['duration'])
    if drift > 0.1:
        problems.append('audio and video lengths differ by %.3fs' % drift)
    decode = None
    if full_decode:
        t0 = time.time()
        p = media.run([media.FFMPEG, '-v', 'error', '-xerror', '-i', path, '-f', 'null', '-'], timeout=6 * 3600)
        decode = {'errors': len([l for l in p.stderr.splitlines() if l.strip()]), 'seconds': round(time.time() - t0, 1)}
        if decode['errors']:
            problems.append('%d decode errors' % decode['errors'])
    import subprocess, json as _j
    ch = _j.loads(subprocess.run([media.FFPROBE, '-v', 'error', '-show_chapters', '-of', 'json', path],
                                 capture_output=True, text=True).stdout or '{}').get('chapters', [])
    if len(ch) != len(proj.segments):
        problems.append('%d chapters, %d segments' % (len(ch), len(proj.segments)))
    return {'created': P._now(), 'status': 'PASS' if not problems else 'FAIL', 'problems': problems,
            'duration': round(info['duration'], 3), 'video_duration': round(v['duration'], 3),
            'audio_duration': round(a['duration'], 3), 'av_drift_seconds': round(drift, 4),
            'target_seconds': tgt, 'tolerance_seconds': tol, 'video_frames': v['frames'],
            'expected_frames': expected_frames, 'chapters': len(ch), 'size_bytes': info['size'],
            'video': v, 'audio': a, 'full_decode': decode}


def regenerate_segment(proj, gen, seg_id, shot_ids=None, fault=None):
    """Redo one segment (or some of its shots) without touching any other segment, then re-render it."""
    seg = proj.segment(seg_id)
    t0 = time.time()
    targets = [sh for sh in seg['shots'] if not shot_ids or sh['id'] in shot_ids]
    for sh in targets:
        generate_shot(proj, gen, seg, sh, fault=fault)
    gen_s = time.time() - t0
    r = render_segment(proj, seg)
    _log(proj, 'regenerate_segment', segment=seg['id'], shots=[s['id'] for s in targets],
         seconds=round(time.time() - t0, 1), test_fault=fault)
    proj.save()
    return {'segment': seg['id'], 'shots': len(targets), 'generate_seconds': round(gen_s, 2),
            'render_seconds': r['seconds_to_render'], 'version': seg['version']}


def replace_segment_file(proj, seg_id, path):
    """Use an edited file for a segment (e.g. re-cut in Cinema Studios). It becomes the segment's next version."""
    seg = proj.segment(seg_id)
    sp = proj.spec
    secs = sum(sh['seconds'] for sh in seg['shots'])
    info = media.probe(path)
    if abs(info['duration'] - secs) > 1.0 / sp['fps'] + 0.05:
        raise RuntimeError('%s runs %.3fs; segment %s is planned at %.3fs. Re-plan the segment to change its length.'
                           % (path, info['duration'], seg['id'], secs))
    version = seg.get('version', 0) + 1
    out = os.path.join(proj.root, 'segments', '%s.v%d.mp4' % (seg['id'], version))
    frames = int(round(secs * sp['fps']))
    af = ('loudnorm=I=%.1f:TP=%.1f:LRA=11,aresample=%d,aformat=channel_layouts=stereo,apad=whole_dur=%.6f'
          % (sp['loudness_lufs'], sp['true_peak'], sp['sample_rate'], secs))
    vf = ('scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,fps=%d,format=yuv420p'
          % (sp['width'], sp['height'], sp['width'], sp['height'], sp['fps']))
    media.run([media.FFMPEG, '-v', 'error', '-y', '-i', path, '-vf', vf, '-af', af, '-frames:v', str(frames),
               '-t', '%.6f' % secs, '-c:v', sp['video_codec'], '-preset', sp['x264_preset'], '-crf', str(sp['crf']),
               '-g', str(sp['fps'] * 2), '-pix_fmt', 'yuv420p', '-video_track_timescale', str(sp['fps'] * 1000),
               '-c:a', 'aac', '-b:a', sp['audio_bitrate'], '-ar', str(sp['sample_rate']), '-ac', str(sp['channels']),
               '-movflags', '+faststart', out], timeout=6 * 3600)
    r = {'version': version, 'path': proj.rel(out), 'sha256': media.sha256(out), 'created': P._now(),
         'takes': {sh['id']: sh['version'] for sh in seg['shots']}, 'source': 'edited file', 'edited_from': path,
         'duration': media.probe(out)['duration'], 'expected_frames': frames}
    seg.setdefault('renders', []).append(r)
    seg['version'] = version
    seg['status'] = 'rendered'
    _log(proj, 'replace_segment_file', segment=seg['id'], version=version)
    proj.save()
    return r
