"""Generate, join, replace and export long-form projects.

Rules:
- A segment is only re-made when one of its shots changed; every other segment file is reused as is.
- Final export joins the segment files without re-encoding (stream copy), so replacing one segment of a
  90-minute film costs that segment's generation + one join, not a full rebuild.
- Old takes and old segment versions are kept on disk and in the manifest (nothing is overwritten).
"""
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import continuity, generator, media, performance, project as P, recovery, sound, subtitles

SECTION_TOL_FRAMES = 1
_SAVE = threading.Lock()      # segments render in parallel; only one may touch the manifest at a time


def _log(proj, event, **kw):
    proj.data.setdefault('log', []).append(dict(kw, event=event, at=P._now()))


def _take_path(proj, seg, shot, version):
    d = os.path.join(proj.root, 'shots', seg['id'])
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, '%s.v%d.mp4' % (shot['id'], version))


def _anchor(proj, take_path, which, name):
    out = os.path.join(proj.root, 'anchors', name + '.png')
    if not os.path.isfile(out):
        tmp = out[:-4] + '.part.png'
        media.save_frame_png(take_path, 0.05 if which == 'last' else 0.0, tmp, from_end=(which == 'last'))
        os.replace(tmp, out)
    return out


def _usable(path, seconds):
    """Refuse a take that would break the film. Size, rate, codec and small length differences are fixed at render."""
    try:
        info = media.probe(path)
    except RuntimeError as e:
        raise recovery.UnusableOutput('generator output cannot be read: %s' % str(e)[-200:])
    if not info.get('video'):
        raise recovery.UnusableOutput('generator output has no picture')
    got = info['video']['duration'] or info['duration']
    if seconds - got > max(0.25, 0.05 * seconds):
        raise recovery.UnusableOutput('generator made %.2fs, the shot needs %.2fs' % (got, seconds))


def _attempts(gen, pk, out, seconds):
    """Run the generator into a .part file and move it into place only when it is usable, retrying passing faults."""
    part = os.path.splitext(out)[0] + '.part.mp4'
    base_seed, n = pk['seed'], 0
    while True:
        try:
            if os.path.exists(part):
                os.remove(part)
            res = gen.generate(pk, part) or {}
            _usable(part, seconds)
            os.replace(part, out)
            pj = os.path.splitext(part)[0] + '.packet.json'
            if os.path.isfile(pj):
                os.replace(pj, os.path.splitext(out)[0] + '.packet.json')
            return res, n + 1
        except Exception as e:  # noqa: BLE001
            if n >= recovery.retry_limit(e):
                e.attempts = n + 1
                raise
            n += 1
            if isinstance(e, recovery.UnusableOutput):
                pk['seed'] = base_seed + n          # the same seed would make the same unusable clip
            time.sleep(recovery.RETRY_WAIT * n)


def shot_start(proj):
    """Which picture a shot starts from: 'last_frame' of the shot before it (default, unbroken action), or 'scene_start',
    the scene's own opening frame. Models whose picture wears out within a shot pass that wear on through last frames,
    so it builds up over a scene; scene_start stops the build-up, at the price of a visible cut between shots.
    Set per project (generator.shot_start) or for a whole engine (CREATORONE_SHOT_START)."""
    v = proj.data.get('generator', {}).get('shot_start') or os.environ.get('CREATORONE_SHOT_START') or 'last_frame'
    if v not in ('last_frame', 'scene_start'):
        raise ValueError("shot_start must be 'last_frame' or 'scene_start', not %r" % v)
    return v


def _scene_opening(proj, shot):
    first = next(s for _, s in proj.all_shots() if s.get('scene_id') == shot.get('scene_id'))
    t = proj.current_take(first) if first['id'] != shot['id'] else None
    return _anchor(proj, proj.abspath(t['path']), 'first', '%s.v%d.first' % (first['id'], first['version'])) if t else None


def generate_shot(proj, gen, seg, shot, fault=None, end_anchor=True):
    if shot.get('engine'):                    # this shot has its own engine, e.g. 'character' for an animated one
        gen = generator.get_generator(shot['engine'])
    prev = proj.previous_shot(shot['id'])
    anchor, carry = None, {}
    if prev:
        ptake = proj.current_take(prev[1])
        if ptake:
            carry = ptake.get('carry', {})
            if prev[1].get('scene_id') == shot.get('scene_id'):
                anchor = _scene_opening(proj, shot) if shot_start(proj) == 'scene_start' else None
                anchor = anchor or _anchor(proj, proj.abspath(ptake['path']), 'last', '%s.v%d.last' % (prev[1]['id'], prev[1]['version']))
    end = None
    nxt = proj.next_shot(shot['id'])
    if end_anchor and nxt and proj.current_take(nxt[1]) and nxt[1].get('scene_id') == shot.get('scene_id'):
        nt = proj.current_take(nxt[1])
        end = _anchor(proj, proj.abspath(nt['path']), 'first', '%s.v%d.first' % (nxt[1]['id'], nxt[1]['version']))
    version = shot.get('version', 0) + 1
    out = _take_path(proj, seg, shot, version)
    pk = continuity.packet(proj, seg, shot, anchor, end, carry, fault)
    t0 = time.time()
    inputs = recovery.shot_inputs(proj, seg, shot)
    res, attempts = _attempts(gen, pk, out, shot['seconds'])
    tech = continuity.technical(out, proj.spec, shot['seconds'])
    take = {'version': version, 'path': proj.rel(out), 'sha256': media.sha256(out), 'created': P._now(),
            'generator': gen.name, 'seconds_to_generate': round(time.time() - t0, 2),
            'carry': res.get('carry', {}), 'technical': {k: tech[k] for k in ('status', 'problems')}, 'inputs': inputs}
    if attempts > 1:
        take['attempts'] = attempts
    shot.pop('last_error', None)
    if fault:
        take['test_fault'] = fault
    shot.setdefault('takes', []).append(take)
    shot['version'] = version
    seg['status'] = 'needs_render'
    return take


def generate(proj, gen, only_missing=True, progress=None, include_changed=False, on_progress=None, should_stop=None, scene=None):
    """Make every shot that has no take (and, with include_changed, every shot whose inputs changed since its take).

    The manifest is saved after every shot, so a crash or restart costs at most the shot being made. A shot that keeps
    failing is recorded, the rest of its scene waits for it (those shots start from its last frame), and other scenes go on.
    scene remakes every shot of one scene, in whichever segments it runs through, and nothing else.
    on_progress receives {done, total, failed, waiting, shot, eta_seconds}; should_stop is asked between shots.
    """
    shot_start(proj)          # refuse a wrong setting before any work starts
    t0 = time.time()
    changed = {c['shot'] for c in recovery.changed_shots(proj)['changed']} if include_changed else set()
    todo = [(seg, sh) for seg, sh in proj.all_shots()
            if (sh.get('scene_id') == scene if scene else not only_missing or not proj.current_take(sh) or sh['id'] in changed)]
    if scene and not todo:
        raise KeyError('No scene %r' % scene)
    left = {sh['id'] for _, sh in todo}
    total, total_s, done_s, n = len(todo), sum(sh['seconds'] for _, sh in todo), 0.0, 0
    failed, waiting, blocked, in_a_row, stopped = [], [], None, 0, None

    def report(shot_id):
        if on_progress:
            spent = time.time() - t0
            on_progress({'done': n, 'total': total, 'failed': len(failed), 'waiting': len(waiting), 'shot': shot_id,
                         'eta_seconds': round(spent / done_s * (total_s - done_s)) if done_s else None})

    for seg, shot in todo:
        if should_stop and should_stop():
            stopped = 'cancelled'
            break
        if blocked is not None and shot.get('scene_id') == blocked:
            waiting.append(shot['id'])
            continue
        blocked = None
        report(shot['id'])
        nxt = proj.next_shot(shot['id'])
        try:
            # do not pull a shot toward a neighbour that is itself about to be remade
            generate_shot(proj, gen, seg, shot, end_anchor=not (nxt and nxt[1]['id'] in left))
        except Exception as e:  # noqa: BLE001
            in_a_row += 1
            blocked = shot.get('scene_id')
            shot['last_error'] = {'error': ('%s: %s' % (type(e).__name__, e))[:500], 'attempts': getattr(e, 'attempts', 1), 'at': P._now()}
            failed.append({'shot': shot['id'], 'error': shot['last_error']['error']})
            proj.save()
            if recovery.retry_limit(e, 1) == 0 or in_a_row >= recovery.MAX_FAILED_IN_A_ROW:
                stopped = 'generator problem'
                break
            continue
        left.discard(shot['id'])
        in_a_row = 0
        n += 1
        done_s += shot['seconds']
        proj.save()
        if progress and n % 25 == 0:
            progress(n)
    report(None)
    res = {'shots_generated': n, 'seconds': round(time.time() - t0, 1)}
    _log(proj, 'generate', shots=n, seconds=res['seconds'], **({'failed': len(failed)} if failed else {}))
    proj.save()
    if stopped == 'cancelled':
        raise recovery.Cancelled('Stopped after %d of %d shots. Finished shots are saved.' % (n, total))
    if failed:
        raise recovery.GenerationIncomplete(
            '%d of %d shots made and saved; %d failed%s. First error, %s: %s' % (
                n, total, len(failed), ', stopped early' if stopped else '', failed[0]['shot'], failed[0]['error']),
            dict(res, failed=failed, waiting=waiting, not_tried=total - n - len(failed) - len(waiting)))
    return res


def _fits_length(info, seconds, fps):
    """Picture and sound must both fill the shot: joining files with short sound pulls every later sound early."""
    v, a = info.get('video'), info.get('audio')
    return bool(v and a and abs((v['duration'] or info['duration']) - seconds) <= 1.0 / fps + 0.001
                and seconds - 0.03 <= a['duration'] <= seconds + 0.06)


def _matches_spec(info, spec):
    v, a = info.get('video'), info.get('audio')
    return bool(v and a and v['codec'] == 'h264' and v['pix_fmt'] == 'yuv420p' and
                (v['width'], v['height']) == (spec['width'], spec['height']) and abs(v['fps'] - spec['fps']) < 0.01 and
                a['codec'] == 'aac' and a['sample_rate'] == spec['sample_rate'] and a['channels'] == spec['channels'])


def _normalise_shot(proj, path, seconds):
    """Bring a take to the project's size, rate and codec, with picture and sound filling the shot exactly.
    Missing sound becomes silence. A picture that already matches is copied, not re-encoded."""
    sp = proj.spec
    out = os.path.splitext(path)[0] + '.norm.mp4'
    if os.path.isfile(out):
        return out
    info = media.probe(path)
    v, a = info['video'], info.get('audio')
    vf = ('scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,fps=%d,'
          'tpad=stop_mode=clone:stop_duration=1,format=yuv420p' % (sp['width'], sp['height'], sp['width'], sp['height'], sp['fps']))
    keep = _matches_spec(dict(info, audio=_spec_audio(sp)), sp) and abs((v['duration'] or info['duration']) - seconds) <= 1.0 / sp['fps'] + 0.001
    pic = ['-c:v', 'copy'] if keep else ['-vf', vf, '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '18']
    silence = [] if a else ['-f', 'lavfi', '-i', 'anullsrc=r=%d:cl=stereo' % sp['sample_rate']]
    tmp = out[:-4] + '.part.mp4'
    media.run([media.FFMPEG, '-v', 'error', '-y', '-i', path] + silence + ['-map', '0:v:0', '-map', '0:a:0' if a else '1:a:0', '-af',
               'aresample=%d,aformat=channel_layouts=stereo,apad' % sp['sample_rate'], '-t', '%.6f' % seconds]
              + pic + ['-c:a', 'aac', '-b:a', '192k', tmp])
    os.replace(tmp, out)
    return out


def _spec_audio(sp):
    return {'codec': 'aac', 'sample_rate': sp['sample_rate'], 'channels': sp['channels']}


_PICTURE = ('width', 'height', 'fps', 'video_codec', 'crf', 'x264_preset')


def _same_picture(proj, seg):
    """An earlier join of exactly these takes at these settings: its picture can be copied instead of encoded again."""
    want = {sh['id']: sh['version'] for sh in seg['shots']}
    key = [sh['seconds'] for sh in seg['shots']] + [proj.spec[k] for k in _PICTURE]
    for r in reversed(seg.get('renders', [])):
        p = proj.abspath(r['path'])
        if r.get('source') != 'edited file' and r['takes'] == want and r.get('picture') == key and os.path.isfile(p) and media.sha256(p) == r['sha256']:
            return p
    return None


MANY = 200                  # above this many shots their sound goes through a working file instead of one ffmpeg command
MAX_COPY_BPP = 0.35         # bits per pixel above which a shot's own picture is too heavy to deliver as it is


def _copyable(infos, seconds, sp):
    """The shots' own pictures can be joined as they are, with no quality loss and no encoding time, only when every one has the
    exact frame count and all were made with the same encoder set-up (players read that once, at the start of the file)."""
    v = [i['video'] for i in infos]
    return bool(len({x.get('setup') for x in v}) == 1 and v[0].get('setup')
                and all(x['frames'] == int(round(s * sp['fps'])) for x, s in zip(v, seconds))
                and sum(x['bit_rate'] * s for x, s in zip(v, seconds)) <= MAX_COPY_BPP * sp['width'] * sp['height'] * sp['fps'] * sum(seconds))


def render_segment(proj, seg, encode=False):
    """Join a segment's current takes into one file (see _render_segment). Working files and half-written joins never stay behind.
    encode=True encodes the picture even where it could be copied."""
    before = seg.get('version', 0)
    try:
        return _render_segment(proj, seg, encode)
    finally:
        d, v = os.path.join(proj.root, 'segments'), before + 1
        for k in ('shots', 'lines', 'ambience', 'effects'):
            f = os.path.join(d, '.%s.v%d.%s.flac' % (seg['id'], v, k))
            if os.path.exists(f):
                os.remove(f)
        half = os.path.join(d, '%s.v%d.mp4' % (seg['id'], v))
        if seg.get('version', 0) == before and os.path.exists(half):
            os.remove(half)


def _render_segment(proj, seg, encode=False):
    """Join a segment's current takes into one file at the project spec (H.264 + AAC, loudness-normalised)."""
    sp = proj.spec
    t0 = time.time()
    same = None if encode else _same_picture(proj, seg)
    lines, joined, infos, normalised = [], [], [], 0
    with ThreadPoolExecutor(max_workers=min(8, 2 * (os.cpu_count() or 1))) as ex:       # reading 60 file headers one by one takes seconds
        have = [t and proj.abspath(t['path']) for t in map(proj.current_take, seg['shots'])]
        probes = list(ex.map(lambda q: media.probe(q) if q and os.path.isfile(q) else None, have))
    for sh, info in zip(seg['shots'], probes):
        take = proj.current_take(sh)
        if not take:
            raise RuntimeError('%s has no take yet; generate it first' % sh['id'])
        path = proj.abspath(take['path'])
        info = info or media.probe(path)
        if not (_matches_spec(info, sp) and _fits_length(info, sh['seconds'], sp['fps'])):
            path = _normalise_shot(proj, path, sh['seconds'])
            normalised += 1
            info = media.probe(path)
        infos.append(info)
        lines.append("file '%s'\nduration %.6f\n" % (path.replace("'", "'\\''"), sh['seconds']))
        joined.append((path, sh['seconds']))
    version = seg.get('version', 0) + 1
    lst = os.path.join(proj.root, 'segments', '%s.v%d.list' % (seg['id'], version))
    with open(lst, 'w') as f:
        f.write('ffconcat version 1.0\n' + ''.join(lines))
    out = os.path.join(proj.root, 'segments', '%s.v%d.mp4' % (seg['id'], version))
    secs = sum(sh['seconds'] for sh in seg['shots'])
    frames = int(round(secs * sp['fps']))
    af = ('loudnorm=I=%.1f:TP=%.1f:LRA=11,aresample=%d,aformat=channel_layouts=stereo,apad=whole_dur=%.6f'
          % (sp['loudness_lufs'], sp['true_peak'], sp['sample_rate'], secs))
    print_ = sound.fingerprint(proj, seg)
    tmp = [os.path.join(proj.root, 'segments', '.%s.v%d.%s.flac' % (seg['id'], version, k)) for k in ('shots', 'lines', 'ambience', 'effects')]
    lines_wav = print_ and sound.dialogue_track(proj, seg, tmp[1])
    under = [w for w in (print_ and sound.ambience_track(proj, seg, tmp[2]), print_ and sound.effects_track(proj, seg, tmp[3])) if w]
    # shot sound + lines are levelled together; ambience and effects go in afterwards so the leveller cannot pump them up in pauses
    fmt = 'aresample=%d,aformat=sample_fmts=fltp:channel_layouts=stereo' % sp['sample_rate']
    # shots' own sound: every shot is cut or padded to its exact number of samples, then set end to end, so nothing drifts and no cut has a gap
    g, t, done = [], 0.0, 0
    if len(joined) <= MANY:
        shots_in = sum((['-vn', '-i', q] for q, _ in joined), [])
        for j, (_, d) in enumerate(joined):
            t += d
            n = int(round(t * sp['sample_rate'])) - done
            done += n
            g.append('[%d:a:0]%s,asetpts=N/SR/TB,apad=whole_len=%d,atrim=end_sample=%d[s%d]' % (j + 1, fmt, n, n, j))
        g.append('%sconcat=n=%d:v=0:a=1[own]' % (''.join('[s%d]' % j for j in range(len(joined))), len(joined)))
        k = len(joined) + 1
    else:
        shots_in, k = ['-i', sound.shot_track(proj, joined, tmp[0])], 2
        g.append('[1:a]%s[own]' % fmt)
    if lines_wav:
        g.append('[own]anull[a1];[%d:a]%s[ln];[a1][ln]amix=inputs=2:normalize=0:duration=first,%s[s]' % (k, fmt, af))
        k += 1
    else:
        g.append('[own]%s[s]' % af)
    if under:
        for j in range(len(under)):
            g.append('[%d:a]%s[u%d]' % (k + j, fmt, j))
        g.append('[s]%samix=inputs=%d:normalize=0:duration=first,alimiter=limit=%.5f:level=0:latency=1,asetpts=N/SR/TB,apad=whole_dur=%.6f[aout]'
                 % (''.join('[u%d]' % j for j in range(len(under))), len(under) + 1, 10 ** (sp['true_peak'] / 20), secs))
    else:
        g[-1] = g[-1][:-3] + ',asetpts=N/SR/TB[aout]'
    wavs = shots_in + sum((['-i', w] for w in [lines_wav] + under if w), [])
    copied = not same and not encode and _copyable(infos, [sh['seconds'] for sh in seg['shots']], sp)
    encoded = (['-f', 'concat', '-safe', '0', '-i', lst],
               # newer ffmpeg starts a join 0.02 s late, which lost the last frame: start the clock at zero, and hold a spare last frame ready
               ['-vf', 'setpts=PTS-STARTPTS,fps=%d,tpad=stop_mode=clone:stop=3,format=yuv420p' % sp['fps'], '-frames:v', str(frames), '-c:v', sp['video_codec'],
                '-preset', sp['x264_preset'], '-crf', str(sp['crf']), '-g', str(sp['fps'] * 2), '-pix_fmt', 'yuv420p'])

    def join(src, pic):
        media.run([media.FFMPEG, '-v', 'error', '-y'] + src + wavs + [
                   '-filter_complex', ';'.join(g), '-map', '0:v:0', '-map', '[aout]'] + pic + [
                   '-t', '%.6f' % secs, '-video_track_timescale', str(sp['fps'] * 1000),
                   '-c:a', 'aac', '-b:a', sp['audio_bitrate'], '-ar', str(sp['sample_rate']), '-ac', str(sp['channels']),
                   '-movflags', '+faststart', out], timeout=6 * 3600)
    if same:
        join(['-i', same], ['-c:v', 'copy'])
    elif copied:
        try:
            join(encoded[0], ['-c:v', 'copy', '-bsf:v', 'setts=pts=PTS-STARTPTS:dts=DTS-STARTPTS'])
            copied = media.probe(out)['video']['frames'] == frames and media.even_frames(out, sp['fps'])
        except RuntimeError:
            copied = False
    if not same and not copied:
        join(*encoded)
    info = media.probe(out)
    r = {'version': version, 'path': proj.rel(out), 'sha256': media.sha256(out), 'created': P._now(),
         'takes': {sh['id']: sh['version'] for sh in seg['shots']}, 'seconds_to_render': round(time.time() - t0, 2),
         'duration': info['duration'], 'frames': info['video']['frames'], 'expected_frames': frames,
         'shots_normalised': normalised, 'sound': print_, 'picture_reused': bool(same), 'picture_copied': bool(copied),
         'picture': [sh['seconds'] for sh in seg['shots']] + [sp[k] for k in _PICTURE]}
    with _SAVE:
        seg.setdefault('renders', []).append(r)
        seg['version'] = version
        seg['status'] = 'rendered'
        proj.save()                 # a crash during a long render keeps every segment already finished
    return r


def current_render(seg):
    for r in seg.get('renders', []):
        if r['version'] == seg.get('version'):
            return r
    return None


def segment_is_stale(proj, seg):
    r = current_render(seg)
    if not r or r['takes'] != {sh['id']: sh['version'] for sh in seg['shots']}:
        return True
    # an edited file brings its own sound; otherwise new lines, new times or new ambience mean a new join (no shot is remade)
    return r.get('source') != 'edited file' and r.get('sound') != sound.fingerprint(proj, seg)


def render_all(proj, workers=None):
    """Re-make only the segments whose shots changed. Segments render in parallel (each is independent)."""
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
    setups = [media.probe(proj.abspath(current_render(s)['path']))['video'].get('setup') for s in proj.segments]
    if len(set(setups)) > 1:                    # players read the encoder set-up once: every segment must share it
        for seg in proj.segments:
            if current_render(seg).get('picture_copied') or current_render(seg).get('picture_reused'):
                render_segment(proj, seg, encode=True)
    n = len(proj.data.get('exports', [])) + 1
    base = name or '%s.export%d' % (''.join(c if c.isalnum() else '_' for c in proj.data['title']).strip('_'), n)
    exp_dir = os.path.join(proj.root, 'exports')
    lst = os.path.join(exp_dir, base + '.list')
    with open(lst, 'w') as f:
        f.write('ffconcat version 1.0\n')
        for seg in proj.segments:
            f.write("file '%s'\nduration %.6f\n" % (proj.abspath(current_render(seg)['path']).replace("'", "'\\''"), sum(sh['seconds'] for sh in seg['shots'])))
    meta = os.path.join(exp_dir, base + '.chapters.txt')
    with open(meta, 'w') as f:
        f.write(_chapters(proj))
    out = os.path.join(exp_dir, base + '.mp4')
    # picture: stream copy. sound: one segment is copied as it is; more are laid end to end as one continuous track, so no join has a gap
    tail = ['-c:v', 'copy', '-bsf:v', 'setts=pts=PTS-STARTPTS:dts=DTS-STARTPTS', '-t', '%.6f' % proj.planned_seconds(), '-movflags', '+faststart', out]
    if len(proj.segments) == 1:
        media.run([media.FFMPEG, '-v', 'error', '-y', '-i', proj.abspath(current_render(proj.segments[0])['path']), '-i', meta, '-map', '0:v:0', '-map', '0:a:0',
                   '-map_metadata', '1', '-map_chapters', '1', '-c:a', 'copy'] + tail, timeout=3600)
    else:
        sound.pipe_track([(proj.abspath(current_render(s)['path']), sum(sh['seconds'] for sh in s['shots'])) for s in proj.segments], sp,
                         [media.FFMPEG, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-i', meta, '-f', 's16le',
                          '-ar', str(sp['sample_rate']), '-ac', '2', '-i', '-', '-map', '0:v:0', '-map', '2:a:0', '-map_metadata', '1',
                          '-map_chapters', '1', '-c:a', 'aac', '-b:a', sp['audio_bitrate'], '-ac', str(sp['channels'])] + tail)
    join_s = time.time() - t0
    rep = verify_export(proj, out, full_decode=full_decode)
    rep.update({'export': proj.rel(out), 'join_seconds': round(join_s, 2),
                'subtitles': subtitles.write(proj, os.path.join(exp_dir, base)),
                'performance': performance.write(proj, os.path.join(exp_dir, base)),
                'segment_versions': {s['id']: s['version'] for s in proj.segments},
                'format_label': presets.FORMATS[proj.data['format']]['label']})
    proj.data.setdefault('exports', []).append({k: rep[k] for k in (
        'export', 'created', 'status', 'duration', 'target_seconds', 'video_frames', 'expected_frames',
        'av_drift_seconds', 'join_seconds', 'segment_versions', 'subtitles')})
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
        proj.save()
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
